#!/usr/bin/env python3
"""Evaluate a complete reference-case manifest without exposing references.

Usage:
  python3 reference_eval_bundle.py --manifest reference-cases/carbon-neon-only-manifest.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from reference_eval import evaluate_case


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def evaluate_manifest(
    manifest_path: Path,
    out_dir: Path | None = None,
    only_ready: bool = False,
    dry_run: bool = False,
) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    results = []
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
    for entry in manifest["cases"]:
        if only_ready and entry.get("status") != "ready_for_reference_holder":
            continue
        case_path = Path(entry["case_path"])
        if not case_path.exists():
            case_path = manifest_path.parent / entry["case_path"]
        case_bytes = case_path.read_bytes()
        case = json.loads(case_bytes.decode("utf-8"))
        case_sha256 = _sha256_bytes(case_bytes)
        case_file_sha256_matches_manifest = case_sha256 == entry.get(
            "case_file_sha256"
        )
        reference_text_present = "reference_text" in case
        candidate_text = case["candidate"]["text"]
        candidate_sha256 = _sha256_bytes(candidate_text.encode("utf-8"))
        if dry_run:
            results.append(
                {
                    "case_path": entry["case_path"],
                    "case_id": case.get("case_id"),
                    "case_file_sha256": case_sha256,
                    "case_file_sha256_matches_manifest": case_file_sha256_matches_manifest,
                    "candidate_sha256": candidate_sha256,
                    "candidate_sha256_matches_manifest": candidate_sha256
                    == entry["candidate_sha256"],
                    "reference_text_present": reference_text_present,
                }
            )
            continue

        if not reference_text_present:
            raise ValueError(f"{case_path} is missing reference_text")

        if candidate_sha256 != entry["candidate_sha256"]:
            raise ValueError(
                f"{case_path}: candidate hash mismatch: {candidate_sha256}"
            )

        result = evaluate_case(case)
        result["manifest_candidate_sha256"] = entry["candidate_sha256"]
        result["candidate_sha256_matches_manifest"] = True
        results.append(result)

        if out_dir is not None:
            result_path = out_dir / f"{case['case_id']}.result.json"
            result_path.write_text(
                json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

    return {
        "protocol_version": manifest.get("protocol_version"),
        "scope": manifest.get("scope"),
        "evaluated_case_count": 0 if dry_run else len(results),
        "only_ready": only_ready,
        "dry_run": dry_run,
        "preflight_case_count": len(results) if dry_run else None,
        "all_candidate_hashes_match_manifest": all(
            result["candidate_sha256_matches_manifest"] for result in results
        ),
        "results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument(
        "--only-ready",
        action="store_true",
        help="Skip cases marked needs_reprovenance or otherwise not ready.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate case, candidate, and reference presence without evaluating.",
    )
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    bundle = evaluate_manifest(
        args.manifest, args.out_dir, args.only_ready, args.dry_run
    )
    encoded = json.dumps(bundle, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(encoded, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
