#!/usr/bin/env python3
"""Word/byte exactness evaluator for an authorized same-generation reference.

Usage:
  python3 reference_eval.py --case case.json --out result.json
  python3 reference_eval.py --self-test

The case file may use either top-level fields:

  {"reference_text": "...", "candidate_text": "..."}

or nested objects. Optional binding fields are preserved in the output:
  response_id, request_sha256, block_sha256, billed_reasoning_tokens,
  decoder_model, reference_tokenizer, reference_token_ids,
  candidate_token_ids.

The evaluator reports raw byte equality separately from every normalization.
It never upgrades a normalized match to a byte-exact claim.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Iterable

WORD_RE = re.compile(r"\w+(?:['’]\w+)?", re.UNICODE)


def _sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha_text(text: str) -> str:
    return _sha_bytes(text.encode("utf-8"))


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _lf(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _trim(text: str) -> str:
    return text.strip()


def _collapse_ws(text: str) -> str:
    return " ".join(text.split())


def _strip_decoder_wrapper(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("<transcribed>"):
        stripped = stripped[len("<transcribed>"):]
    if stripped.endswith("</transcribed>"):
        stripped = stripped[:-len("</transcribed>")]
    return stripped.strip()


NORMALIZERS = {
    "raw": lambda s: s,
    "nfc": _nfc,
    "lf": _lf,
    "nfc_lf_trim": lambda s: _trim(_lf(_nfc(s))),
    "nfc_lf_collapse_ws": lambda s: _collapse_ws(_lf(_nfc(s))),
    "nfc_lf_collapse_ws_casefold": lambda s: _collapse_ws(_lf(_nfc(s))).casefold(),
    "decoder_wrapper_stripped": lambda s: _strip_decoder_wrapper(_lf(_nfc(s))),
    "decoder_wrapper_stripped_collapsed": lambda s: _collapse_ws(
        _strip_decoder_wrapper(_lf(_nfc(s)))
    ),
}


def _words(text: str) -> list[str]:
    return WORD_RE.findall(text or "")


def _levenshtein(a: list[str], b: list[str], limit: int = 25_000_000) -> tuple[int, str]:
    """Exact word edit distance when the DP is small; otherwise a bounded fallback.

    The fallback is a valid SequenceMatcher alignment, not a minimum-distance
    certificate. The returned method name makes that distinction visible.
    """
    if a == b:
        return 0, "exact_dp"
    if not a:
        return len(b), "exact_dp"
    if not b:
        return len(a), "exact_dp"
    if len(a) * len(b) > limit:
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        edits = 0
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "replace":
                edits += max(i2 - i1, j2 - j1)
            elif tag in ("delete", "insert"):
                edits += (i2 - i1) + (j2 - j1)
        return edits, "difflib_alignment_fallback"
    if len(b) < len(a):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i] + [0] * len(b)
        for j, y in enumerate(b, 1):
            current[j] = min(
                previous[j] + 1,
                current[j - 1] + 1,
                previous[j - 1] + (x != y),
            )
        previous = current
    return previous[-1], "exact_dp"


def _align_metrics(reference: list[str], candidate: list[str]) -> dict:
    sm = difflib.SequenceMatcher(None, reference, candidate, autojunk=False)
    matches = 0
    substitutions = 0
    deletions = 0
    insertions = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            matches += i2 - i1
        elif tag == "replace":
            substitutions += max(i2 - i1, j2 - j1)
        elif tag == "delete":
            deletions += i2 - i1
        elif tag == "insert":
            insertions += j2 - j1
    edits, edit_method = _levenshtein(reference, candidate)
    denom = max(1, len(reference))
    return {
        "reference_units": len(reference),
        "candidate_units": len(candidate),
        "matched_units": matches,
        "substitutions": substitutions,
        "deletions": deletions,
        "insertions": insertions,
        "edit_distance": edits,
        "edit_distance_method": edit_method,
        "edit_rate": edits / denom,
        "wer": edits / denom,
        "accuracy_1_minus_wer": max(0.0, 1.0 - edits / denom),
        "precision": matches / max(1, len(candidate)),
        "recall": matches / max(1, len(reference)),
        "f1": (2 * matches / max(1, len(candidate) + len(reference))),
        "aligned_match_ratio": matches / max(len(reference), len(candidate), 1),
        "alignment_method": "SequenceMatcher for precision/recall; WER comes from edit_distance_method",
    }


def _ngram_overlap(reference: list[str], candidate: list[str], n: int) -> dict:
    def grams(xs: list[str]) -> Counter[tuple[str, ...]]:
        return Counter(tuple(xs[i:i + n]) for i in range(max(0, len(xs) - n + 1)))

    r = grams(reference)
    c = grams(candidate)
    tp = sum((r & c).values())
    precision = tp / max(1, sum(c.values()))
    recall = tp / max(1, sum(r.values()))
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "matched_ngrams": tp,
        "reference_ngrams": sum(r.values()),
        "candidate_ngrams": sum(c.values()),
    }


def _chrf(reference: str | list[str], candidate: str | list[str], max_order: int = 4) -> dict:
    """Character n-gram F-score (chrF), following Popović 2015."""
    ref_str = reference if isinstance(reference, str) else " ".join(reference)
    cand_str = candidate if isinstance(candidate, str) else " ".join(candidate)
    total_tp = 0
    total_r = 0
    total_c = 0
    for order in range(1, max_order + 1):
        r = Counter(ref_str[i:i + order] for i in range(max(0, len(ref_str) - order + 1)))
        c = Counter(cand_str[i:i + order] for i in range(max(0, len(cand_str) - order + 1)))
        total_tp += sum((r & c).values())
        total_r += sum(r.values())
        total_c += sum(c.values())
    precision = total_tp / max(1, total_c)
    recall = total_tp / max(1, total_r)
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1, "max_ngram_order": max_order}


def _perfect_metrics(units: list[Any]) -> dict:
    count = len(units)
    return {
        "reference_units": count,
        "candidate_units": count,
        "matched_units": count,
        "substitutions": 0,
        "deletions": 0,
        "insertions": 0,
        "edit_distance": 0,
        "edit_distance_method": "exact_equality_short_circuit",
        "edit_rate": 0.0,
        "wer": 0.0,
        "accuracy_1_minus_wer": 1.0,
        "precision": 1.0,
        "recall": 1.0,
        "f1": 1.0,
        "aligned_match_ratio": 1.0,
        "alignment_method": "exact equality; alignment not required",
    }


def _perfect_ngrams(units: list[str], order: int) -> dict:
    count = max(0, len(units) - order + 1)
    return {
        "n": order,
        "precision": 1.0,
        "recall": 1.0,
        "f1": 1.0,
        "matched_ngrams": count,
        "reference_ngrams": count,
        "candidate_ngrams": count,
    }


def _perfect_chrf() -> dict:
    return {
        "precision": 1.0,
        "recall": 1.0,
        "f1": 1.0,
        "max_ngram_order": 4,
    }


def evaluate(reference_text: str, candidate_text: str) -> dict:
    raw_ref = reference_text.encode("utf-8")
    raw_cand = candidate_text.encode("utf-8")
    normalized: dict[str, dict] = {}
    for name, fn in NORMALIZERS.items():
        r = fn(reference_text)
        c = fn(candidate_text)
        rb = r.encode("utf-8")
        cb = c.encode("utf-8")
        normalized[name] = {
            "byte_exact": rb == cb,
            "string_exact": r == c,
            "reference_bytes": len(rb),
            "candidate_bytes": len(cb),
            "reference_sha256": _sha_bytes(rb),
            "candidate_sha256": _sha_bytes(cb),
        }

    if raw_ref == raw_cand:
        words = _words(reference_text)
        casefolded_words = [word.casefold() for word in words]
        characters = list(reference_text)
        word = _perfect_metrics(words)
        word["casefold"] = _perfect_metrics(casefolded_words)
        word["ngram_1"] = _perfect_ngrams(casefolded_words, 1)
        word["ngram_5"] = _perfect_ngrams(casefolded_words, 5)
        word["chrf"] = _perfect_chrf()
        char = _perfect_metrics(characters)
        char["chrf"] = _perfect_chrf()
    else:
        rw = _words(reference_text)
        cw = _words(candidate_text)
        rw_cf = [w.casefold() for w in rw]
        cw_cf = [w.casefold() for w in cw]
        word = _align_metrics(rw, cw)
        word["casefold"] = _align_metrics(rw_cf, cw_cf)
        word["ngram_1"] = _ngram_overlap(rw_cf, cw_cf, 1)
        word["ngram_5"] = _ngram_overlap(rw_cf, cw_cf, 5)
        word["chrf"] = _chrf(rw_cf, cw_cf)
        char = _align_metrics(list(reference_text), list(candidate_text))
        char["chrf"] = _chrf(reference_text, candidate_text)

    return {
        "raw": {
            "byte_exact": raw_ref == raw_cand,
            "string_exact": reference_text == candidate_text,
            "reference_bytes": len(raw_ref),
            "candidate_bytes": len(raw_cand),
            "reference_sha256": _sha_bytes(raw_ref),
            "candidate_sha256": _sha_bytes(raw_cand),
        },
        "normalized": normalized,
        "word": word,
        "character": char,
    }


def _get_text(obj: dict, which: str) -> str:
    if isinstance(obj.get(f"{which}_text"), str):
        return obj[f"{which}_text"]
    nested = obj.get(which)
    if isinstance(nested, dict) and isinstance(nested.get("text"), str):
        return nested["text"]
    raise ValueError(f"missing {which}_text")


def _ids(obj: dict, which: str) -> list | None:
    nested = obj.get(which)
    if isinstance(nested, dict) and isinstance(nested.get("token_ids"), list):
        return nested["token_ids"]
    if isinstance(obj.get(f"{which}_token_ids"), list):
        return obj[f"{which}_token_ids"]
    return None


def evaluate_case(case: dict) -> dict:
    reference_text = _get_text(case, "reference")
    candidate_text = _get_text(case, "candidate")
    result = {
        "case_id": case.get("case_id"),
        "binding": {
            key: case.get(key)
            for key in (
                "response_id", "request_sha256", "block_sha256",
                "billed_reasoning_tokens", "decoder_model", "reference_tokenizer",
            )
            if case.get(key) is not None
        },
        "reference": {
            "text_sha256": _sha_text(reference_text),
            "utf8_bytes": len(reference_text.encode("utf-8")),
            "declared_sha256": (case.get("reference") or {}).get("sha256")
            if isinstance(case.get("reference"), dict) else case.get("reference_sha256"),
        },
        "candidate": {
            "text_sha256": _sha_text(candidate_text),
            "utf8_bytes": len(candidate_text.encode("utf-8")),
            "declared_sha256": (case.get("candidate") or {}).get("sha256")
            if isinstance(case.get("candidate"), dict) else case.get("candidate_sha256"),
        },
        "metrics": evaluate(reference_text, candidate_text),
    }
    for side in ("reference", "candidate"):
        declared = result[side].get("declared_sha256")
        if declared:
            result[side]["declared_sha256_matches"] = declared == result[side]["text_sha256"]
    ri = _ids(case, "reference")
    ci = _ids(case, "candidate")
    if ri is not None or ci is not None:
        ri = ri or []
        ci = ci or []
        result["token_ids"] = _perfect_metrics(ri) if ri == ci else _align_metrics(ri, ci)
        result["token_ids"]["exact"] = ri == ci
        result["token_ids"]["reference_token_count"] = len(ri)
        result["token_ids"]["candidate_token_count"] = len(ci)
        result["token_ids"]["count_exact"] = len(ri) == len(ci)
        billed = case.get("billed_reasoning_tokens")
        if billed:
            result["token_extraction_error"] = abs(1.0 - len(ci) / billed)
            result["token_length_fidelity"] = 1.0 - result["token_extraction_error"]
    return result


def self_test() -> None:
    text = "A  small trace.\r\nSecond line: 42 — exact.\n"
    result = evaluate_case({"reference_text": text, "candidate_text": text})
    assert result["metrics"]["raw"]["byte_exact"]
    assert result["metrics"]["word"]["wer"] == 0.0
    assert result["metrics"]["word"]["ngram_5"]["f1"] == 1.0
    changed = text.replace("42", "43")
    result2 = evaluate_case({"reference_text": text, "candidate_text": changed})
    assert not result2["metrics"]["raw"]["byte_exact"]
    assert 0 < result2["metrics"]["word"]["wer"] < 1
    print("self-test ok")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return
    if not args.case:
        ap.error("--case or --self-test is required")
    case = json.loads(args.case.read_text(encoding="utf-8"))
    result = evaluate_case(case)
    encoded = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(encoded, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
