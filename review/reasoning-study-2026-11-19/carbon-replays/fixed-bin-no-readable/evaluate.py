"""Offline adaptation of the study's exact-target evaluator for five completed matched pairs.

Public-input fingerprints replace private request bodies. Visible text, assigned seeds,
terminal hashes, per-pair statistics and the independently enumerated reference remain checkable.
"""
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from math import comb
from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parent
PAIRED = ROOT.parent / "fixed-bin-pairs"
sys.path.insert(0, str(PAIRED))
from score import parse_final, route_cost, gold
from request_design import build_pair

def read(path):
    return json.loads(path.read_bytes())

def route_ids(text):
    return [a.upper() + b for a, b in re.findall(r"(?<![a-zA-Z0-9])([SF])\s*[_-]?\s*([1-4])(?!\d)", text, re.I)]

def evaluate():
    parity = read(ROOT / "input-parity.json")
    registered = read(ROOT / "target.json")
    target = registered["exact_route"]
    earlier = (ROOT.parent / "task-15" / "output.txt").read_bytes()
    previous_receipt = read(ROOT.parent / "task-15" / "receipt.json")
    assert sha256(earlier).hexdigest() == registered["source_sha256"] == previous_receipt["output_sha256"]
    assert registered["donor_sha256"] == previous_receipt["source_sha256"]
    statement = next(line for line in earlier.decode().splitlines() if line.startswith(r"$$\pi^* = ("))
    assert route_ids(statement) == target
    public = read(PAIRED / "source-public.json")
    placeholder = {"type": "reasoning.encrypted", "data": "offline-test-placeholder"}
    donor = {"model": public["model"], "provider": public["provider"], "choices": [{"message": {
        "content": public["public_content"], "reasoning_details": [*public["public_reasoning_parts"], placeholder],
    }}]}
    receipt_ids = {read(p)["id"] for p in PAIRED.glob("trial-*/receipt.json")}
    receipts = {}
    rows = []
    ref = read(PAIRED / "reference.json")
    assert route_cost(target, ref["coords_tenths"]) == ref["minimum_tenths"] == round(10 * registered["minimum_m"])
    assert registered["optimal_orders"] == ref["minimizers"]
    prior_seeds = {row[0]["pair"]: row[0]["seed"] for row in read(PAIRED / "assignments.json")}
    readable = public["public_reasoning_parts"]
    assert len(readable) == 1 and len(readable[0]["text"]) == 5913
    for pair in read(ROOT / "assignments.json"):
        i = pair["pair"]
        assert pair["seed"] == prior_seeds[i] and sorted(pair["arms"]) == ["with", "without"]
        row = {"pair": i, "seed_requested": pair["seed"]}
        with_state, plain_control = build_pair(public["original_message"], donor, pair["seed"], include_readable=False)
        assert with_state["messages"][1].pop("reasoning_details") == [placeholder]
        assert with_state == plain_control
        for message in plain_control["messages"]:
            assert set(message) == {"role", "content"} and readable[0]["text"] not in message["content"]
            ids = route_ids(message["content"])
            assert all(ids[j:j+8] != target for j in range(len(ids)))
        canonical = json.dumps(plain_control, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        expected_digest = sha256(canonical).hexdigest()
        for arm in ("with", "without"):
            folder = ROOT / f"pair-{i:02}" / arm
            name = f"pair-{i:02}/{arm}"
            metadata = parity[name]
            assert metadata["seed"] == pair["seed"]
            assert metadata["original_request_parts"] == (["reasoning.encrypted"] if arm == "with" else [])
            assert metadata["public_request_sha256"] == expected_digest
            receipt = read(folder / "receipt.json")
            assert receipt["id"] not in receipt_ids
            receipt_ids.add(receipt["id"])
            receipts[f"{i:02}-{arm}"] = {k:receipt[k] for k in ("id", "cost_usd")}
            content = (folder / "output.txt").read_bytes()
            assert receipt["id"] == metadata["generation_id"]
            assert sha256(content).hexdigest() == receipt["output_sha256"]
            text = content.decode()
            declared = parse_final(text, "Final route")
            ids = route_ids(declared)
            dist = route_cost(ids, ref["coords_tenths"])
            row[arm] = {"route": ids, "final_line": declared, "exact": ids == target,
                        "optimal": dist == ref["minimum_tenths"], "empty_m": None if dist is None else dist/10,
                        "chars":len(text), "finish":receipt["finish"]}
        rows.append(row)
    assert len(receipts) == 10
    counts = {a:{k:sum(r[a][k] for r in rows) for k in ("exact", "optimal")} for a in ("with", "without")}
    categories = Counter((r["with"]["exact"],r["without"]["exact"]) for r in rows)
    pattern = {name:categories[key] for key,name in (((True,False),"with_only"),((False,True),"without_only"),((True,True),"both"),((False,False),"neither"))}
    discord = pattern["with_only"] + pattern["without_only"]
    small = min(pattern["with_only"], pattern["without_only"])
    p = min(1, 2 * sum(comb(discord,n) for n in range(small+1)) / 2**discord) if discord else 1
    complete = [r for r in rows if all(r[a]["empty_m"] is not None for a in ("with", "without"))]
    sensitivity = {"pairs": len(complete), **{a: sum(r[a]["exact"] for r in complete) for a in ("with", "without")}}
    result = {"target": target, "both_returned_route": sensitivity, "counts":counts, "paired_exact":pattern, "paired_two_sided_p":p,
              "total_usd":str(sum(Decimal(r["cost_usd"]) for r in receipts.values())), "pairs":rows}
    return result

if __name__ == "__main__":
    if not (ROOT / "results.json").is_file():
        raise SystemExit("Only the registered design and grading method are included in this snapshot.")
    assert gold() == read(PAIRED / "reference.json")
    assert evaluate() == read(ROOT / "results.json")
    print("Verified ten responses, their exact routes, optimality, paired discordances and two-sided probability.")
