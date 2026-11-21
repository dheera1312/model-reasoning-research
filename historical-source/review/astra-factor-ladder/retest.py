"""Repeat original offline misses in isolation. Each repeat retains its own 30-second budget."""

import json
from pathlib import Path
import os
import subprocess
import time

ROOT = Path(__file__).resolve().parent
def read(p):
    return json.loads(p.read_bytes())


def main():
    cases = ROOT/"cases"
    paths = list(cases.glob("*/public.json"))
    by_number = {read(p)["product"]:p for p in paths}
    for p in sorted(paths):
        first_file, second_file = p.parent/"offline.json", p.parent/"offline-repeat.json"
        if not first_file.exists() or second_file.exists():
            continue
        first=read(first_file)
        if first["status"]!="unresolved":
            continue
        cmd=[os.environ["ASTRA_LADDER_FLINT_PYTHON"],"-B",str(ROOT/"buyer.py"),"--public",str(p)]
        priors=first.get("prior_public_products",[])
        if priors:cmd.extend(["--prior",*[str(by_number[s]) for s in priors]])
        start=time.monotonic()
        output=subprocess.run(cmd,capture_output=True,text=True,check=True,timeout=36)
        data=json.loads(output.stdout)
        data["caller_elapsed_seconds"]=round(time.monotonic()-start,4)
        with second_file.open("x") as f:
            json.dump(data,f,indent=2)
        print(p.parent.name,data["status"],data["elapsed_seconds"])


if __name__=="__main__":
    main()
