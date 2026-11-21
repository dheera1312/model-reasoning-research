from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from random import SystemRandom
import json
import re
import sys

ROOT = Path(__file__).resolve().parent
PAIRED = ROOT.parent / "fixed-bin-pairs"
sys.path.insert(0, str(PAIRED))
# This script and the older harness are both named run.py; import the file by path.
import importlib.util
spec = importlib.util.spec_from_file_location("fixed_layout", PAIRED / "run.py")
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)
from score import parse_final, route_cost

read = previous.collect.read
freeze = previous.freeze
TARGET = ["S3", "S4", "F4", "F1", "S1", "F3", "S2", "F2"]
ID = re.compile(r"(?<![a-zA-Z0-9])([SF])\s*[_-]?\s*([1-4])(?!\d)", re.I)


def route_ids(text):
    return [a.upper() + b for a, b in ID.findall(text)]


def source():
    study = previous.collect.STUDY
    row = next(r for r in map(json.loads, (study / "gemini-4-carbon-four-scratchpads.jsonl").read_text().splitlines()) if r["task_id"] == "task-15")
    earlier, receipt = previous.collect.verify(row, previous.PREVIOUS)
    assert receipt == read(previous.PREVIOUS / "receipt.json")
    assert len(earlier) == 16059
    declared = next(l for l in earlier.splitlines() if l.startswith(r"$$\pi^* = ("))
    assert route_ids(declared) == TARGET
    donor = read(previous.PREVIOUS / "request.json")
    history = donor["messages"][1]
    public = json.loads(history["content"])
    assert public == {"scratchpad": row["scratchpad"], "answer": row["same_call_answer"]}
    readable, opaque = history["reasoning_details"]
    assert readable["type"] == "reasoning.text" and len(readable["text"]) == 5913
    assert opaque["type"] == "reasoning.encrypted" and opaque["data"]
    plain = deepcopy(donor)
    plain["messages"][1] = {"role": "assistant", "content": history["content"]}
    plain["messages"][-1] = {"role": "user", "content": previous.PROMPT}
    for message in plain["messages"]:
        assert set(message) == {"role", "content"}
        assert readable["text"] not in message["content"]
        tokens = route_ids(message["content"])
        assert all(tokens[i:i+8] != TARGET for i in range(len(tokens)))
    ref = read(PAIRED / "reference.json")
    assert route_cost(TARGET, ref["coords_tenths"]) == ref["minimum_tenths"] == 310
    freeze(ROOT / "target.json", {"exact_route": TARGET, "source_sha256": receipt["output_sha256"], "donor_sha256": receipt["source_sha256"], "minimum_m": 31.0, "optimal_orders": ref["minimizers"]})
    return plain, opaque


def schedule():
    path = ROOT / "assignments.json"
    if path.exists():
        return read(path)
    rng = SystemRandom()
    pairs = []
    for i, seed in enumerate(previous.SEEDS, 1):
        arms = ["with", "without"]
        rng.shuffle(arms)
        pairs.append({"pair": i, "seed": seed, "arms": arms})
    freeze(path, pairs)
    return pairs


def collect_reply(folder, body):
    folder.mkdir(exist_ok=True)
    freeze(folder / "request.json", body)
    raw = previous.fetch(folder, body)
    packets = [line[5:].strip() for line in raw.splitlines() if line.startswith(b"data:")]
    assert packets and packets.pop() == b"[DONE]"
    events = [json.loads(p) for p in packets]
    if any(e.get("error") for e in events):
        raise RuntimeError(f"Provider error in {folder.name}. Refer to the saved response stream.")
    assert {e["provider"] for e in events if e.get("provider")} == {"Google"}
    assert {e["model"] for e in events if e.get("model")} == {body["model"]}
    ids = {e["id"] for e in events if e.get("id")}
    choices = [c for e in events for c in e.get("choices", [])]
    finishes = {c["finish_reason"] for c in choices if c.get("finish_reason")}
    assert len(ids) == len(finishes) == 1
    text = "".join(c.get("delta", {}).get("content") or "" for c in choices)
    usage = next(e["usage"] for e in reversed(events) if e.get("usage") and "cost" in e["usage"])
    (folder / "output.txt").write_bytes(text.encode())
    receipt = {"id": ids.pop(), "finish": finishes.pop(), "cost_usd": str(usage["cost"]), "chars": len(text),
               "output_sha256": previous.digest(text.encode()), "stream_sha256": previous.digest(raw)}
    freeze(folder / "receipt.json", receipt)
    print(folder.parent.name, folder.name, receipt["finish"], flush=True)


def run_pair(pair, base, opaque):
    requests = {arm: deepcopy(base) for arm in pair["arms"]}
    for body in requests.values():
        body["seed"] = pair["seed"]
    requests["with"]["messages"][1]["reasoning_details"] = [opaque]
    normalized = deepcopy(requests["with"])
    assert normalized["messages"][1].pop("reasoning_details") == [opaque]
    assert normalized == requests["without"]
    folder = ROOT / f"pair-{pair['pair']:02}"
    folder.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=2) as workers:
        list(workers.map(lambda arm: collect_reply(folder / arm, requests[arm]), pair["arms"]))


if __name__ == "__main__":
    base, opaque = source()
    for name in (".env", "key.env"):
        previous.collect.load_dotenv(previous.collect.PROJECT / name)
    with ThreadPoolExecutor(max_workers=3) as workers:
        list(workers.map(lambda pair: run_pair(pair, base, opaque), schedule()))
