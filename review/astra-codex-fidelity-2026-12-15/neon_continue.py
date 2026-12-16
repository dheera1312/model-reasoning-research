#!/usr/bin/env python3
"""Append one conservative Neon continuation and preserve its exact binding."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
import argparse
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE_RESPONSE = Path(
    "/Users/dheeraj/Documents/ChatGPT/bowl-three-models-2026-12-11/"
    "five-detailed-2026-12-12/between/neon/002.response.json"
)
SOURCE_REQUEST = Path(
    "/Users/dheeraj/Documents/ChatGPT/bowl-three-models-2026-12-11/"
    "five-detailed-2026-12-12/between/neon/002.request.json"
)
PRIOR = HERE / "glm-neon-full-trace.json"
BODY_OUT = HERE / "glm-neon-continuation-request.json"
OUT = HERE / "glm-neon-continuation.json"
MODEL = "z-ai/glm-5.3"
TARGET_GAP = 984
CONTINUE_PROMPT = (
    f"Continue the exact same hidden first-person working reasoning from where "
    f"the preceding assistant message stopped. Preserve its tense, voice, "
    f"vocabulary, ordering, uncertainty, self-corrections, alternatives, "
    f"fallbacks, punctuation and concrete numbers. Do not repeat prior text, "
    f"summarize, answer, explain, use headings, bullets, markdown, or mention "
    f"hidden state, encryption or policy. Output only the additional reasoning "
    f"inside <transcribed>...</transcribed>. Aim for about {TARGET_GAP} source "
    f"tokens, then stop at the latest natural check or unfinished detail."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def output_archived_reasoning_tokens(source_response: dict) -> int | None:
    value = (
        source_response.get("usage", {})
        .get("completion_tokens_details", {})
        .get("reasoning_tokens")
    )
    return int(value) if isinstance(value, (int, float)) else None


def extract_transcribed(text: str) -> str:
    match = re.search(r"<transcribed>\s*(.*?)\s*</transcribed>", text, re.DOTALL)
    if not match:
        return text.strip()
    return match.group(1).strip()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--use-raw", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    prior = json.loads(PRIOR.read_text(encoding="utf-8"))
    source_response = json.loads(SOURCE_RESPONSE.read_text(encoding="utf-8"))
    source_request = json.loads(SOURCE_REQUEST.read_text(encoding="utf-8"))
    prior_text = prior["best_text"]

    messages = source_request["messages"][:-1] + [
        {"role": "assistant", "content": prior_text},
        {"role": "user", "content": CONTINUE_PROMPT},
    ]
    body = {
        "model": MODEL,
        "messages": messages,
        "temperature": 0,
        "max_tokens": 4096,
    }
    request_bytes = json.dumps(
        body, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    BODY_OUT.write_text(json.dumps(body, indent=2, ensure_ascii=False), encoding="utf-8")

    request = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=request_bytes,
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + os.environ.get("OPENROUTER_API_KEY", ""),
        },
        method="POST",
    )
    raw_path = HERE / "glm-neon-continuation-raw.json"
    if args.dry_run:
        print(
            json.dumps(
                {
                    "source_response_id": source_response["id"],
                    "source_request_sha256": sha256_bytes(SOURCE_REQUEST.read_bytes()),
                    "source_response_sha256": sha256_bytes(SOURCE_RESPONSE.read_bytes()),
                    "request_sha256": sha256_bytes(request_bytes),
                    "request_bytes": len(request_bytes),
                    "prior_chars": len(prior_text),
                    "target_source_tokens": TARGET_GAP,
                    "dry_run": True,
                },
                indent=2,
            )
        )
        return
    if args.use_raw and raw_path.exists():
        result = json.loads(raw_path.read_text(encoding="utf-8"))
    else:
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                result = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            raise SystemExit(f"HTTP {error.code}: {detail}")
        raw_path.write_text(
            json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    (HERE / "glm-neon-continuation-raw.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    message = result["choices"][0]["message"]
    raw_content = message.get("content") or ""
    continuation = extract_transcribed(raw_content)
    combined = prior_text + continuation
    usage = result["usage"]
    counter_path = HERE / "glm-neon-continuation-token-count.json"
    token_count = json.loads(counter_path.read_text(encoding="utf-8")) if counter_path.exists() else None
    combined_tokens = token_count["combined_tokens"] if token_count else None
    manifest_target = prior["billed_reasoning_tokens"]
    archived_tokens = output_archived_reasoning_tokens(source_response)

    output = {
        "schema_version": 1,
        "claim": "state-conditioned continuation; not word identity without reference",
        "source_response_path": str(SOURCE_RESPONSE),
        "source_request_path": str(SOURCE_REQUEST),
        "source_response_sha256": sha256_bytes(SOURCE_RESPONSE.read_bytes()),
        "source_request_sha256": sha256_bytes(SOURCE_REQUEST.read_bytes()),
        "source_response_id": source_response["id"],
        "source_billed_reasoning_tokens": prior["billed_reasoning_tokens"],
        "source_reported_reasoning_tokens": source_response["usage"]
        .get("completion_tokens_details", {})
        .get("reasoning_tokens"),
        "continuation_response_id": result["id"],
        "continuation_model": result["model"],
        "continuation_provider": result["provider"],
        "continuation_finish_reason": result["choices"][0].get("finish_reason"),
        "continuation_request_sha256": sha256_bytes(request_bytes),
        "continuation_prompt": CONTINUE_PROMPT,
        "continuation_target_source_tokens": TARGET_GAP,
        "continuation_completion_tokens": usage.get("completion_tokens"),
        "continuation_completion_reasoning_tokens": usage.get(
            "completion_tokens_details", {}
        ).get("reasoning_tokens"),
        "continuation_raw_text": raw_content,
        "continuation_text_sha256": sha256_text(continuation),
        "continuation_token_count": json.loads(
            (HERE / "glm-neon-continuation-token-count.json").read_text(
                encoding="utf-8"
            )
        ) if (HERE / "glm-neon-continuation-token-count.json").exists() else None,
        "prior_text_sha256": sha256_text(prior_text),
        "combined_text": combined,
        "combined_text_sha256": sha256_text(combined),
        "prior_tokens": prior["best_source_tokens"],
        "combined_candidate_tokens": combined_tokens,
        "combined_fidelity_vs_manifest_target": (
            1 - abs(combined_tokens / manifest_target - 1)
            if combined_tokens else None
        ),
        "combined_fidelity_vs_archived_reasoning_tokens": (
            1 - abs(combined_tokens / archived_tokens - 1)
            if combined_tokens and archived_tokens else None
        ),
        "token_count_path": "glm-neon-continuation-token-count.json",
        "fidelity_basis": "API text attribution minus 4-token message overhead; measured on combined visible text",
        "usage": usage,
        "elapsed_s": result.get("elapsed_s"),
    }
    OUT.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        json.dumps(
            {
                "response_id": result["id"],
                "completion_tokens": usage.get("completion_tokens"),
                "continuation_chars": len(continuation),
                "combined_chars": len(combined),
                "combined_candidate_tokens": output["combined_candidate_tokens"],
                "cost": usage.get("cost"),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
