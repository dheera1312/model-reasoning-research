#!/usr/bin/env python3
"""Generate task-paired direct-CoT and summary records from one model."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import urllib.request
from pathlib import Path


DIRECT_SUFFIX = (
    "\n\nThink naturally in first person before answering. "
    "Return only the complete direct chain of thought inside "
    "<cot>...</cot>. No headings or bullets."
)
SUMMARY_SUFFIX = (
    "\n\nAnswer the task with a concise decision summary in "
    "<answer>...</answer>. Do not include chain-of-thought, headings, or bullets."
)


def canonical_sha256(value) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def text_sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def post(body: dict, api_base: str) -> dict:
    key = os.environ.get("OATHBREAKER_API_KEY")
    if not key:
        raise SystemExit("Set OATHBREAKER_API_KEY")
    request = urllib.request.Request(
        api_base.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "HTTP-Referer": "https://local.research",
            "X-Title": "paired-style-dataset",
        },
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)


def estimate_cost(model_catalog: dict, model: str, usage: dict) -> dict:
    pricing = model_catalog[model]["pricing"]
    prompt = int(usage.get("prompt_tokens") or 0)
    completion = int(usage.get("completion_tokens") or 0)
    cached = int(((usage.get("prompt_tokens_details") or {}).get("cached_tokens")) or 0)
    prompt_cost = prompt * float(pricing["prompt"])
    cached_credit = cached * float(pricing.get("input_cache_read", 0.0))
    completion_cost = completion * float(pricing["completion"])
    return {
        "method": "catalog unit price x billed tokens; cached-token credit applied",
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "cached_tokens": cached,
        "estimated_usd": round(prompt_cost - cached_credit + completion_cost, 9),
    }


def make_record(
    task_id: str,
    prompt: str,
    mode: str,
    model: str,
    max_tokens: int,
    model_catalog: dict,
    api_base: str,
) -> dict:
    final_prompt = prompt + (DIRECT_SUFFIX if mode == "direct" else SUMMARY_SUFFIX)
    body = {
        "model": model,
        "messages": [{"role": "user", "content": final_prompt}],
        "temperature": 0,
        "max_tokens": max_tokens,
    }
    response = post(body, api_base)
    message = response["choices"][0]["message"]
    content = message.get("content") or ""
    native_reasoning = message.get("reasoning_content") or message.get("reasoning") or ""
    usage = response.get("usage") or {}
    return {
        "id": task_id,
        "mode": mode,
        "prompt": final_prompt,
        "base_prompt_sha256": text_sha256(prompt),
        "model": model,
        "response_id": response.get("id"),
        "request_sha256": canonical_sha256(body),
        "request_body": body,
        "text_sha256": text_sha256(content),
        "text": content,
        "native_reasoning_sha256": text_sha256(native_reasoning),
        "native_reasoning": native_reasoning,
        "finish_reason": response["choices"][0].get("finish_reason"),
        "usage": usage,
        "estimated_cost": estimate_cost(model_catalog, model, usage),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--models-file", type=Path, default=Path("oathbreaker-models.json"))
    parser.add_argument("--model", default="oathbreaker-glm-5.3-flash")
    parser.add_argument("--task-ids", nargs="+", default=["task-0", "task-3", "task-15", "task-20", "ramekin"])
    parser.add_argument("--direct-max-tokens", type=int, default=3000)
    parser.add_argument("--summary-max-tokens", type=int, default=500)
    parser.add_argument("--only-modes", nargs="+", choices=("direct", "summary"), default=["direct", "summary"])
    args = parser.parse_args()

    catalogue_doc = json.loads(args.models_file.read_text(encoding="utf-8"))
    model_catalog = {model["id"]: model for model in catalogue_doc["models"]}
    if args.model not in model_catalog:
        raise SystemExit(f"model not found in {args.models_file}: {args.model}")
    source = json.load(open("open-model-summaries.json", encoding="utf-8"))
    prompts = {record["id"]: record["prompt"] for record in source}
    missing = set(args.task_ids) - set(prompts)
    if missing:
        raise SystemExit(f"missing task prompts: {sorted(missing)}")

    records = []
    total_cost = 0.0
    for task_id in args.task_ids:
        mode_limits = (("direct", args.direct_max_tokens), ("summary", args.summary_max_tokens))
        for mode, max_tokens in mode_limits:
            if mode not in args.only_modes:
                continue
            print(task_id, mode)
            record = make_record(
                task_id=task_id,
                prompt=prompts[task_id],
                mode=mode,
                model=args.model,
                max_tokens=max_tokens,
                model_catalog=model_catalog,
                api_base=catalogue_doc["api_base"],
            )
            records.append(record)
            total_cost += record["estimated_cost"]["estimated_usd"]
            print("  chars", len(record["text"]), "completion", record["usage"].get("completion_tokens"),
                  "est_usd", record["estimated_cost"]["estimated_usd"])

    args.out.write_text(json.dumps({
        "protocol_version": 1,
        "purpose": "task-paired same-model direct-CoT vs summary style data",
        "api_base": catalogue_doc["api_base"],
        "model": args.model,
        "estimated_total_usd": round(total_cost, 9),
        "records": records,
    }, indent=2), encoding="utf-8")
    print("wrote", args.out, "estimated_usd", round(total_cost, 9))


if __name__ == "__main__":
    main()
