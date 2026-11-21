"""Retry only requests that have no response after a terminated transport attempt."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
from urllib.request import Request,urlopen
from ladder import ROOT,RUNS,PROJECT,read,save


def recover(case):
    from run_workspace import safe_label
    safe_label(case)
    labels=read(ROOT/"cases"/case/"assignments.json")
    def one(label):
        safe_label(label)
        folder=RUNS/label
        if (folder/"response.json").exists():
            return
        data=(folder/"request.json").read_bytes()
        body=json.loads(data)
        attempts=list(folder.glob("transport-retry-*.json"))
        number=len(attempts)+1
        save(folder/f"transport-retry-{number}.json",{"previous_attempt":"no response body or generation ID retained",
             "request_source":"request.json","retry_number":number})
        if body.get("stream"):
            from stream_transport import send
            obj=send(folder,body)
            print(label,obj["status"],"retained after streaming retry",flush=True)
            return
        req=Request("https://openrouter.ai/api/v1/responses",data=data,headers={
            "Content-Type":"application/json","Authorization":"Bearer "+os.environ["OPENROUTER_API_KEY"]})
        with urlopen(req,timeout=300) as r:
            raw=r.read()
        with (folder/"response.json").open("xb") as f:f.write(raw)
        obj=json.loads(raw)
        assert obj["model"]=="openai/gpt-6-astra" and obj["status"] in {"completed","incomplete"}
        print(label,"retained after retry",flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(one,labels))


if __name__ == "__main__":
    from pathlib import Path as _Path
    import sys as _sys
    _sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "astra-sample"))
    from run_workspace import ensure_isolated
    ensure_isolated(__file__)
    recover(sys.argv[1])
