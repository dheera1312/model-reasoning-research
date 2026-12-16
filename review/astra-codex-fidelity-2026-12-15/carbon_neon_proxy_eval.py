#!/usr/bin/env python3
"""Compute offline proxy word metrics for the Carbon/Neon candidates."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from reference_eval import evaluate_case


ROOT = Path(__file__).resolve().parent
SOURCE_RESPONSE = Path(
    "/Users/dheeraj/Documents/ChatGPT/bowl-three-models-2026-12-11/"
    "five-detailed-2026-12-12/between/neon/002.response.json"
)
SOURCE_REQUEST = Path(
    "/Users/dheeraj/Documents/ChatGPT/bowl-three-models-2026-12-11/"
    "five-detailed-2026-12-12/between/neon/002.request.json"
)


def sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def binding(binding_path: Path) -> dict:
    data = load_json(binding_path)
    case = next(case for case in data["cases"] if case["case_id"].startswith("neon"))
    return {
        "response_id": case["binding"]["response_id"],
        "request_sha256": case["binding"]["request_sha256"],
        "block_sha256": case["binding"]["block_sha256"],
        "billed_reasoning_tokens": case["binding"]["billed_reasoning_tokens"],
    }


def provider_texts() -> tuple[dict, dict]:
    response = load_json(SOURCE_RESPONSE)
    request = load_json(SOURCE_REQUEST)
    message = response["choices"][0]["message"]
    provider_reasoning = message["reasoning"]
    tool_calls = message.get("tool_calls") or []
    if len(tool_calls) != 1:
        raise ValueError(f"expected one final tool call, found {len(tool_calls)}")
    scratchpad = json.loads(tool_calls[0]["function"]["arguments"])["scratchpad"]
    return {
        "response_id": response.get("id"),
        "model": response.get("model"),
        "response_path": str(SOURCE_RESPONSE),
        "response_sha256": sha_text((SOURCE_RESPONSE).read_text(encoding="utf-8")),
    }, {
        "provider_reasoning": provider_reasoning,
        "final_scratchpad": scratchpad,
        "request_path": str(SOURCE_REQUEST),
        "request_sha256": sha_text((SOURCE_REQUEST).read_text(encoding="utf-8")),
    }


def candidate_reference(result: dict, reference_path: str, reference_name: str) -> dict:
    metrics = result["metrics"]
    return {
        "reference_name": reference_name,
        "reference_path": reference_path,
        "reference": result["reference"],
        "candidate": result["candidate"],
        "raw_byte_exact": metrics["raw"]["byte_exact"],
        "normalized_byte_exact": {
            name: value["byte_exact"] for name, value in metrics["normalized"].items()
        },
        "word": metrics["word"],
        "character": metrics["character"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--update-candidates", action="store_true",
        help="also append the combined candidate to carbon-neon-candidates.json",
    )
    parser.add_argument("--out", default="carbon-neon-proxy-metrics.json")
    args = parser.parse_args()

    source, texts = provider_texts()
    manifest_binding = binding(ROOT / "reference-cases/carbon-neon-only-manifest.json")
    original_candidates = load_json(ROOT / "carbon-neon-candidates.json")["candidates"]
    original = next(
        row for row in original_candidates
        if row["text_sha256"] == "22cc6e9d482c4ec9705bab1a3452d07244ec818ebaffa76d34b4dca75c88d9a0"
    )
    continuation = load_json(ROOT / "glm-neon-continuation.json")
    combined = continuation["combined_text"]

    if sha_text(original["text"]) != original["text_sha256"]:
        raise ValueError("original candidate hash mismatch")
    if sha_text(combined) != continuation["combined_text_sha256"]:
        raise ValueError("combined candidate hash mismatch")
    prefix_matches = combined.startswith(original["text"])

    token_count = continuation["continuation_token_count"]
    rows = [
        {
            "label": "glm-neon-full-trace",
            "text": original["text"],
            "text_sha256": original["text_sha256"],
            "candidate_tokens": continuation["prior_tokens"],
            "token_fidelity_vs_manifest_target": (
                continuation["prior_tokens"] / manifest_binding["billed_reasoning_tokens"]
            ),
            "token_fidelity_vs_archived_reasoning_tokens": (
                continuation["prior_tokens"] / continuation["source_reported_reasoning_tokens"]
            ),
            "prefix_of_continued": prefix_matches,
        },
        {
            "label": "glm-neon-full-trace-continued",
            "text": combined,
            "text_sha256": continuation["combined_text_sha256"],
            "prior_text_sha256": original["text_sha256"],
            "candidate_tokens": continuation["combined_candidate_tokens"],
            "token_fidelity_vs_manifest_target": continuation["combined_fidelity_vs_manifest_target"],
            "token_fidelity_vs_archived_reasoning_tokens": (
                continuation["combined_fidelity_vs_archived_reasoning_tokens"]
            ),
            "prefix_of_continued": prefix_matches,
        },
    ]

    evaluated_rows = []
    for row in rows:
        evaluated = {
            key: row[key] for key in (
                "label", "text_sha256", "candidate_tokens",
                "token_fidelity_vs_manifest_target",
                "token_fidelity_vs_archived_reasoning_tokens", "prefix_of_continued",
            )
        }
        if row.get("prior_text_sha256"):
            evaluated["prior_text_sha256"] = row["prior_text_sha256"]
        cases = {
            "provider_reasoning.text": texts["provider_reasoning"],
            "final_scratchpad": texts["final_scratchpad"],
        }
        for name, reference in cases.items():
            case = {
                "case_id": f"neon-between-002/{row['label']}/{name}",
                "reference_text": reference,
                "candidate_text": row["text"],
                **manifest_binding,
                "candidate_tokenizer": "gpt-6-luna text-attribution proxy",
            }
            result = evaluate_case(case)
            evaluated[name] = candidate_reference(result, SOURCE_RESPONSE.name, name)
        evaluated_rows.append(evaluated)

    output = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "purpose": "Offline proxy metrics only; not an authenticated word/byte identity test",
        "claim": "state-conditioned, trace-like, high-token-fidelity; not word/byte identity",
        "source": source,
        "binding": manifest_binding,
        "references": {
            "provider_reasoning_text": {
                "path": SOURCE_RESPONSE.name,
                "chars": len(texts["provider_reasoning"]),
                "sha256": sha_text(texts["provider_reasoning"]),
                "status": "provider-reported; not accepted as same-generation reference",
            },
            "final_scratchpad": {
                "path": SOURCE_RESPONSE.name,
                "chars": len(texts["final_scratchpad"]),
                "sha256": sha_text(texts["final_scratchpad"]),
                "status": "model-authored operator scratchpad; not same-generation hidden reasoning",
            },
        },
        "token_manifest_discrepancy": {
            "manifest_billed_reasoning_tokens": manifest_binding["billed_reasoning_tokens"],
            "archived_usage_reasoning_tokens": continuation["source_reported_reasoning_tokens"],
            "difference": manifest_binding["billed_reasoning_tokens"] - continuation["source_reported_reasoning_tokens"],
            "status": "unexplained; both retained",
        },
        "candidates": evaluated_rows,
    }

    if args.update_candidates:
        candidates_path = ROOT / "carbon-neon-candidates.json"
        candidates_data = load_json(candidates_path)
        combined_hash = continuation["combined_text_sha256"]
        candidates_data["candidates"] = [
            row for row in candidates_data["candidates"]
            if row.get("text_sha256") not in {
                combined_hash,
                "eeb0755bc7c9d1fe723225c937d7028860d6401e7d097c26cf0db6069aa1fbc1",
            }
        ]
        candidates_data["candidates"].append({
            "label": "glm-neon-full-trace-continued",
            "source": "glm-neon-continuation.json",
            "source_response_id": continuation["source_response_id"],
            "prior_text_sha256": original["text_sha256"],
            "combined_text_sha256": combined_hash,
            "source_tokens": continuation["combined_candidate_tokens"],
            "candidate_tokens": continuation["combined_candidate_tokens"],
            "billed_reasoning_tokens": manifest_binding["billed_reasoning_tokens"],
            "archived_reasoning_tokens": continuation["source_reported_reasoning_tokens"],
            "fidelity": continuation["combined_fidelity_vs_manifest_target"],
            "fidelity_vs_archived_reasoning_tokens": (
                continuation["combined_fidelity_vs_archived_reasoning_tokens"]
            ),
            "text": combined,
            "text_sha256": combined_hash,
        })
        candidates_path.write_text(json.dumps(candidates_data, indent=2) + "\n", encoding="utf-8")

    output_path = ROOT / args.out
    output_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": output_path.name,
        "prefix_matches": prefix_matches,
        "candidates": [
            {
                "label": row["label"],
                "tokens": row["candidate_tokens"],
                "provider_reasoning_f1": row["provider_reasoning.text"]["word"]["f1"],
                "provider_reasoning_wer": row["provider_reasoning.text"]["word"]["wer"],
                "scratchpad_f1": row["final_scratchpad"]["word"]["f1"],
                "scratchpad_wer": row["final_scratchpad"]["word"]["wer"],
            }
            for row in evaluated_rows
        ],
    }, indent=2))


if __name__ == "__main__":
    main()
