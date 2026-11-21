"""Deterministic structuring of provider text — no model, no drift.

Provider text is already plaintext, so shaping it needs no API. Paragraphs are
stored as segments and a rejoin check proves byte equality against the source.
"""
import json, re
from pathlib import Path

from build_summary_corpus import PROVIDER_CHANNELS

SRC = Path("corpus/SUMMARY_CORPUS.jsonl")
OUT = Path("corpus/PROVIDER_STRUCTURED.jsonl")


def segments(text):
    """Split at sentence ends and newlines; segments rejoin to the source."""
    parts = re.findall(r"[^\n]+(?:\n|$)|\n", text)
    out = []
    for p in parts:
        out.extend(re.findall(r".*?(?:[.!?:;](?=\s)|$)", p, re.S))
    return [x for x in out if x]


rows, bad = [], 0
for line in SRC.read_text().splitlines():
    r = json.loads(line)
    if r["channel"] not in PROVIDER_CHANNELS:
        continue
    segs = segments(r["summary_trace"])
    rejoin = "".join(segs)
    if rejoin != r["summary_trace"]:
        bad += 1
        continue
    rows.append({
        "id": r["id"], "donor": r["donor"], "channel": r["channel"],
        "fidelity": r["fidelity"],
        "source_log": r["source_log"],
        "prompt": r.get("prompt"),
        "segments": segs, "segment_count": len(segs),
        "chars": r["chars"],
        "sha256_source": r["sha256"],
        "rejoin_equals_source": True,
        "caveat": "provider text, deterministically segmented; no model in the path",
    })

OUT.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
print(f"{len(rows)} structured records, {bad} rejoin failures")
