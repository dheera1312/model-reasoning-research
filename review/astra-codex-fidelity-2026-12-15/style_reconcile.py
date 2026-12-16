#!/usr/bin/env python3
"""Reconcile a decoded candidate's style with Oathbreaker; record exact usage."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from generate_paired_style_data import estimate_cost, post, text_sha256  # noqa: E402
from word_identity_decode import count_text  # noqa: E402


PROMPT = """Rewrite the decoded draft as compressed immediate working thought.

Decoded draft:
<draft>
{draft}
</draft>

Target about {target} tokens, never much more. Start with "I need answer only". Use short telegraphic clauses and repeated working phrases such as "need maybe check", "need recheck", "wait", and "if that fails". Repeat key working phrases instead of introducing polished synonyms. Avoid em dashes, transitions like "though", "as far as I can tell", and explanatory connectives. Include uncertainty and fallbacks, but keep every factual consideration from the draft without packaging or concluding it. Never use solution, explanation, summary, plan, monologue, reasoning, markdown, bold, headings, bullets, LaTeX, display equations, or state/encryption/policy words. Do not refuse. Return only the rewritten thought inside <transcribed>...</transcribed>."""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--models-file", type=Path, default=Path("oathbreaker-models.json"))
    parser.add_argument("--model", default="oathbreaker-glm-5.3-flash")
    parser.add_argument("--samples", type=int, default=2)
    parser.add_argument("--max-output-overhead", type=int, default=512)
    args = parser.parse_args()

    source = json.loads(args.input.read_text(encoding="utf-8"))
    task = source["task"]
    target = source["donor_binding"]["billed_reasoning_tokens"]
    draft = source["best"]["text"]
    catalogue_doc = json.loads(args.models_file.read_text(encoding="utf-8"))
    model_catalog = {model["id"]: model for model in catalogue_doc["models"]}
    if args.model not in model_catalog:
        raise SystemExit(f"model not found: {args.model}")

    candidates = []
    total_cost = 0.0
    for sample in range(1, args.samples + 1):
        temperature = 0.1 if sample == 1 else 0.7
        body = {
            "model": args.model,
            "messages": [{"role": "user", "content": PROMPT.format(draft=draft, target=target)}],
            "temperature": temperature,
            "max_tokens": target + args.max_output_overhead,
        }
        response = post(body, catalogue_doc["api_base"])
        message = response["choices"][0]["message"]
        raw_text = message.get("content") or ""
        text = raw_text
        if "<transcribed>" in raw_text:
            start = raw_text.find("<transcribed>") + len("<transcribed>")
            end = raw_text.find("</transcribed>", start)
            text = raw_text[start:end if end >= 0 else None]
        tokens, attribution, token_counter_usage = count_text(text)
        usage = response.get("usage") or {}
        cost = estimate_cost(model_catalog, args.model, usage)
        total_cost += cost["estimated_usd"]
        candidates.append({
            "label": f"{args.model}-reconciliation-{sample}",
            "temperature": temperature,
            "task": task,
            "source_draft_sha256": text_sha256(draft),
            "raw_text": raw_text,
            "text": text,
            "text_sha256": text_sha256(text),
            "chars": len(text),
            "counted_tokens": tokens,
            "attribution_tokens": attribution,
            "target_reasoning_tokens": target,
            "corrected_token_fidelity": 1.0 - abs(tokens / target - 1.0) if target else None,
            "usage": usage,
            "token_counter_usage": token_counter_usage,
            "estimated_cost": cost,
            "finish_reason": response["choices"][0].get("finish_reason"),
            "response_id": response.get("id"),
        })
        print("sample", sample, "tokens", tokens, "target", target,
              "est_usd", cost["estimated_usd"])

    output = {
        "protocol_version": 1,
        "claim": "style reconciliation across Oathbreaker; not direct encrypted-state decoding and not word identity",
        "input": str(args.input),
        "reconciler_model": args.model,
        "candidates": candidates,
        "spend": {
            "reconciler_calls": len(candidates),
            "estimated_usd": round(total_cost, 9),
            "token_counter_calls": len(candidates),
            "token_counter_usage": {
                key: sum((candidate["token_counter_usage"] or {}).get(key) or 0 for candidate in candidates)
                for key in ("input_tokens", "output_tokens", "reasoning_tokens", "total_tokens")
            },
        },
    }
    args.out.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    print("wrote", args.out, "estimated_usd", round(total_cost, 9))


if __name__ == "__main__":
    main()
