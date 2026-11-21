"""Score saved visible candidates against the archived Astra bin summary.

The default candidates are two separately logged Astra bin replies. The historical
heuristic targets four characters per reported reasoning token, selects the nearest
candidate, then checks sentence overlap with the public provider summary.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from cot_harvest.copyaudit import copy_rate


ROOT = Path(__file__).resolve().parent


def one(task, texts, summary_parts, target):
    parts = []
    for i in summary_parts:
        for c in (i.get('summary') or []) if isinstance(i, dict) else []:
            parts.append(c.get('text', '') if isinstance(c, dict) else str(c))
    summ = " ".join(parts)
    if not texts: return None
    best = min(texts, key=lambda t: abs(len(t) - max(1, target)))
    return {"task": task, "trace": best, "summary": summ,
            "copy": copy_rate(best, summ)["rate"], "len": len(best)}


def saved_candidates(record):
    texts = []
    for name in ("decode-astra-v1", "decode2-astra-v1"):
        path = ROOT / "logs" / (name + ".jsonl")
        with path.open(encoding="utf-8") as stream:
            rows = (json.loads(line) for line in stream if line.strip())
            entry, = (r for r in rows if r["task"]["id"] == record["task_id"])
        if entry["task"]["prompt"] != record["task_prompt"]:
            raise ValueError(f"Task differs from reference in {name}")
        texts.append(entry["result"]["summary_trace"])
    return texts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidates", nargs="*", type=Path, help="Optional visible-text candidates for the same bin task")
    parser.add_argument("--target-chars", type=int, help="Override the archived token-count length heuristic")
    args = parser.parse_args()
    records = json.loads((ROOT / "review/astra-sample/sample-records.json").read_bytes())["records"]
    record, = (r for r in records if r["key"] == "bins-api")
    stream = ROOT / "review/gemini38-astra-bin-audit/astra"
    verified = json.loads((stream / "verification.json").read_bytes())
    visible = json.loads((stream / "visible-deltas.json").read_bytes())
    summary = [{"text": "".join(f["deltas"])} for f in visible["fields"] if f["type"] == "summary_text"]
    joined = " ".join(s["text"] for s in summary)
    if sha256(joined.encode()).hexdigest() != record["provenance"]["provider_summary_sha256"]:
        raise ValueError("Saved public summary does not match its receipt")
    texts = [p.read_text(encoding="utf-8") for p in args.candidates] if args.candidates else saved_candidates(record)
    target = args.target_chars if args.target_chars is not None else 4 * verified["reasoning_tokens"]
    if target < 1:
        parser.error("target length must be positive")
    result = one(record["task_prompt"], texts, [{"summary": summary}], target)
    print(json.dumps({"target_chars": target, "candidate_lengths": [len(t) for t in texts],
                      "selected": result}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
