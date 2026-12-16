#!/usr/bin/env python3
"""Repackage the corrected Neon continuation into the reference bundle."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).parent
REQUEST_PATH = ROOT / "reference-cases/neon-between-002-glm-continued.reference-request.json"
MANIFEST_PATH = ROOT / "reference-cases/carbon-neon-only-manifest.json"
CONTINUATION_PATH = ROOT / "glm-neon-continuation.json"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    continuation = json.loads(CONTINUATION_PATH.read_text(encoding="utf-8"))
    request = json.loads(REQUEST_PATH.read_text(encoding="utf-8"))
    candidate = request["candidate"]
    candidate["sha256"] = continuation["combined_text_sha256"]
    candidate["declared_token_count"] = continuation["combined_candidate_tokens"]
    candidate["declared_fidelity"] = continuation[
        "combined_fidelity_vs_manifest_target"
    ]
    candidate["archived_reasoning_tokens"] = continuation[
        "source_reported_reasoning_tokens"
    ]
    candidate["declared_fidelity_vs_archived"] = continuation[
        "combined_fidelity_vs_archived_reasoning_tokens"
    ]
    candidate["text"] = continuation["combined_text"]
    request["notes"] = [
        "Combined staged GLM trace; strict prefix extension of the original candidate.",
        "Token fidelity 90.93% versus the 7,870 billed and archived reasoning-token targets.",
        "The original candidate is a strict prefix of this corrected continuation.",
        "Style gate passes, but direct-style LLRs remain negative and proxy overlap is low; reference evaluation is still required.",
    ]
    encoded = json.dumps(request, indent=2, ensure_ascii=False) + "\n"
    REQUEST_PATH.write_text(encoded, encoding="utf-8")
    request_hash = sha256_bytes(REQUEST_PATH.read_bytes())

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    for entry in manifest["cases"]:
        entry["generation_binding_complete"] = True
        if entry["case_id"] == "carbon-ramekin-002-glm-full-trace":
            entry.pop("generation_warning", None)
            entry["status"] = "ready_for_reference_holder"
        if entry["case_id"] == "neon-between-002-glm-full-trace-continued":
            entry["case_file_sha256"] = request_hash
            entry["candidate_sha256"] = candidate["sha256"]
            entry["status"] = "ready_for_reference_holder"
    MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "request_sha256": request_hash,
        "candidate_sha256": candidate["sha256"],
        "candidate_tokens": candidate["declared_token_count"],
        "fidelity": candidate["declared_fidelity"],
    }, indent=2))


if __name__ == "__main__":
    main()
