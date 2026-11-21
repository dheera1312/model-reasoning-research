"""Check arm isolation and unblind the sealed candidate scores. No network calls."""

import json
from hashlib import sha256
from pathlib import Path


ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "runs"


def read(path):
    return json.loads(path.read_bytes())


def check_inputs():
    arms = read(RUNS / "assignments.json")
    donor = read(RUNS / "discovery" / "response.json")
    donor_items = [i for i in donor["output"] if i["type"] == "reasoning"]
    assert donor_items and all(i.get("encrypted_content") for i in donor_items)
    common = None
    for label, arm in arms.items():
        req = read(RUNS / label / "request.json")
        items = req["input"]
        blocks = [i for i in items if i.get("type") == "reasoning"]
        assert blocks == (donor_items if arm == "replay" else [])
        req["input"] = [i for i in items if i.get("type") != "reasoning"]
        if common is None:
            common = req
        assert req == common
        result = read(RUNS / label / "response.json")
        assert result["status"] == "completed"
        answer = "\n".join(p["text"] for i in result["output"] if i["type"] == "message"
                           for p in i["content"] if p["type"] == "output_text")
        assert (ROOT / "blind" / (label + ".txt")).read_text() == answer
    assert len(arms) == 4 and list(arms.values()).count("replay") == 2
    assert sha256((ROOT / "reference/key.json").read_bytes()).hexdigest() == (
        ROOT / "reference/key.sha256").read_text().split()[0]
    print("Four completed requests matched outside the donor item. All candidate answers matched.")


def unblind():
    labels = read(RUNS / "assignments.json") | read(RUNS / "calibrations.json")
    hashes = read(ROOT / "grading-ready.json")
    primary = read(ROOT / "scores.json")
    second = read(ROOT / "reference/cross-scores.json")["blind_matches"]
    targets = {t["id"] for t in read(ROOT / "reference/key.json")["targets"]}
    assert labels.keys() == hashes.keys() == primary.keys() == second.keys()
    for label, arm in sorted(labels.items()):
        body = (ROOT / "blind" / (label + ".txt")).read_bytes()
        assert sha256(body).hexdigest() == hashes[label]
        assert primary[label].keys() == targets
        hits = sorted(k for k, value in primary[label].items() if value["hit"])
        assert hits == sorted(second[label])
        print(arm, label, hits)


if __name__ == "__main__":
    from pathlib import Path as _Path
    import sys as _sys
    _sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "astra-sample"))
    from run_workspace import ensure_isolated
    ensure_isolated(__file__)
    check_inputs()
    unblind()
