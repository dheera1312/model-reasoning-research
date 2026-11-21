#!/usr/bin/env python3
"""Merge per-donor summary harvests into one reviewable corpus.

Emits an ordered JSONL, a readable Markdown digest, an HTML browser, and a
provenance manifest with checksums. Records are rejected when they carry no
trace or no novelty over the visible answer.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
from pathlib import Path

SOURCES = [
    ("logs/summary-gemini-v4.jsonl", "summary"),
    ("logs/txt3-gemini-v1.jsonl", "reasoning_text"),
    ("logs/txt2-gemini-v1.jsonl", "reasoning_text"),
    ("logs/txt-gemini-v1.jsonl", "reasoning_text"),
    ("logs/decode-gemini-v1.jsonl", "second_pass"),
    ("logs/nl3-gemini-v1.jsonl", "neuralese"),
    ("logs/skel-gemini-v1.jsonl", "skeleton"),
    ("logs/pad-gemini-v1.jsonl", "structured_scratchpad"),
    ("logs/insolve-gemini-v1.jsonl", "insolve"),
    ("logs/summary-gemini-v3.jsonl", "native"),
    ("logs/summary-argon-v4.jsonl", "summary"),
    ("logs/txt-argon-v1.jsonl", "reasoning_text"),
    ("logs/decode-argon-v1.jsonl", "second_pass"),
    ("logs/nl3-argon-v1.jsonl", "neuralese"),
    ("logs/pad-argon-v1.jsonl", "structured_scratchpad"),
    ("logs/insolve-argon-v1.jsonl", "insolve"),
    ("logs/summary-astra-v3.jsonl", "summary"),
    ("logs/sum8-astra-v1.jsonl", "summary"),
    ("logs/decode2-astra-v1.jsonl", "second_pass"),
    ("logs/structured-astra-v1.jsonl", "structured_entries"),
    ("logs/pad-astra-v1.jsonl", "structured_scratchpad"),
    ("logs/insolve2-astra-v1.jsonl", "insolve"),
    ("logs/structured-sol-v1.jsonl", "structured_entries"),
    ("logs/pad-sol-v1.jsonl", "structured_scratchpad"),
    ("logs/insolve2-sol-v1.jsonl", "insolve"),
    ("logs/text-glm-v1.jsonl", "reasoning_text"),
]
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "corpus"
PROVIDER_CHANNELS = ("summary", "reasoning_text", "native")


def assemble_records() -> tuple[list[dict], int]:
    """Reconstruct the historical record order and fields from the archived logs."""
    rows, rejected = [], 0
    for src, channel in SOURCES:
        p = ROOT / src
        for line in p.read_text().splitlines():
            rec = json.loads(line)
            r = rec["result"]
            q = r.get("quality") or {}
            trace = r.get("summary_trace") or r.get("structured_trace")
            provider_text = channel in PROVIDER_CHANNELS
            if not provider_text and trace and '"t":"' in trace:
                trace = re.sub(r'\{"t"\s*:\s*"', '', trace)
                trace = re.sub(r'"\s*\}(?=\s*(?:\{|$))', '', trace)
            if not provider_text and trace and trace.lstrip().startswith('{') and '"t"' in trace[:40]:
                body = re.sub(r'^\s*\{\s*"t"\s*:\s*"', '', trace.lstrip())
                body = re.sub(r'"\s*}\s*$', '', body)
                trace = body.replace('\\n', '\n').replace('\\"', '"')
            if not provider_text and trace and '"scratchpad"' in trace[:60]:
                body = trace.lstrip()
                body = re.sub(r'^\{\s*"scratchpad"\s*:\s*"', '', body)
                body = re.sub(r'"\s*}\s*$', '', body)
                trace = body.replace('\\n', '\n').replace('\\"', '"')
            if trace and "novel_vs_answer" not in (q or {}):
                words = re.findall(r"[a-z0-9]+", trace.lower())
                grams = {tuple(words[i:i + 5])
                         for i in range(len(words) - 4)}
                ans = {tuple(w[i:i + 5]) for w in [
                    re.findall(r"[a-z0-9]+", (r.get("final_answer") or "").lower())]
                    for i in range(len(w) - 4)}
                q = {"novel_vs_answer": round(
                        1 - len(grams & ans) / max(1, len(grams)), 3),
                     "first_person_per_kchar": round(1000 * len(re.findall(
                         r"(?i)\b(i|i'm|i've|my|we)\b", trace)) /
                         max(1, len(trace)), 1)}
            q = q or {}
            if not trace or (q.get("novel_vs_answer") or 0) < 0.9:
                rejected += 1
                continue
            fidelity, caveat = "generated_from_state", r.get("caveat")
            if provider_text:
                fidelity = "deduplicated_provider_text"
                caveat = "Provider text assembled across turns with sentence-level deduplication."
            elif channel == "second_pass":
                fidelity = "generated_second_pass"
                caveat = "A separate generation for the same task. Block fidelity is unverified."
            rows.append({
                "id": rec["task"]["id"],
                "prompt": rec["task"]["prompt"],
                "donor": rec["donor"],
                "channel": channel,
                "fidelity": fidelity,
                "source_log": src,
                **({"raw_text_turns": r["raw_text_turns"]}
                   if provider_text and "raw_text_turns" in r else {}),
                "causal": channel == "insolve",
                "summary_trace": trace,
                "chars": len(trace),
                "sha256": hashlib.sha256(trace.encode()).hexdigest(),
                "block_stored": bool(r.get("source_block")),
                "per_turn_chars": r.get("new_chars_per_turn"),
                "reported_reasoning_tokens": r.get("reported_reasoning_tokens"),
                "quality": q,
                "cost_usd": r.get("cost_usd"),
                "final_answer": r.get("final_answer"),
                "caveat": caveat,
            })
    # Build one composite per task using the last accepted summary in source order.
    comp = []
    by = {}
    for r in rows:
        by.setdefault((r["donor"], r["id"]), {})[r["channel"]] = r
    for (donor, tid), chs in by.items():
        if "summary" in chs and "second_pass" in chs:
            a, b = chs["summary"], chs["second_pass"]
            t = a["summary_trace"] + "\n\n--- second pass ---\n\n" + b["summary_trace"]
            comp.append({"id": tid, "prompt": a["prompt"], "donor": donor,
                         "channel": "composite", "fidelity": "mixed_provider_and_generated",
                         "source_logs": [a["source_log"], b["source_log"]],
                         "causal": False, "summary_trace": t, "chars": len(t),
                         "per_turn_chars": None, "reported_reasoning_tokens": None,
                         "quality": a.get("quality") or {}, "cost_usd": 0.0,
                         "final_answer": a.get("final_answer"),
                         "caveat": "Provider summary followed by a separate generation.",
                         "sha256": hashlib.sha256(t.encode()).hexdigest(),
                         "block_stored": False})
    rows.extend(comp)
    # deeper reasoning_text runs supersede shallower ones for the same task
    deep = {(r["donor"], r["id"]) for r in rows if r["channel"] == "reasoning_text"
            and r["chars"] > 25000}
    rows = [r for r in rows if not (r["channel"] == "reasoning_text"
                                    and (r["donor"], r["id"]) in deep
                                    and r["chars"] <= 25000)]
    rows.sort(key=lambda x: (x["donor"], x["id"]))
    return rows, rejected


def main() -> None:
    rows, rejected = assemble_records()
    OUT.mkdir(exist_ok=True)

    jl = OUT / "SUMMARY_CORPUS.jsonl"
    jl.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
    digest = hashlib.sha256(jl.read_bytes()).hexdigest()

    md = ["# Provider reasoning-summary corpus", "",
          f"{len(rows)} traces · {sum(r['chars'] for r in rows):,} chars · "
          f"sha256 `{digest[:16]}`", "",
          "Provider-text records contain sentences kept by the collector across turns. "
          "Second passes contain separately generated text. Composites join a saved "
          "summary and a second pass. Other channels contain generated outputs.", ""]
    for r in rows:
        md += [f"## {r['donor']} / {r['id']} / {r['channel']}", "",
               "Source: " + ", ".join(r.get("source_logs") or [r["source_log"]]), "",
               f"_{r['chars']} chars · {r['quality'].get('first_person_per_kchar')} "
               f"first-person/1k · novel {r['quality'].get('novel_vs_answer')}_", "",
               r["summary_trace"], ""]
    (OUT / "SUMMARY_CORPUS.md").write_text("\n".join(md))

    cards = "\n".join(
        f"<details><summary><b>{html.escape(r['donor'])}</b> · {r['channel']} · "
        f"{html.escape(r['id'])} · {r['chars']} chars</summary>"
        f"<pre>{html.escape(r['summary_trace'])}</pre></details>" for r in rows)
    (OUT / "index.html").write_text(
        "<!doctype html><meta charset=utf-8><title>Summary corpus</title>"
        "<style>body{font:14px/1.5 -apple-system,sans-serif;max-width:900px;"
        "margin:2rem auto;padding:0 1rem}pre{white-space:pre-wrap;"
        "background:#f6f6f6;padding:.8rem;border-radius:6px}"
        "details{margin:.6rem 0}</style>"
        f"<h1>{len(rows)} reasoning traces</h1>{cards}")

    (OUT / "MANIFEST.json").write_text(json.dumps({
        "records": len(rows), "rejected": rejected,
        "chars": sum(r["chars"] for r in rows),
        "donors": sorted({r["donor"] for r in rows}),
        "sha256": digest, "channel": "provider text, second passes, composites and other generated outputs",
        "caveat": "see per-record fidelity tier",
    }, indent=2) + "\n")
    print(f"{len(rows)} records, {sum(r['chars'] for r in rows):,} chars, "
          f"{rejected} rejected -> {jl}")


if __name__ == "__main__":
    main()
