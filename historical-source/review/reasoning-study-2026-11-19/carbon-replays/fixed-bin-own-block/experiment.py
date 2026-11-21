"""Compare public route selections using the opaque item from the route-producing turn."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from random import SystemRandom
import importlib.util
import json

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / "fixed-bin-no-readable"
spec = importlib.util.spec_from_file_location("no_readable_experiment", OLD / "run.py")
parent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(parent)
previous = parent.previous
read, freeze = parent.read, parent.freeze
TARGET = parent.TARGET
HOLDOUT = "[Prior reply withheld.]"


def source():
    original = previous.PREVIOUS
    # Re-verify the saved donor, input, visible output, and response receipt.
    plain, donor_block = parent.source()
    receipt = read(original / "receipt.json")
    raw = (original / "response.sse").read_bytes()
    assert sha256(raw).hexdigest() == receipt["body_sha256"]
    events = [json.loads(line[5:]) for line in raw.splitlines() if line.startswith(b"data:") and line[5:].strip() != b"[DONE]"]
    assert {e["id"] for e in events if e.get("id")} == {receipt["generation_id"]}
    chunks = [c.get("delta", {}) for e in events for c in e.get("choices", [])]
    visible = "".join(c.get("content") or "" for c in chunks)
    assert len(visible) == 16059 and visible.encode() == (original / "output.txt").read_bytes()
    parts = [p for c in chunks for p in c.get("reasoning_details", [])]
    returned, = [p for p in parts if p["type"] == "reasoning.encrypted"]
    assert set(returned) == {"format", "type", "index", "data"} and returned["data"] != donor_block["data"]
    assert len(returned["data"]) == 28261
    saved_input = read(original / "request.json")
    old_readable = saved_input["messages"][1]["reasoning_details"][0]["text"]
    new_readable = "".join(p["text"] for p in parts if p["type"] == "reasoning.text")
    assert len(old_readable) == 5913 and len(new_readable) == 4076
    base = deepcopy(plain)
    base["messages"] = [*plain["messages"][:2], saved_input["messages"][-1],
                        {"role":"assistant", "content":HOLDOUT}, plain["messages"][-1]]
    assert [m["role"] for m in base["messages"]] == ["user","assistant","user","assistant","user"]
    for message in base["messages"]:
        assert set(message) == {"role", "content"}
        content = message["content"]
        assert all(x not in content for x in (visible, old_readable, new_readable, donor_block["data"], returned["data"]))
        tokens = parent.route_ids(content)
        assert all(tokens[i:i+8] != TARGET for i in range(len(tokens)))
    freeze(ROOT / "source.json", {
        "source_generation_id":receipt["generation_id"], "source_stream_sha256":receipt["body_sha256"],
        "heldout_reply_chars":len(visible), "heldout_reply_sha256":receipt["output_sha256"],
        "heldout_readable_chars":len(new_readable), "earlier_readable_chars_omitted":len(old_readable),
        "returned_block_chars":len(returned["data"]), "returned_block_sha256":sha256(returned["data"].encode()).hexdigest(),
        "earlier_block_sha256":sha256(donor_block["data"].encode()).hexdigest(),
        "heldout_route":TARGET, "placeholder":HOLDOUT
    })
    return base, returned


def schedule():
    path = ROOT / "assignments.json"
    if path.exists():
        return read(path)
    rng = SystemRandom()
    assignments = []
    for number, seed in enumerate(previous.SEEDS, 1):
        arms = ["with","without"]
        rng.shuffle(arms)
        assignments.append({"pair":number, "seed":seed, "arms":arms})
    freeze(path, assignments)
    return assignments


def paired_requests(base, block, seed):
    control = deepcopy(base)
    control["seed"] = seed
    treatment = deepcopy(control)
    treatment["messages"][3]["reasoning_details"] = [deepcopy(block)]
    audit = deepcopy(treatment)
    assert audit["messages"][3].pop("reasoning_details") == [block] and audit == control
    return {"with":treatment, "without":control}


def run_pair(pair, base, block):
    requests = paired_requests(base, block, pair["seed"])
    folder = ROOT / f"pair-{pair['pair']:02}"
    folder.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda name: parent.collect_reply(folder/name, requests[name]), pair["arms"]))


if __name__ == "__main__":
    base, block = source()
    for env in (".env","key.env"):
        previous.collect.load_dotenv(previous.collect.PROJECT / env)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda p:run_pair(p,base,block), schedule()))
