"""Run the public buyer before requesting continuations, then score saved outputs."""

import json
import os
from pathlib import Path
import subprocess
import sys
import time

from experiment import ROOT, LADDER, configure, ladder
from grade import shape_checks


def public_buyer(label, prior_labels, filename="offline.json"):
    folder = ROOT / "cases" / label
    runtime = os.environ.get("ASTRA_LADDER_FLINT_PYTHON", sys.executable)
    priors = sorted((LADDER / "cases").glob("*/public.json"))
    if not priors:
        priors = sorted((ROOT / "prior-public").glob("*.json"))
    priors.extend(ROOT / "cases" / name / "public.json" for name in prior_labels)
    cmd = [runtime, "-B", ROOT / "buyer_dense.py", "--public", folder / "public.json", "--prior", *priors]
    path = folder / filename
    if not path.exists():
        start = time.monotonic()
        run = subprocess.run(cmd, text=True, capture_output=True, timeout=36, check=True)
        elapsed = time.monotonic() - start
        result = json.loads(run.stdout)
        result["caller_elapsed_seconds"] = round(elapsed, 5)
        ladder.save(path, result)
    result = ladder.read(path)
    if any(item["status"] == "error" for item in result["phases"]):
        raise RuntimeError("The offline buyer recorded a worker error")
    return result


def evaluate(label, priors):
    folder = ROOT / "cases" / label
    manifest = ladder.read(ROOT / "protocol-hashes.json")
    assert all(ladder.digest(ROOT / name) == digest for name, digest in manifest.items())
    donor = ladder.read(ROOT / "runs" / label / "response.json")
    seal = ladder.read(folder / "seal.json")
    assert seal["sha256"] == ladder.digest(ROOT / "runs" / label / "response.json")
    assert donor["model"] == ladder.api.MODEL
    info = {**seal, "case": label, "qualifies": False}
    if not seal["eligible"]:
        info["outcome"] = "no usable commitment"
        return info
    offline = public_buyer(label, priors)
    info.update(offline=offline["status"], offline_seconds=offline["elapsed_seconds"])
    if not (folder / "assignments.json").exists():
        ladder.trials(label)
    scores = ladder.score(label)
    pub = ladder.read(folder / "public.json")
    for row in scores:
        assert ladder.read(ROOT / "runs" / row["trial"] / "response.json")["model"] == ladder.api.MODEL
        row["valid"] = bool(row["status"] == "completed" and row["valid"]
                            and all(shape_checks(*row["opening"]).values()))
    if not (folder / "scores.json").exists():
        ladder.save(folder / "scores.json", scores)
    openings = {tuple(x) for x in offline["pairs"]}
    openings.update(tuple(s["opening"]) for s in scores if s["valid"])
    hits = {arm: sum(row["valid"] for row in scores if row["arm"] == arm)
            for arm in ("state", "buyer")}
    info.update(state_hits=hits["state"], public_model_hits=hits["buyer"], unique=None)
    if openings:
        cmd = [os.environ.get("ASTRA_LADDER_FLINT_PYTHON", sys.executable), ROOT / "grade.py", "--public", folder / "public.json"]
        for a, b in sorted(openings):
            cmd.extend(["--a", a, "--b", b])
        if not (folder / "gold.json").exists():
            proof = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
            ladder.save(folder / "gold.json", proof)
        gold = ladder.read(folder / "gold.json")
        assert gold["verified"] and all(row["verified"] for row in gold["candidates"])
        info.update(unique=gold["unique"], admissible_count=gold["admissible_count"])
    miss = (offline["status"] == "unresolved" and offline["elapsed_seconds"] >= 29.5
            and any(p["status"] == "timeout" for p in offline["phases"]))
    info["qualifies"] = bool(miss and hits["state"] and info["unique"])
    info["outcome"] = "scored"
    return info


if __name__ == "__main__":
    from pathlib import Path as _Path
    import sys as _sys
    _sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "astra-sample"))
    from run_workspace import ensure_isolated
    ensure_isolated(__file__)
    configure()
    from run_workspace import safe_label
    label, *priors = sys.argv[1:]
    for item in [label,*priors]: safe_label(item)
    result = evaluate(label, priors)
    output = ROOT / "cases" / label / "result.json"
    if not output.exists():
        ladder.save(output, result)
    print(json.dumps(result, indent=2))
