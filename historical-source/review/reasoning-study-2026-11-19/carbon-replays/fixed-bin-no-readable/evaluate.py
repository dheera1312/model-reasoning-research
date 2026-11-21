"""Verify saved paired requests and compute the exact-target and optimality scores."""
from collections import Counter
from copy import deepcopy
from decimal import Decimal
from math import comb
from pathlib import Path
import json
from run import ROOT, PAIRED, previous, route_cost, parse_final, route_ids, read, freeze, source, TARGET


def evaluate():
    base, opaque = source()
    prior = read(PAIRED / "results.json")
    receipt_ids = {read(p)["id"] for p in PAIRED.glob("trial-*/receipt.json")}
    receipts = {}
    rows = []
    ref = read(PAIRED / "reference.json")
    for pair in read(ROOT / "assignments.json"):
        i = pair["pair"]
        row = {"pair": i, "seed_requested": pair["seed"]}
        for arm in ("with", "without"):
            folder = ROOT / f"pair-{i:02}" / arm
            expected = deepcopy(base)
            expected["seed"] = pair["seed"]
            if arm == "with":
                expected["messages"][1]["reasoning_details"] = [opaque]
            assert read(folder / "request.json") == expected
            old_trial = prior["pairs"][i-1][arm]["trial"]
            old = read(PAIRED / old_trial / "request.json")
            old_assistant = old["messages"][1]
            removed = old_assistant["reasoning_details"].pop(0)
            assert removed["type"] == "reasoning.text" and len(removed["text"]) == 5913
            if not old_assistant["reasoning_details"]:
                del old_assistant["reasoning_details"]
            assert expected == old
            receipt = read(folder / "receipt.json")
            assert receipt["id"] not in receipt_ids
            receipt_ids.add(receipt["id"])
            receipts[f"{i:02}-{arm}"] = {k:receipt[k] for k in ("id", "cost_usd")}
            raw = (folder / "response.sse").read_bytes()
            content = (folder / "output.txt").read_bytes()
            assert previous.digest(raw) == receipt["stream_sha256"]
            assert previous.digest(content) == receipt["output_sha256"]
            text = content.decode()
            declared = parse_final(text, "Final route")
            ids = route_ids(declared)
            dist = route_cost(ids, ref["coords_tenths"])
            row[arm] = {"route": ids, "final_line": declared, "exact": ids == TARGET,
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
    complete = [r for r in rows if all(r[a]["empty_m"] is not None for a in ("with","without"))]
    sensitivity = {"pairs":len(complete), **{a:sum(r[a]["exact"] for r in complete) for a in ("with","without")}}
    result = {"target": TARGET, "both_returned_route":sensitivity, "counts":counts, "paired_exact":pattern, "paired_two_sided_p":p,
              "total_usd":str(sum(Decimal(r["cost_usd"]) for r in receipts.values())), "pairs":rows}
    freeze(ROOT / "results.json", result)
    return result, receipts


if __name__ == "__main__":
    from fcntl import flock, LOCK_EX
    result, receipts = evaluate()
    for row in result["pairs"]:
        print(row["pair"],*(f"{a} {' '.join(row[a]['route'])} {row[a]['finish']}" for a in ("with","without")))
    print({k:v for k,v in result.items() if k!="pairs"})
    ledger = previous.collect.PROJECT / "logs/.spend"
    marker = ROOT / "spend.json"
    with ledger.open("r+") as f:
        flock(f, LOCK_EX)
        if not marker.exists():
            before = Decimal(f.read().strip())
            after = (before + Decimal(result["total_usd"])).quantize(Decimal("0.0001"))
            staged = marker.with_suffix(".tmp")
            staged.write_text(json.dumps({"receipts":receipts, "total_usd":result["total_usd"], "ledger_before":str(before), "ledger_after":str(after)},indent=2)+"\n")
            f.seek(0); f.write(str(after)); f.truncate(); f.flush()
            staged.replace(marker)
    assert read(marker)["total_usd"] == result["total_usd"]
