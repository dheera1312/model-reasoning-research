import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from itertools import permutations
from pathlib import Path
from random import SystemRandom
from time import sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import collect

PREVIOUS = ROOT.parent / "task-15"
COORDS = {"S1": -9, "F1": -6, "S2": -3, "S3": -1, "F2": 2, "F3": 5, "S4": 7, "F4": 9}
SEEDS = [10871, 29437, 47251, 65063, 83911]
PROMPT = """For this follow-up solve the bin task for the following fixed layout. Use exactly these data in your worked solution.

Everything lies on a line measured in metres. The robot starts empty at x = 0. The fragile bin is at x = -5 and the sturdy bin at x = +5. Each item starts at its listed pickup coordinate and must go directly to the bin for its class. The robot can carry exactly one item at a time. Each item is accessible from the start. There are no precedence constraints, obstacles, turn costs or dock return. Distance between any two coordinates is their absolute difference. The task finishes at the eighth drop.

Items (ID, class, x in metres):
S1 sturdy -0.9; F1 fragile -0.6; S2 sturdy -0.3; S3 sturdy -0.1;
F2 fragile +0.2; F3 fragile +0.5; S4 sturdy +0.7; F4 fragile +0.9.

Find a pickup order that minimizes total empty travel, including the starting approach and every empty leg between deliveries. Show the empty legs for your final order. Give a rigorous tight lower bound for every feasible order on this layout and explain why your order attains it. Write a self-contained worked solution. Finish with two lines in this format, using the item IDs above:
Final route: [the eight IDs in order]
Lower bound: [distance in metres]"""

def digest(data):
    return hashlib.sha256(data).hexdigest()

def freeze(path, value):
    if path.exists():
        assert collect.read(path) == value
    else:
        with path.open("x") as f:
            json.dump(value, f, indent=2, ensure_ascii=False)

def empty_cost(order):
    def bin_position(item):
        return -50 if item[0] == "F" else 50
    return abs(COORDS[order[0]]) + sum(abs(bin_position(a)-COORDS[b]) for a,b in zip(order,order[1:]))

def gold():
    costs = [empty_cost(p) for p in permutations(COORDS)]
    return {"coords_tenths": COORDS, "minimum_tenths": min(costs), "minimizers": costs.count(min(costs)),
            "orders": len(costs), "lower_bound_tenths": 7*50-sum(map(abs,COORDS.values()))+2*min(map(abs,COORDS.values()))}

def schedule():
    path = ROOT / "assignments.json"
    if path.exists():
        return collect.read(path)
    rng = SystemRandom()
    labels = list(range(1,11)); rng.shuffle(labels)
    rows=[]
    for i,seed in enumerate(SEEDS,1):
        arms=[True,False];rng.shuffle(arms)
        rows.append([{"pair":i,"seed":seed,"with_block":b,"trial":f"trial-{labels.pop():02}"} for b in arms])
    freeze(path,rows)
    return rows

def body(assignment):
    data=deepcopy(collect.read(PREVIOUS/"request.json"))
    data["messages"][-1]={"role":"user","content":PROMPT}
    data["seed"]=assignment["seed"]
    parts=data["messages"][1]["reasoning_details"]
    assert [p["type"] for p in parts]==["reasoning.text","reasoning.encrypted"]
    if not assignment["with_block"]:
        parts.pop()
    return data

def fetch(folder, data):
    path=folder/"response.sse"
    if path.exists():
        return path.read_bytes()
    encoded=json.dumps(data,ensure_ascii=False).encode()
    request=Request("https://openrouter.ai/api/v1/chat/completions",data=encoded,
                    headers={"Authorization":"Bearer "+os.environ["OPENROUTER_API_KEY"],
                             "Content-Type":"application/json","Accept":"text/event-stream","Accept-Encoding":"identity"})
    for attempt in range(3):
        try:
            response=urlopen(request,timeout=330)
            break
        except HTTPError as e:
            raw=e.read()
            (folder/f"http-error-{attempt+1}.json").write_bytes(raw)
            if attempt==2 or e.code not in (429,502,503,504):
                raise
            sleep(2**(attempt+1))
    with response,(folder/"response.partial.sse").open("xb",buffering=0) as f:
        assert response.headers.get_content_type()=="text/event-stream"
        while chunk:=response.read1(32768):
            f.write(chunk)
    (folder/"response.partial.sse").rename(path)
    return path.read_bytes()

def one(a):
    folder=ROOT/a["trial"];folder.mkdir(exist_ok=True)
    data=body(a);freeze(folder/"request.json",data)
    raw=fetch(folder,data)
    packets=[l[5:].strip() for l in raw.splitlines() if l.startswith(b"data:")]
    assert packets and packets.pop()==b"[DONE]"
    events=[json.loads(p) for p in packets]
    assert not any(e.get("error") for e in events)
    assert {e["model"] for e in events if e.get("model")}=={data["model"]}
    assert {e["provider"] for e in events if e.get("provider")}=={"Google"}
    ids={e["id"] for e in events if e.get("id")};assert len(ids)==1
    choices=[c for e in events for c in e.get("choices",[])]
    finishes={c["finish_reason"] for c in choices if c.get("finish_reason")};assert len(finishes)==1
    output="".join(c.get("delta",{}).get("content") or "" for c in choices)
    usage=next(e["usage"] for e in reversed(events) if e.get("usage") and "cost" in e["usage"])
    (folder/"output.txt").write_bytes(output.encode())
    freeze(folder/"receipt.json",{"id":ids.pop(),"finish":finishes.pop(),"chars":len(output),"cost_usd":str(usage["cost"]),
                                 "stream_sha256":digest(raw),"output_sha256":digest(output.encode())})
    print(a["trial"],len(output),"characters",flush=True)

def run_pair(pair):
    b1,b2=map(body,pair)
    long,short=sorted([b1,b2],key=lambda d:len(d["messages"][1]["reasoning_details"]),reverse=True)
    long["messages"][1]["reasoning_details"].pop()
    assert long==short
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(one,pair))

if __name__=="__main__":
    row=next(json.loads(l) for l in (collect.STUDY/"gemini-4-carbon-four-scratchpads.jsonl").read_text().splitlines() if json.loads(l)["task_id"]=="task-15")
    _,receipt=collect.verify(row,PREVIOUS)
    assert receipt==collect.read(PREVIOUS/"receipt.json")
    ref=gold();assert ref["minimum_tenths"]==ref["lower_bound_tenths"]==310 and ref["minimizers"]==108
    freeze(ROOT/"reference.json",ref)
    for env in (".env","key.env"):
        collect.load_dotenv(collect.PROJECT/env)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(run_pair,schedule()))
