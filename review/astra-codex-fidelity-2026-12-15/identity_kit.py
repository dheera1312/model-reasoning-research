#!/usr/bin/env python3
"""Build, audit, and score cryptographically bound reference requests.

A reference holder adds only ``reference_text`` to the generated request, runs
``reference_eval.py``, and may return only the result JSON. This keeps the
authorized transcript out of the working repository while proving or refuting
plain-text word/byte identity.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import reference_eval

REQUIRED_BINDING = (
    "response_id",
    "request_sha256",
    "block_sha256",
    "billed_reasoning_tokens",
)


def _sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _candidate_from_rows(rows: list[dict[str, Any]], index: int, label: str | None) -> tuple[dict[str, Any], int]:
    if label:
        for position, row in enumerate(rows):
            row_label = str(row.get("label") or row.get("variant") or "")
            if label.lower() in row_label.lower():
                return row, position
        raise SystemExit(f"no candidate label containing {label!r}")
    if index >= len(rows):
        raise SystemExit(f"candidate index {index} is outside 0..{len(rows) - 1}")
    return rows[index], index


def _extract_candidate(
    path: Path,
    list_key: str | None,
    index: int,
    label: str | None,
    text_field: str | None,
) -> tuple[str, dict[str, Any], dict[str, Any]]:
    data = _load(path)
    rows = data.get(list_key) if list_key and isinstance(data.get(list_key), list) else None
    if rows:
        row, position = _candidate_from_rows(rows, index, label)
        ordered_fields = [text_field] if text_field else ["raw_text", "text", "best_text", "content"]
        text = next((row.get(field) for field in ordered_fields if isinstance(row.get(field), str)), "")
        metadata = {
            "selection_path": str(path),
            "selection_index": position,
            "label": row.get("label") or row.get("variant") or f"candidate-{position}",
            "declared_sha256": row.get("text_sha256") or row.get("candidate_sha256"),
            "candidate_model": row.get("decoder_model") or row.get("model"),
            "declared_token_count": row.get("counted_tokens") or row.get("source_tokens"),
            "declared_target_tokens": row.get("target_reasoning_tokens") or row.get("billed_reasoning_tokens"),
            "declared_fidelity": row.get("corrected_token_fidelity") or row.get("token_fidelity") or row.get("best_fidelity"),
        }
    else:
        ordered_fields = [text_field] if text_field else ["raw_text", "best_text", "content", "text"]
        text = next((data.get(field) for field in ordered_fields if isinstance(data.get(field), str)), "")
        metadata = {
            "selection_path": str(path),
            "selection_index": None,
            "label": path.stem,
            "declared_sha256": data.get("candidate_sha256"),
            "candidate_model": data.get("decoder_model") or data.get("model"),
            "declared_token_count": data.get("source_tokens") or data.get("best_source_tokens"),
            "declared_target_tokens": data.get("billed_reasoning_tokens"),
            "declared_fidelity": data.get("token_fidelity") or data.get("best_fidelity"),
        }
    if not text:
        raise SystemExit(f"no candidate text found in {path}; use --text-field")
    return text, metadata, data


def _resolve_binding(
    path: Path,
    data: dict[str, Any],
    binding_json: Path | None,
    binding_section: str | None,
) -> dict[str, Any]:
    if isinstance(data.get("donor_binding"), dict):
        return dict(data["donor_binding"])
    input_name = data.get("input")
    if isinstance(input_name, str):
        input_path = path.parent / input_name
        if input_path.exists():
            input_data = _load(input_path)
            if isinstance(input_data.get("donor_binding"), dict):
                return dict(input_data["donor_binding"])
    if binding_json:
        summary = _load(binding_json)
        section_name = binding_section or data.get("source")
        if section_name not in summary:
            raise SystemExit(f"binding section {section_name!r} not found in {binding_json}")
        section = summary[section_name]
        return {
            "response_id": section.get("response_id"),
            "request_sha256": section.get("request_sha256"),
            "block_sha256": section.get("encrypted_sha256"),
            "block_chars": section.get("encrypted_chars"),
            "billed_reasoning_tokens": section.get("billed_reasoning_tokens"),
            "source_model": section.get("model"),
            "source_path": section.get("source_path"),
        }
    return {}


def make_case(args: argparse.Namespace) -> dict[str, Any]:
    text, metadata, data = _extract_candidate(
        args.candidate, args.list_key, args.index, args.label, args.text_field
    )
    binding = _resolve_binding(args.candidate, data, args.binding_json, args.binding_section)
    overrides = {
        "response_id": args.response_id,
        "request_sha256": args.request_sha256,
        "block_sha256": args.block_sha256,
        "block_chars": args.block_chars,
        "billed_reasoning_tokens": args.billed_reasoning_tokens,
    }
    binding.update({key: value for key, value in overrides.items() if value is not None})
    actual_sha = _sha_text(text)
    case = {
        "schema_version": 1,
        "case_id": args.case_id or metadata["label"],
        "protocol": "authorized holder adds reference_text, runs reference_eval.py, and returns result JSON only",
        **{key: binding.get(key) for key in REQUIRED_BINDING},
        "block_chars": binding.get("block_chars"),
        "decoder_model": binding.get("source_model") or args.decoder_model,
        "candidate_model": metadata.get("candidate_model") or args.decoder_model,
        "reference_tokenizer": args.reference_tokenizer,
        "candidate_tokenizer": args.candidate_tokenizer,
        "candidate": {
            "text": text,
            "sha256": actual_sha,
            "declared_sha256": metadata.get("declared_sha256"),
            **{key: metadata.get(key) for key in (
                "selection_path", "selection_index", "label", "declared_token_count",
                "declared_target_tokens", "declared_fidelity",
            )},
        },
        "notes": args.notes or [],
    }
    if not args.out:
        raise SystemExit("--out is required")
    _write(args.out, case)
    return case


def audit_case(path: Path) -> dict[str, Any]:
    case = _load(path)
    candidate = case.get("candidate") or {}
    text = candidate.get("text") or case.get("candidate_text")
    actual_sha = _sha_text(text) if isinstance(text, str) else None
    binding_values = {key: case.get(key) for key in REQUIRED_BINDING}
    complete_binding = all(value is not None for value in binding_values.values())
    provider_locatable = case.get("response_id") is not None and case.get("block_sha256") is not None
    audit = {
        "case_path": str(path),
        "case_id": case.get("case_id"),
        "candidate_sha256": actual_sha,
        "declared_candidate_sha256_matches": None
        if actual_sha is None or not candidate.get("sha256")
        else actual_sha == candidate["sha256"],
        "binding": binding_values,
        "provider_locatable": provider_locatable,
        "binding_complete": complete_binding,
        "has_reference": isinstance(case.get("reference_text"), str) and bool(case["reference_text"]),
    }
    if audit["has_reference"]:
        result = reference_eval.evaluate_case(case)
        audit["identity_result"] = {
            "byte_exact": result["metrics"]["raw"]["byte_exact"],
            "string_exact": result["metrics"]["raw"]["string_exact"],
            "word_wer": result["metrics"]["word"]["wer"],
            "word_f1": result["metrics"]["word"]["f1"],
            "token_ids_exact": (result.get("token_ids") or {}).get("exact"),
        }
    audit["status"] = (
        "ready_to_evaluate" if audit["has_reference"]
        else "ready_for_reference_holder" if provider_locatable and audit["declared_candidate_sha256_matches"]
        else "needs_binding_or_hash_check"
    )
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    make = subparsers.add_parser("make-case", help="create a reference request for an authorized holder")
    make.add_argument("--candidate", type=Path, required=True)
    make.add_argument("--list-key")
    make.add_argument("--index", type=int, default=0)
    make.add_argument("--label")
    make.add_argument("--text-field")
    make.add_argument("--case-id")
    make.add_argument("--out", type=Path)
    make.add_argument("--binding-json", type=Path)
    make.add_argument("--binding-section")
    make.add_argument("--response-id")
    make.add_argument("--request-sha256")
    make.add_argument("--block-sha256")
    make.add_argument("--block-chars", type=int)
    make.add_argument("--billed-reasoning-tokens", type=int)
    make.add_argument("--decoder-model")
    make.add_argument("--reference-tokenizer")
    make.add_argument("--candidate-tokenizer")
    make.add_argument("--notes", action="append", default=[])
    make.set_defaults(function=make_case)

    audit = subparsers.add_parser("audit", help="audit requests or scored cases")
    audit.add_argument("cases", nargs="+", type=Path)
    audit.add_argument("--out", type=Path)
    audit.set_defaults(function=None)

    args = parser.parse_args()
    if args.command == "make-case":
        case = make_case(args)
        print(json.dumps({"case_id": case["case_id"], "candidate_sha256": case["candidate"]["sha256"], "out": str(args.out)}))
        return
    rows = [audit_case(path) for path in args.cases]
    output = {"protocol_version": 1, "cases": rows}
    if args.out:
        _write(args.out, output)
    print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
