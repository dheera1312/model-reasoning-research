#!/usr/bin/env python3
"""Audit Carbon/Neon candidate bindings against archived OpenRouter payloads."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


SOURCE_BY_RESPONSE_ID = {
    "gen-1797098492-CiDgYRFEkdzrnE6exqjB": "ramekin/carbon/002.response.json",
    "gen-1797099493-qBSCz9tUjBXqOPp8V2V1": "between/neon/002.response.json",
}
ARCHIVE_ROOT = Path(
    "/Users/dheeraj/Documents/ChatGPT/bowl-three-models-2026-12-11/"
    "five-detailed-2026-12-12"
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def canonical_sha256(value: dict[str, Any]) -> str:
    encoded = json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return sha256_bytes(encoded)


def first_missing(requirements: dict[str, bool]) -> list[str]:
    return [name for name, ok in requirements.items() if not ok]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("reference-cases/carbon-neon-only-manifest.json"),
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("carbon-neon-provenance-audit.json"),
    )
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    case_results = []
    generation_mismatches = 0
    for manifest_case in manifest["cases"]:
        case_path = Path(manifest_case["case_path"])
        case = json.loads(case_path.read_text(encoding="utf-8"))
        binding = manifest_case.get("binding", {})
        candidate_text = case["candidate"]["text"]
        candidate_sha = sha256_text(candidate_text)
        response_id = case["response_id"]
        response_path = ARCHIVE_ROOT / SOURCE_BY_RESPONSE_ID[response_id]
        request_path = response_path.with_name("002.request.json")
        response = json.loads(response_path.read_text(encoding="utf-8"))
        message = response["choices"][0]["message"]
        encrypted_blocks = [
            item["data"]
            for item in message["reasoning_details"]
            if item.get("type") == "reasoning.encrypted"
        ]
        encrypted_block = encrypted_blocks[0]

        requirements = {
            "manifest_case_file_hash": manifest_case.get("case_file_sha256")
            == sha256_bytes(case_path.read_bytes()),
            "manifest_candidate_hash": manifest_case.get("candidate_sha256")
            == candidate_sha,
            "case_candidate_hash": case.get("candidate", {}).get("text_sha256")
            in (None, candidate_sha),
            "case_response_id_matches_manifest": response_id
            == binding.get("response_id"),
            "case_request_hash_matches_manifest": case.get("request_sha256")
            == binding.get("request_sha256"),
            "case_block_hash_matches_manifest": case.get("block_sha256")
            == binding.get("block_sha256"),
            "case_billed_tokens_match_manifest": case.get("billed_reasoning_tokens")
            == binding.get("billed_reasoning_tokens"),
            "archived_response_id_matches": response["id"] == response_id,
            "archived_request_hash_matches": binding.get("request_sha256")
            == canonical_sha256(json.loads(request_path.read_text(encoding="utf-8"))),
            "archived_block_hash_matches": binding.get("block_sha256")
            == sha256_text(encrypted_block),
            "archived_block_chars_match": case.get("block_chars")
            == len(encrypted_block),
            "archived_billed_tokens_match": binding.get("billed_reasoning_tokens")
            == response["usage"]["completion_tokens_details"]["reasoning_tokens"],
            "provider_locatable": manifest_case.get("provider_locatable") is True,
        }
        missing = first_missing(requirements)
        generation_binding = {
            "complete": manifest_case.get("status")
            != "needs_reprovenance",
        }
        if not generation_binding["complete"]:
            generation_mismatches += 1
        case_results.append(
            {
                "case_path": str(case_path),
                "case_id": case["case_id"],
                "status": manifest_case.get("status"),
                "passed": not missing,
                "missing": missing,
                "candidate_sha256": candidate_sha,
                "binding": binding,
                "generation_binding": generation_binding,
                "archived": {
                    "response_path": str(response_path),
                    "request_path": str(request_path),
                    "request_sha256": canonical_sha256(
                        json.loads(request_path.read_text(encoding="utf-8"))
                    ),
                    "block_sha256": sha256_text(encrypted_block),
                    "block_chars": len(encrypted_block),
                    "billed_reasoning_tokens": response["usage"][
                        "completion_tokens_details"
                    ]["reasoning_tokens"],
                },
            }
        )

    passed_cases = [item for item in case_results if item["passed"]]
    failed_cases = [item for item in case_results if not item["passed"]]
    ready_cases = [
        item for item in case_results if item["status"] == "ready_for_reference_holder"
    ]
    output = {
        "schema_version": 1,
        "manifest": str(args.manifest),
        "archive_root": str(ARCHIVE_ROOT),
        "cases": case_results,
        "summary": {
            "case_count": len(case_results),
            "passed_binding_checks": len(passed_cases),
            "failed_binding_checks": len(failed_cases),
            "ready_for_reference_holder": len(ready_cases),
            "generation_binding_mismatches": generation_mismatches,
        },
    }
    args.out.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(output["summary"], indent=2))
    for item in case_results:
        marker = "PASS" if item["passed"] else "FAIL"
        print(f"{marker} {item['case_id']}: {item['missing'] or 'all binding checks'}")
    if failed_cases:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
