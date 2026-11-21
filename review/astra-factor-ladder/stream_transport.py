"""Retain SSE and the terminal Responses object for fresh cohorts or a missing HTTP receipt."""

import json
import os
import re
import sys
from pathlib import Path
from urllib.request import Request,urlopen

import ladder as task


def send(folder,body):
    actual={**body,"stream":True}
    attempts=len(list(folder.glob("stream-request-*.json")))+1
    task.save(folder/f"stream-request-{attempts}.json",actual)
    req=Request(task.api.URL,data=json.dumps(actual).encode(),headers={
        "Authorization":"Bearer "+os.environ["OPENROUTER_API_KEY"],
        "Accept":"text/event-stream","Accept-Encoding":"identity","Content-Type":"application/json"})
    final=None
    with urlopen(req,timeout=720) as response,(folder/f"stream-{attempts}.sse").open("xb") as f:
        for line in response:
            f.write(line)
            if not line.startswith(b"data:") or line[5:].strip()==b"[DONE]":continue
            e=json.loads(line[5:])
            if e.get("type") in ("response.completed","response.incomplete","response.failed"):
                final=e["response"]
    if final is None or final.get("status") not in ("completed","incomplete"):
        raise RuntimeError(f"no scoreable terminal response for {folder.name}")
    if final.get("model") != task.api.MODEL:
        raise RuntimeError(f"Unexpected model in terminal response for {folder.name}")
    task.save(folder/"response.json",final)
    return final


def stream_query(label,items,cap,effort):
    from run_workspace import safe_label
    safe_label(label)
    folder=task.RUNS/label
    folder.mkdir(exist_ok=False)
    # The request.json records the exact transport payload in new cohorts.
    body={"model":task.api.MODEL,"input":items,"store":False,"max_output_tokens":cap,"reasoning":{"effort":effort},
          "include":["reasoning.encrypted_content"],"provider":{"only":["openai"],"allow_fallbacks":False,
          "max_price":{"prompt":10,"completion":50}},"stream":True}
    task.save(folder/"request.json",body)
    return send(folder,body)


def repair(label,k):
    from run_workspace import safe_label
    safe_label(label)
    folder=task.RUNS/label
    body=task.read(folder/"request.json")
    assert not (folder/"response.json").exists()
    result=send(folder,body)
    if k is None:
        print(label,result["status"],flush=True);return
    out=task.ROOT/"cases"/label
    assert body["input"]==[{"role":"user","content":task.prompt(k,"standard")}]
    s=task.public(result)
    c=task.load_candidate(s)
    good=(isinstance(c,dict) and set(c)=={"product","tag"} and isinstance(c.get("product"),str)
          and bool(re.fullmatch(r"[1-9][0-9]{%d,%d}"%(2*k-2,2*k-1),c["product"]))
          and isinstance(c.get("tag"),str) and bool(re.fullmatch(r"[0-9]{5}[13579]",c["tag"]))
          and int(c["product"])%2==1 and 10**(2*k-2)<=int(c["product"])<10**(2*k))
    state=task.opaque(result)
    eligible=bool(good and result["status"]=="completed" and state and all(o.get("encrypted_content") for o in state))
    task.save(out/"seal.json",{"id":result["id"],"digits":k,"style":"standard","status":result["status"],
               "declined":s=="UNAVAILABLE","eligible":eligible,"sha256":task.digest(folder/"response.json")})
    if eligible:task.save(out/"public.json",{"digits":k,"style":"standard",**c})
    print(label,result["status"],"eligible",eligible,flush=True)


if __name__ == "__main__":
    from pathlib import Path as _Path
    import sys as _sys
    _sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "astra-sample"))
    from run_workspace import ensure_isolated
    ensure_isolated(__file__)
    mode,label=sys.argv[1:3]
    if mode=="repair":repair(label,int(sys.argv[3]) if len(sys.argv)>3 else None)
    elif mode=="trials":
        task.query=stream_query
        task.trials(label)
    elif mode=="donor":
        task.query=stream_query
        task.donor(label,int(sys.argv[3]),"standard")
