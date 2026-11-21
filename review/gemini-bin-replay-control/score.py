"""Recompute original normalized overlap metrics from the public archive.

Matched-request digests were computed at export from saved request bodies. Frequency
hit labels are historical manual assessments; their cited passages and totals are checked.
"""
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent

def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())

def spans(tokens, n):
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}

def longest_match(a, b):
    lo, hi = 0, min(len(a), len(b))
    while lo < hi:
        n = (lo + hi + 1) // 2
        if spans(a, n) & spans(b, n):
            lo = n
        else:
            hi = n - 1
    if not lo:
        return {"words": 0, "example": ""}
    common = spans(a, lo) & spans(b, lo)
    return {"words": lo, "example": " ".join(min(common))}

def read(path):
    return json.loads(path.read_bytes(), parse_float=Decimal)
def main():
    public = read(ROOT / "reference-public.json")
    design = read(ROOT / "design.json")
    saved = ROOT.parent / "reasoning-study-2026-11-19" / "gemini-3.8-bin-replay-output.txt"
    raw = saved.read_bytes()
    assert sha256(raw).hexdigest() == design["trace_sha256"] == public["archived_trace_sha256"]
    reference = words(raw.decode())
    archive = spans(reference, 8) - spans(words(public["task"]), 8) - spans(words(public["final_answer"]), 8)
    export = read(ROOT / "visible-receipts.json")
    old = read(ROOT / "scores.json")
    assert old["normalized_words_in_archive"] == len(reference)
    assert old["eligible_unique_8word_spans"] == len(archive)
    historical = set()
    assert len(export) == len({v["generation_id"] for v in export.values()}) == 14
    for name, meta in export.items():
        text = (ROOT / name / "output.txt").read_bytes()
        assert sha256(text).hexdigest() == meta["output_sha256"]
        assert meta["model"] == design["reader"] and meta["provider"] == "Google AI Studio"
        if name not in old["trials"]:
            continue
        tokens = words(text.decode())
        shared = spans(tokens, 8) & archive
        if name.startswith("historical-"):
            historical.update(shared)
        expected = {"length": len(text.decode()), "finish_reason": meta["finish_reason"],
                    "shared_nonpublic_eight_word_spans": len(shared), "longest_match": longest_match(reference, tokens)}
        assert old["trials"][name] == expected
        assert old["receipts"][name]["generation_id"] == meta["generation_id"]
        assert Decimal(old["receipts"][name]["cost_usd"]) == Decimal(meta["cost_usd"])
    assert len(old["trials"]) == 9
    assert len(historical) == old["unique_spans_in_any_historical_no_block"]
    assert Decimal(old["total_usd"]) == sum(Decimal(export[n]["cost_usd"]) for n in old["trials"])
    for i in range(1,4):
        a=export[f"solution-with-block-{i}"]; b=export[f"solution-no-block-{i}"]
        assert a["included_opaque_item"] and not b["included_opaque_item"]
        assert a["normalized_public_request_sha256"] == b["normalized_public_request_sha256"]
    freq=read(ROOT/"frequency"/"results.json")
    for entry in freq["trials"]:
        n=entry["trial"]
        name=f"historical-no-block-{n}" if n<=3 else f"frequency/no-block-{n}"
        meta=export[name]
        assert meta["output_sha256"] == entry["output_sha256"] and meta["generation_id"] == entry["receipt_id"]
        assert meta["normalized_public_request_sha256"] == export["historical-no-block-1"]["normalized_public_request_sha256"]
        assert not meta["included_opaque_item"]
        if entry["example"]:
            assert entry["example"] in (ROOT/name/"output.txt").read_text()
    assert len(freq["trials"]) == freq["pooled_no_block_trials"] == 8
    assert sum(t["hit"] for t in freq["trials"]) == freq["pooled_no_block_hits"] == 3
    print("Verified 14 Gemini reader outputs, nine historical overlap scores and eight reviewed controls.")


if __name__ == "__main__":
    main()
