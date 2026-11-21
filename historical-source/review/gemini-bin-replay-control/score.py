"""Verify inputs and count exact normalized word spans against the archived text."""
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1]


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
    row = json.loads((PROJECT / "logs/decode4-gemini-v1.jsonl").read_text().splitlines()[15])
    saved = row["result"]
    design = read(ROOT / "design.json")
    assert sha256(saved["summary_trace"].encode()).hexdigest() == design["trace_sha256"]
    reference = words(saved["summary_trace"])
    task_words = words(row["task"]["prompt"])
    public = spans(task_words, 8) | spans(words(saved["final_answer"]), 8)
    archive = spans(reference, 8) - public
    historical = set()
    entries = {}
    receipts = {}
    pairs = {}
    for path in sorted(ROOT.glob("*/response.json")):
        name = path.parent.name
        req = read(path.parent / "request.json")
        obj = read(path)
        assert req["model"] == obj["model"] == design["reader"]
        assert obj["provider"] == "Google AI Studio"
        assert req["messages"][0] == {"role": "user", "content": row["task"]["prompt"]}
        middle = req["messages"][1]
        assert middle["content"] == "<thought>"
        if name.startswith("solution-with-block"):
            assert middle.pop("reasoning_details") == [saved["source_block"]]
        else:
            assert "reasoning_details" not in middle
        if name.startswith("solution-"):
            i = name[-1]
            assert req["messages"][2]["content"] == design["solution_prompt"]
            pairs.setdefault(i, []).append(req)
        choice = obj["choices"][0]
        content = choice["message"].get("content") or ""
        assert content.encode() == (path.parent / "output.txt").read_bytes()
        tokens = words(content)
        shared = spans(tokens, 8) & archive
        if name.startswith("historical-"):
            historical.update(shared)
        entries[name] = {"length": len(content), "finish_reason": choice["finish_reason"],
                         "shared_nonpublic_eight_word_spans": len(shared),
                         "longest_match": longest_match(reference, tokens)}
        receipts[name] = {"generation_id": obj["id"], "cost_usd": str(obj["usage"]["cost"])}
    assert len(receipts) == len({v["generation_id"] for v in receipts.values()}) == 9
    assert all(len(v) == 2 and v[0] == v[1] for v in pairs.values()) and len(pairs) == 3
    result = {"normalized_words_in_archive": len(reference), "eligible_unique_8word_spans": len(archive),
              "unique_spans_in_any_historical_no_block": len(historical), "trials": entries,
              "receipts": receipts, "total_usd": str(sum(Decimal(v["cost_usd"]) for v in receipts.values()))}
    (ROOT / "scores.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "receipts"}, indent=2))


if __name__ == "__main__":
    main()
