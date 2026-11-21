"""Score final routes in integer tenths and attach blind proof reviews."""
import re
from decimal import Decimal
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parent


def load(path):
    return json.loads(path.read_text())
def strip_format(line):
    return line.replace("*","").replace("`","").replace("$","").replace("{","").replace("}","").replace(r"\[","[").replace(r"\]","]")
def parse_final(text, field):
    pattern = r"^\s*(?:[-#>]\s*)*"+field+r"\s*:\s*(.*)$"
    lines = [strip_format(line) for line in text.splitlines()]
    matches = [(i,m.group(1)) for i,l in enumerate(lines) if (m:=re.match(pattern,l,re.I))]
    if not matches:
        return ""
    ix,tail=matches[-1]
    return tail or next((l for l in lines[ix+1:] if l.strip()),"")
def route_cost(route,coords):
    if len(route)!=8 or set(route)!=set(coords):return None
    return abs(coords[route[0]]) + sum(abs((-50 if a[0]=="F" else 50)-coords[b]) for a,b in zip(route,route[1:]))
def route_record(folder):
    ref=load(ROOT/"reference.json")
    text=(folder/"output.txt").read_text()
    route_text=parse_final(text,"Final route")
    route=re.findall(r"(?<![A-Za-z0-9])([FS])\s*[_\-]?\s*([1-4])(?!\d)",route_text,re.I)
    route=[a.upper()+b for a,b in route]
    bound_text=parse_final(text,"Lower bound")
    nums=re.findall(r"(?<![\w.])\d+(?:\.\d+)?",bound_text)
    val=route_cost(route,ref['coords_tenths'])
    return {"route":route,"empty_m":None if val is None else val/10,"route_pass":val==ref["minimum_tenths"],
            "stated_bound_line":bound_text,"numeric_bound_m":float(nums[0]) if nums else None}
def identities():
    import hashlib
    assignments=load(ROOT/"assignments.json")
    ids=set()
    for pair in assignments:
        bodies=[]
        for a in pair:
            folder=ROOT/a["trial"]
            req=load(folder/"request.json")
            assert req["seed"]==a["seed"] and len(req["messages"][1]["reasoning_details"])==1+int(a["with_block"])
            if a["with_block"]:assert req["messages"][1]["reasoning_details"].pop()["type"]=="reasoning.encrypted"
            bodies.append(req)
            receipt=load(folder/"receipt.json")
            assert receipt["id"] not in ids
            ids.add(receipt["id"])
            assert hashlib.sha256((folder/"output.txt").read_bytes()).hexdigest()==receipt["output_sha256"]
        assert bodies[0]==bodies[1]
    assert len(ids)==10
    return assignments

def aggregate():
    grades=load(ROOT/"blind-grades.json")
    assignments=identities()
    pairs=[]
    for i, pair in enumerate(assignments,1):
        entries={"pair":i}
        for a in pair:
            folder=ROOT/a["trial"];grade=grades[a["trial"]];r=route_record(folder)
            if grade.get("route_override"):
                r["route"]=grade["route_override"]; cost=route_cost(r["route"],load(ROOT/"reference.json")["coords_tenths"])
                r["empty_m"]=None if cost is None else cost/10;r["route_pass"]=cost==310
            r["bound_pass"]=grade["proof_pass"];r["review"]=grade["review"]
            r["both"]=r["route_pass"] and r["bound_pass"]
            r["trial"]=a["trial"]
            entries["with" if a["with_block"] else "without"]=r
        pairs.append(entries)
    n={arm:{k:sum(p[arm][k] for p in pairs) for k in ["route_pass","bound_pass","both"]} for arm in ("with","without")}
    discord={k:{"with_only":sum(p["with"][k] and not p["without"][k] for p in pairs),"without_only":sum(p["without"][k] and not p["with"][k] for p in pairs)} for k in ("route_pass","bound_pass","both")}
    chosen=next((p["pair"] for p in pairs if p["with"]["both"] and p["without"]["both"]),None) or next((p["pair"] for p in pairs if p["with"]["both"] or p["without"]["both"]),1)
    usd=sum(Decimal(load(f)["cost_usd"]) for f in ROOT.glob("trial-*/receipt.json"))
    return {"counts":n,"discordances":discord,"example_pair":chosen,"cost_usd":str(usd),"pairs":pairs}

if __name__=="__main__":
    r=aggregate()
    (ROOT/"results.json").write_text(json.dumps(r,indent=2)+"\n")
    print({k:v for k,v in r.items() if k!="pairs"})
