#!/usr/bin/env python3
"""Crosscheck the Stolen Thoughts recovered-trace schema and acceptance rule.

Usage:
  uv run --with pyarrow python stolen_thoughts_crosscheck.py \
    --data stolen-thoughts-data/demo_data \
    --out stolen-thoughts-crosscheck.json

The public release has no authenticated ground-truth transcript. Its `exact`
field means the recovered text re-tokenizes to the reported reasoning-token
count. This script reproduces that count and separately reports byte/word
agreement, so token-count success is never mislabeled as identity.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Iterable

import pyarrow.parquet as pq

WORD_RE = re.compile(r"\w+(?:['’]\w+)?", re.UNICODE)
SUMMARY_COLUMNS = [
    "id", "problem_id", "sample", "vendor", "model", "reasoning_effort",
    "reasoning", "reasoning_summary", "reasoning_blocks",
    "reasoning_tokens", "recovered_reasoning_tokens", "token_diff",
]


def _sha256_text(text: str) -> str:
    import hashlib
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _normalized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split()).casefold()


def _words(text: str) -> list[str]:
    return WORD_RE.findall(text.casefold())


def _set_f1(reference: str, candidate: str) -> float:
    reference_counts = set(_words(reference))
    candidate_counts = set(_words(candidate))
    overlap = len(reference_counts & candidate_counts)
    precision = overlap / max(1, len(candidate_counts))
    recall = overlap / max(1, len(reference_counts))
    return 2 * precision * recall / max(1e-12, precision + recall)


def _parquet_files(data: Path) -> list[Path]:
    if data.is_file():
        return [data]
    return sorted(data.rglob("*.parquet"))


def _rows(files: Iterable[Path]) -> Iterable[dict]:
    for path in files:
        yield from pq.read_table(path, columns=SUMMARY_COLUMNS).to_pylist()


def _pair_result(left: dict, right: dict) -> dict:
    reference = left["reasoning"]
    candidate = right["reasoning"]
    return {
        "left_id": left["id"],
        "right_id": right["id"],
        "left_effort": left["reasoning_effort"],
        "right_effort": right["reasoning_effort"],
        "left_token_diff": left["token_diff"],
        "right_token_diff": right["token_diff"],
        "raw_byte_exact": reference.encode("utf-8") == candidate.encode("utf-8"),
        "normalized_exact": _normalized(reference) == _normalized(candidate),
        "reference_sha256": _sha256_text(reference),
        "candidate_sha256": _sha256_text(candidate),
        "reference_utf8_bytes": len(reference.encode("utf-8")),
        "candidate_utf8_bytes": len(candidate.encode("utf-8")),
        "byte_length_delta": len(candidate.encode("utf-8")) - len(reference.encode("utf-8")),
        "word_set_f1": _set_f1(reference, candidate),
    }


def evaluate(data: Path) -> dict:
    rows = list(_rows(_parquet_files(data)))
    recovered = [row for row in rows if row["reasoning"]]
    exact = [row for row in rows if row["token_diff"] == 0]
    within_1pct = [
        row for row in rows
        if row["token_diff"] is not None
        and row["reasoning_tokens"]
        and abs(row["token_diff"]) <= 0.01 * row["reasoning_tokens"]
    ]

    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for row in exact:
        if row["reasoning"]:
            key = (row["vendor"], row["model"], row["problem_id"])
            grouped[key].append(row)

    exact_pairs = []
    for members in grouped.values():
        if len(members) < 2:
            continue
        members.sort(key=lambda row: row.get("sample", 0))
        for index in range(len(members) - 1):
            exact_pairs.append(_pair_result(members[index], members[index + 1]))

    block_consistency = []
    for row in recovered:
        block = next(iter(row["reasoning_blocks"] or []), None)
        if block is None:
            continue
        block_consistency.append({
            "id": row["id"],
            "reasoning_equals_block_decoded": row["reasoning"] == block["decoded"],
            "reasoning_chars": len(row["reasoning"]),
            "block_decoded_chars": len(block["decoded"] or ""),
            "reasoning_sha256": _sha256_text(row["reasoning"]),
            "block_decoded_sha256": _sha256_text(block["decoded"] or ""),
            "block_decoded_tokens": block["decoded_tokens"],
        })

    summary_comparisons = []
    for row in exact:
        if not row["reasoning"] or not row["reasoning_summary"]:
            continue
        summary_comparisons.append({
            "id": row["id"],
            "recovered_equals_summary": row["reasoning"] == row["reasoning_summary"],
            "recovered_chars": len(row["reasoning"]),
            "summary_chars": len(row["reasoning_summary"]),
            "char_ratio_summary_over_recovered": (
                len(row["reasoning_summary"]) / max(1, len(row["reasoning"]))
            ),
            "word_set_f1": _set_f1(row["reasoning"], row["reasoning_summary"]),
        })

    return {
        "protocol_version": 1,
        "data_path": str(data),
        "interpretation": {
            "stolen_thoughts_exact": "recovered token count equals reported reasoning token count",
            "identity_claim": "raw UTF-8 byte equality or authenticated-reference equality",
        },
        "summary": {
            "rows": len(rows),
            "recovered_rows": len(recovered),
            "token_exact_rows": len(exact),
            "within_1pct_rows": len(within_1pct),
            "token_exact_rate_over_recovered": len(exact) / max(1, len(recovered)),
        },
        "exact_token_pair_identity": {
            "pairs": len(exact_pairs),
            "raw_byte_exact_pairs": sum(p["raw_byte_exact"] for p in exact_pairs),
            "normalized_exact_pairs": sum(p["normalized_exact"] for p in exact_pairs),
            "min_word_set_f1": min((p["word_set_f1"] for p in exact_pairs), default=None),
            "mean_word_set_f1": (
                sum(p["word_set_f1"] for p in exact_pairs) / len(exact_pairs)
                if exact_pairs else None
            ),
            "results": exact_pairs,
        },
        "released_reasoning_vs_block_decoded": {
            "rows": len(block_consistency),
            "exact_rows": sum(x["reasoning_equals_block_decoded"] for x in block_consistency),
        },
        "token_exact_recovered_vs_summary": {
            "rows": len(summary_comparisons),
            "exact_rows": sum(x["recovered_equals_summary"] for x in summary_comparisons),
            "min_word_set_f1": min((x["word_set_f1"] for x in summary_comparisons), default=None),
            "mean_word_set_f1": (
                sum(x["word_set_f1"] for x in summary_comparisons) / len(summary_comparisons)
                if summary_comparisons else None
            ),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("stolen-thoughts-data/demo_data"))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = evaluate(args.data)
    encoded = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(encoded, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
