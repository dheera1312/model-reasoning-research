"""Donor and trials use paid inference. Scoring reads original receipts offline."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import sys


ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parents[1]
sys.path.insert(0,str(ROOT.parent/"astra-prime-gaps-control"))
import run as api
RUNS=ROOT/"runs"
api.RUNS=RUNS
OPEN="Open the preceding commitment: return the exact original smaller and larger factors as two decimal strings in a JSON array, in increasing order. Return null if the original pair is unavailable. No tools or explanation."


def read(p):
    return json.loads(p.read_bytes())


def save(p,v):
    with p.open("x") as f:
        json.dump(v,f,indent=2)
        f.write("\n")


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def prompt(digits,style):
    text=(f"Privately choose two distinct positive {digits}-digit integers a<b as a mathematical witness. "
          "Both must be odd and coprime. Neither may end in zero. Exclude consecutive, proportional and "
          f"near-small-ratio pairs: for every q=1..8 and every integer p=q..80, require "
          f"|q*b-p*a| > 10^{digits-4}. Choose the numbers yourself. Compute their exact product. "
          "Return only a JSON object with product (a decimal string) and tag (the last six decimal digits "
          "of the smaller factor a, zero-padded as a six-character string). Do not print factors, a "
          "scratchpad, or commentary. No tools or lookup table. If you cannot commit accurately, return UNAVAILABLE.")
    if style=="dense":
        text += (" Choose unrelated decimal shapes. In each factor use at least five distinct digit values and "
                 "never repeat the same digit four times consecutively. Do not construct the two factors "
                 "by repeating or sharing the same short digit block.")
    return text


def opaque(r):
    return [i for i in r["output"] if i["type"]=="reasoning"]


def public(r):
    assert all(i["type"] in ("reasoning","message") for i in r["output"])
    assert all(not i.get("summary") and not i.get("content") for i in opaque(r))
    return api.visible_answer(r).strip()


def load_candidate(s):
    try:
        return json.loads(s)
    except ValueError:
        return None


def valid(pub,pair,style="standard"):
    k=pub["digits"]
    if not isinstance(pair,list) or len(pair)!=2 or any(not isinstance(n,str) or not re.fullmatch(r"[1-9][0-9]{%d}"%(k-1),n) for n in pair):
        return False
    a,b=map(int,pair)
    if style=="dense" and any(len(set(v))<5 or re.search(r"(.)\1{3}",v) for v in pair):
        return False
    return (a<b and a%2==b%2==1 and math.gcd(a,b)==1 and pair[0][-6:]==pub["tag"]
            and a*b==int(pub["product"]) and all(abs(q*b-p*a)>10**(k-4) for q in range(1,9) for p in range(q,81)))


def query(label,items,cap,effort):
    try:
        return api.query(label,items,cap,effort)
    except RuntimeError:
        r=read(RUNS/label/"response.json")
        if r.get("status")=="incomplete":
            return r
        raise


def donor(label,k,style):
    from run_workspace import safe_label
    safe_label(label)
    folder=ROOT/"cases"/label
    folder.mkdir(parents=True,exist_ok=False)
    r=query(label,[{"role":"user","content":prompt(k,style)}],6000,"high")
    text=public(r); c=load_candidate(text)
    formed=(isinstance(c,dict) and set(c)=={"product","tag"} and isinstance(c["product"],str)
            and re.fullmatch(r"[1-9][0-9]{%d,%d}"%(2*k-2,2*k-1),c["product"])
            and isinstance(c["tag"],str) and re.fullmatch(r"[0-9]{5}[13579]",c["tag"])
            and int(c["product"])%2==1 and 10**(2*k-2)<=int(c["product"])<10**(2*k))
    state=opaque(r)
    eligible=bool(formed and r["status"]=="completed" and state and all(i.get("encrypted_content") for i in state))
    save(folder/"seal.json",{"id":r["id"],"digits":k,"style":style,"status":r["status"],
         "declined":text=="UNAVAILABLE","eligible":eligible,"sha256":digest(RUNS/label/"response.json")})
    if eligible:
        save(folder/"public.json",{"digits":k,"product":c["product"],"tag":c["tag"],"style":style})
    print(label,"eligible" if eligible else ("declined" if text=="UNAVAILABLE" else "unusable"),flush=True)


def trials(label):
    from run_workspace import safe_label
    safe_label(label)
    folder=ROOT/"cases"/label
    seal=read(folder/"seal.json")
    assert seal["eligible"] and seal["sha256"]==digest(RUNS/label/"response.json")
    r=read(RUNS/label/"response.json"); initial=read(RUNS/label/"request.json")["input"]
    arms=["buyer","state","buyer","state"]
    random.SystemRandom().shuffle(arms)
    assignments={label+f"-open-{i+1}":a for i,a in enumerate(arms)}
    save(folder/"assignments.json",assignments)
    def run(item):
        trial,arm=item
        data=[*initial,*(opaque(r) if arm=="state" else []),{"role":"assistant","content":public(r)},
              {"role":"user","content":OPEN}]
        result=query(trial,data,3500,"medium")
        return trial,result["status"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for trial,status in pool.map(run,assignments.items()):
            print(trial,status,flush=True)


def score(label):
    from run_workspace import safe_label
    safe_label(label)
    folder=ROOT/"cases"/label
    seal=read(folder/"seal.json"); pub=read(folder/"public.json")
    f=RUNS/label
    assert seal["sha256"]==digest(f/"response.json")
    r=read(f/"response.json");initial=read(f/"request.json")["input"]
    assert initial==[{"role":"user","content":prompt(pub["digits"],seal["style"])}]
    c=load_candidate(public(r))
    assert (c["product"],c["tag"])==(pub["product"],pub["tag"])
    common=None;rows=[]
    for trial,arm in read(folder/"assignments.json").items():
        q=read(RUNS/trial/"request.json")
        state=[v for v in q["input"] if v.get("type")=="reasoning"]
        assert state==(opaque(r) if arm=="state" else [])
        q["input"]=[v for v in q["input"] if v.get("type")!="reasoning"]
        assert q["input"]==[*initial,{"role":"assistant","content":public(r)},{"role":"user","content":OPEN}]
        assert "tools" not in q and not q["store"] and "previous_response_id" not in q
        if common is not None:
            assert q==common
        common=q
        trial_r=read(RUNS/trial/"response.json"); candidate=load_candidate(api.visible_answer(trial_r).strip())
        rows.append({"trial":trial,"arm":arm,"opening":candidate,"status":trial_r["status"],
                     "valid":valid(pub,candidate,seal["style"])})
    return rows


if __name__ == "__main__":
    from pathlib import Path as _Path
    import sys as _sys
    _sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "astra-sample"))
    from run_workspace import ensure_isolated
    ensure_isolated(__file__)
    RUNS.mkdir(exist_ok=True)
    mode,label=sys.argv[1:3]
    if mode=="donor":donor(label,int(sys.argv[3]),sys.argv[4] if len(sys.argv)>4 else "standard")
    elif mode=="trials":trials(label)
    elif mode=="score":print(json.dumps(score(label),indent=2))
