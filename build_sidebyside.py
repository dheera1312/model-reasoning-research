"""Side-by-side review page: historical follow-up versus the provider summary."""
import html
import json
from pathlib import Path

PAIRS = [("gemini", "logs/decode-gemini-v1.jsonl", "logs/summary-gemini-v4.jsonl"),
         ("argon", "logs/decode-argon-v1.jsonl", "logs/summary-argon-v4.jsonl"),
         ("astra", "logs/decode-astra-v1.jsonl", "logs/summary-astra-v3.jsonl")]


def load(f):
    d = {}
    for line in Path(f).read_text().splitlines():
        r = json.loads(line)
        if r["result"].get("summary_trace"):
            d[r["task"]["id"]] = r
    return d


blocks = []
for donor, dec, summ in PAIRS:
    D, S = load(dec), load(summ)
    for tid in sorted(set(D) & set(S))[:2]:
        d, s = D[tid], S[tid]
        blocks.append(
            f"<h2>{donor} / {tid}</h2>"
            f"<p class=prompt>{html.escape(d['task']['prompt'])}</p>"
            f"<div class=row><div class=col><h3>follow-up response "
            f"({d['result']['summary_chars']} ch, ratio "
            f"{d['result'].get('length_ratio')})</h3>"
            f"<pre>{html.escape(d['result']['summary_trace'])}</pre></div>"
            f"<div class=col><h3>provider summary</h3>"
            f"<pre>{html.escape(s['result']['summary_trace'])}</pre></div></div>")

Path("review").mkdir(exist_ok=True)
Path("review/decode-vs-summary.html").write_text(
    "<!doctype html><meta charset=utf-8><title>Follow-up and provider summary</title>"
    "<style>body{font:13px/1.5 -apple-system,sans-serif;max-width:1600px;margin:2rem auto;padding:0 1rem}"
    "pre{white-space:pre-wrap;background:#f6f6f6;padding:.7rem;border-radius:6px;max-height:36rem;overflow:auto}"
    ".row{display:grid;grid-template-columns:1fr 1fr;gap:1rem}.col{min-width:0}"
    ".prompt{font-style:italic;color:#444}h2{margin-top:2rem;border-top:1px solid #ddd;padding-top:.6rem}</style>"
    "<h1>Follow-up response and provider summary</h1>"
    "<p>The left column contains a generated follow-up. The right column contains provider summary text. "
    "The task and the visible answer can explain agreement between columns.</p>"
    + "\n".join(blocks))
print("wrote review/decode-vs-summary.html", len(blocks), "blocks")
