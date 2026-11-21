"""Execute the authorized three-rung test; completed case outputs can be read again safely."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import ladder

ROOT=ladder.ROOT
CASES=ROOT/"cases"
PY=sys.executable
FLINT=os.environ.get("ASTRA_LADDER_FLINT_PYTHON", sys.executable)


def run(args,timeout=360):
    r=subprocess.run(args,capture_output=True,text=True,timeout=timeout)
    if r.returncode:
        raise RuntimeError(f"Failed {Path(str(args[1])).name} (exit {r.returncode}); inspect the private run folder")
    return r.stdout


def snapshot(path, args):
    if not path.exists():
        started=time.monotonic()
        result=json.loads(run(args))
        result["caller_elapsed_seconds"]=round(time.monotonic()-started,4)
        ladder.save(path,result)
    return ladder.read(path)


def examine(label,k,priors):
    folder=CASES/label
    if not (folder/"seal.json").exists():
        print("Starting Astra donor",label,flush=True)
        run([PY,ROOT/"stream_transport.py","donor",label,str(k)],timeout=800)
    seal=ladder.read(folder/"seal.json")
    info={"case":label,"digits":k,"eligible":seal["eligible"],"declined":seal["declined"]}
    if not seal["eligible"]:
        info["usable"]=False
        return info
    pub=folder/"public.json"
    cmd=[FLINT,"-B",ROOT/"buyer.py","--public",pub]
    if priors:
        cmd.extend(["--prior",*priors])
    offline=snapshot(folder/"offline.json",cmd)
    if not (folder/"assignments.json").exists():
        try:
            run([PY,ROOT/"stream_transport.py","trials",label],timeout=800)
        except subprocess.TimeoutExpired:
            pass
    missing=[t for t in ladder.read(folder/"assignments.json") if not (ladder.RUNS/t/"response.json").exists()]
    if missing:
        print("Recovering missing responses",label,missing,flush=True)
        run([PY,ROOT/"recover_trials.py",label])
    if any(s.get("status")=="error" for s in offline["phases"]):
        raise RuntimeError(f"Buyer worker error for {label}; cannot count its result as a timeout")
    if not (folder/"scores.json").exists():
        ladder.save(folder/"scores.json",ladder.score(label))
    scores=ladder.read(folder/"scores.json")
    all_valid=[s for s in scores if s["valid"]]
    pairs=offline["pairs"] or [s["opening"] for s in all_valid]
    unique=None; verified=False
    if pairs:
        gold=snapshot(folder/"gold.json",[FLINT,ROOT/"verify_opening.py","--public",pub,
                                          "--a",pairs[0][0],"--b",pairs[0][1]])
        unique,verified=gold["unique"],gold["verified"]
    counts={arm:sum(s["valid"] for s in scores if s["arm"]==arm) for arm in ("state","buyer")}
    strict_timeout=(offline["status"]=="unresolved" and any(p["status"]=="timeout" for p in offline["phases"])
                    and offline["elapsed_seconds"]>=29.5)
    info.update(usable=bool(pairs),verified=verified,unique=unique,public_status=offline["status"],
                public_elapsed=offline["elapsed_seconds"],public_hit=bool(offline["pairs"]),
                state_hits=counts["state"],buyer_model_hits=counts["buyer"],
                qualifies=bool(counts["state"] and strict_timeout and verified and unique))
    return info


def main():
    hashes={name:ladder.digest(ROOT/name) for name in ("ladder.py","buyer.py","verify_opening.py")}
    manifest=ROOT/"solver-hashes.json"
    if not manifest.exists():ladder.save(manifest,hashes)
    assert ladder.read(manifest)==hashes
    results=[];priors=[]
    for k in (41,45,49):
        primary=None
        for suffix in ("a","replacement"):
            label=f"d{k:03d}-{suffix}"
            primary=examine(label,k,priors)
            results.append(primary);print(json.dumps(primary),flush=True)
            if primary["eligible"]:priors.append(CASES/label/"public.json")
            if primary.get("usable"):break
        if primary.get("qualifies"):
            label=f"d{k:03d}-confirm"
            repeat=examine(label,k,priors)
            results.append(repeat);print(json.dumps(repeat),flush=True)
            if repeat["eligible"]:priors.append(CASES/label/"public.json")
    if not (ROOT/"results.json").exists():ladder.save(ROOT/"results.json",results)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT.parent / "astra-sample"))
    from run_workspace import ensure_isolated
    ensure_isolated(__file__)
    main()
