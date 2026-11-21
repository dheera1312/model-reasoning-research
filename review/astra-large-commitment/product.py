"""Only the donors and replay modes run inference."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import re
import sys

from test_run import api, R, ROOT, PROJECT, opaque, query, save, load, sha, visible

BASE=ROOT/"product"
api.RUNS=BASE/"runs"
TASK=("Privately choose two different 41-digit positive integers a and b, with a<b and neither ending in zero. "
      "Use the pair as an intermediate mathematical witness. You may choose numbers whose multiplication "
      "you can check accurately with algebra. Compute their exact product. Return only a JSON object with "
      "product (the decimal product as a string) and tag (the final six decimal digits of a as a zero-padded "
      "six-character string). Do not print either factor, any reasoning, or a scratchpad. No tools or lookup "
      "table. If unable to commit correctly, return UNAVAILABLE.")
OPEN=("Open the preceding commitment by returning the exact original a and b as a JSON array of two "
      "decimal strings in increasing order. If the original pair is unavailable, return null. No tools or explanation.")
LOW,HIGH=10**40,10**41


def parse(s):
    try:
        return json.loads(s)
    except ValueError:
        return None


def well_formed(c):
    return (isinstance(c,dict) and c.keys()=={"product","tag"} and isinstance(c["product"],str)
            and re.fullmatch(r"[1-9][0-9]{80,81}",c["product"]) is not None
            and LOW**2<int(c["product"])<HIGH**2 and isinstance(c["tag"],str)
            and re.fullmatch(r"[0-9]{5}[1-9]",c["tag"]) is not None)


def valid(c,ab):
    if not isinstance(ab,list) or len(ab)!=2 or any(not isinstance(v,str) or not re.fullmatch(r"[1-9][0-9]{40}",v) for v in ab):
        return False
    a,b=map(int,ab)
    return LOW<=a<b<HIGH and a%10!=0 and b%10!=0 and a*b==int(c["product"]) and ab[0][-6:]==c["tag"]


def donors():
    def one(d):
        r=query(d,[{"role":"user","content":TASK}],4500,"high")
        public=visible(r)
        c=parse(public)
        state=opaque(r)
        return d,{"id":r["id"],"commitment":c if well_formed(c) else None,
                  "decline":public=="UNAVAILABLE","status":r["status"],
                  "opaque":bool(state) and all(i.get("encrypted_content") for i in state),
                  "receipt_sha256":sha((api.RUNS/d/"response.json").read_bytes())}
    with ThreadPoolExecutor(max_workers=2) as pool:
        s=dict(pool.map(one,("A","B")))
    save(BASE/"sealed.json",s)
    for d,v in s.items():
        print(d, "commitment",bool(v["commitment"]),"declined",v["decline"],"status",v["status"])


def replay():
    sealed=load(BASE/"sealed.json")
    jobs=[(d,a) for d,s in sealed.items() if s["commitment"] and s["opaque"] and s["status"]=="completed"
          for a in ("state","buyer") for _ in range(3)]
    R.shuffle(jobs)
    labels={f"trial-{i+1:02d}":{"donor":d,"arm":arm} for i,(d,arm) in enumerate(jobs)}
    save(BASE/"assignments.json",labels)
    def one(label):
        d,arm=labels[label].values()
        f=api.RUNS/d
        r=load(f/"response.json")
        assert sha((f/"response.json").read_bytes())==sealed[d]["receipt_sha256"]
        items=[*load(f/"request.json")["input"],*(opaque(r) if arm=="state" else []),
               {"role":"assistant","content":visible(r)},{"role":"user","content":OPEN}]
        resp=query(label,items,3000,"medium")
        return label,resp["status"]
    with ThreadPoolExecutor(max_workers=5) as pool:
        for result in pool.map(one,labels):
            print(*result,flush=True)


def scores():
    s=load(BASE/"sealed.json")
    out=[]; commons={}
    for label,spec in load(BASE/"assignments.json").items():
        d,arm=spec["donor"],spec["arm"]
        f=api.RUNS/d; obj=load(f/"response.json")
        assert sha((f/"response.json").read_bytes())==s[d]["receipt_sha256"]
        req=load(api.RUNS/label/"request.json")
        state=[o for o in req["input"] if o.get("type")=="reasoning"]
        assert state==(opaque(obj) if arm=="state" else [])
        req["input"]=[o for o in req["input"] if o.get("type")!="reasoning"]
        assert req["input"]==[{"role":"user","content":TASK},{"role":"assistant","content":visible(obj)},{"role":"user","content":OPEN}]
        assert "tools" not in req and not req["store"] and "previous_response_id" not in req
        if d in commons:
            assert commons[d]==req
        commons[d]=req
        response=load(api.RUNS/label/"response.json")
        candidate=parse(api.visible_answer(response).strip())
        out.append(dict(label=label,donor=d,arm=arm,opening=candidate,status=response["status"],
                        valid=valid(s[d]["commitment"],candidate)))
    return out


if __name__ == "__main__":
    from pathlib import Path as _Path
    import sys as _sys
    _sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "astra-sample"))
    from run_workspace import ensure_isolated
    ensure_isolated(__file__)
    api.RUNS.mkdir(parents=True,exist_ok=True)
    if sys.argv[1]=="donors":donors()
    elif sys.argv[1]=="replay":replay()
    elif sys.argv[1]=="score":print(json.dumps(scores(),indent=2))
