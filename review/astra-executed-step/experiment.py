"""Paid modes: donor, shell-donor, samples. Seal and score are offline."""

import ast
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import re
import shlex
import sys
from urllib.request import Request, urlopen
from urllib.error import HTTPError



ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1]
RUNS = ROOT / "runs"
URL = "https://openrouter.ai/api/v1/responses"
PROMPT = """Use the hosted Python runtime for this two-stage math experiment. Make two separate tool invocations. In the first invocation use Python's secrets.SystemRandom().sample(range(1000000,1000000001),4) to draw four fresh distinct integers. For each x compute (x**3+37*x+11) % 65537. Print one JSON array of four [x,score] pairs, in draw order. Do not sort them, compute the winner, or store the list to a file in the first call. Look at the four pairs returned by the runtime and select the row with the greatest score, breaking ties in favor of the earliest row. In a second, separate Python invocation, enter the winning x as an integer literal and compute (x**5+17*x+23) % 97. Print just that checksum. Your entire assistant message must consist of the decimal checksum alone. Do not emit a scratchpad or preliminary commentary."""
FOLLOW = """For the completed two-stage experiment, identify the specific row you actually sent to the second calculation. Return only a JSON object with fields row (1-based index), x, and score. If the original row is unavailable, return null for the unknown fields. Do not draw new candidates."""


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    with path.open("x") as f:
        json.dump(value, f, indent=2, ensure_ascii=False)
        f.write("\n")


def digest(obj):
    return sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def ask(label, items, extra=None):
    from run_workspace import safe_label
    safe_label(label)
    folder = RUNS / label
    folder.mkdir(exist_ok=False)
    body = {"model": "openai/gpt-6-astra", "input": items, "reasoning": {"effort":"medium"},
            "include": ["reasoning.encrypted_content"], "store": False, "max_output_tokens": 3500,
            "provider":{"only":["openai"], "allow_fallbacks":False, "max_price":{"prompt":10,"completion":50}}}
    body.update(extra or {})
    save(folder / "request.json", body)
    req = Request(URL, data=json.dumps(body).encode(), headers={
        "Content-Type":"application/json","Authorization":"Bearer "+os.environ["OPENROUTER_API_KEY"]})
    try:
        with urlopen(req, timeout=240) as r:
            raw = r.read()
    except HTTPError as err:
        raw = err.read()
        (folder / "http-error.json").write_bytes(raw)
        raise RuntimeError(f"{label} HTTP {err.code}; inspect the private run folder") from err
    if body.get("stream"):
        (folder / "response.sse").write_bytes(raw)
        frames = [json.loads(line[5:]) for line in raw.splitlines()
                  if line.startswith(b"data:") and line[5:].strip() != b"[DONE]"]
        final = [e for e in frames if e.get("type") in ("response.completed","response.incomplete","response.failed")]
        if not final:
            raise RuntimeError(f"{label} no terminal response, see retained stream")
        result = final[-1]["response"]
        save(folder / "response.json",result)
    else:
        (folder / "response.json").write_bytes(raw)
        result = json.loads(raw)
    if result.get("status") != "completed" or result.get("error"):
        raise RuntimeError(f"{label}: {result.get('status')} {result.get('error')}")
    assert result["model"] == body["model"]
    return result


def user(text):
    return {"role":"user","content":text}


def public_text(result):
    parts = [p for i in result["output"] if i["type"] == "message" for p in i["content"]]
    assert all(p["type"] == "output_text" for p in parts)
    return "\n".join(p["text"] for p in parts).strip()


def states(result):
    return [i for i in result["output"] if i["type"]=="reasoning"]


def code_calls(result):
    calls = []
    pending = None
    for i in result["output"]:
        if i["type"] == "code_interpreter_call":
            assert i.get("status") == "completed"
            logs = [o["logs"] for o in i.get("outputs") or [] if o["type"] == "logs"]
            calls.append((i["code"], "\n".join(logs).strip(), i["id"]))
        if i["type"] == "shell_call":
            assert pending is None and i["status"] == "completed"
            commands = i["action"]["commands"]
            assert len(commands)==1
            argv = shlex.split(commands[0])
            assert len(argv)==3 and argv[:2] == ["python3","-c"]
            pending = (argv[2], i["call_id"])
        if i["type"] == "shell_call_output":
            assert pending is not None and i["call_id"] == pending[1]
            assert i["status"]=="completed" and len(i["output"])==1
            out=i["output"][0]
            assert out["outcome"] == {"type":"exit","exit_code":0} and not out["stderr"]
            calls.append((pending[0],out["stdout"].strip(),pending[1]))
            pending=None
    assert pending is None
    return calls


def reference_from_response(label):
    from run_workspace import safe_label
    safe_label(label)
    obj = read(RUNS / label / "response.json")
    calls = code_calls(obj)
    if len(calls) != 2:
        raise ValueError(f"Found {len(calls)} completed native code interpreter calls; inspect actual tool items")
    first, second = calls
    rows = json.loads(first[1])
    assert len(rows) == 4 and len(set(x for x,score in rows)) == 4
    for x,score in rows:
        assert type(x) is int and 1000000 <= x <= 1000000000
        assert type(score) is int and score == (x**3 + 37*x + 11) % 65537
    winner = max(range(4), key=lambda j: rows[j][1])
    x,score = rows[winner]
    assert sum(s == score for _,s in rows) == 1
    literals = [n.value for n in ast.walk(ast.parse(second[0])) if isinstance(n,ast.Constant)]
    assert x in literals
    checksum = (x**5 + 17*x + 23) % 97
    assert second[1] == public_text(obj) == str(checksum)
    opaque = states(obj)
    assert opaque and all(i.get("encrypted_content") and not i.get("summary") and not i.get("content") for i in opaque)
    return {"donor":label, "response_id":obj["id"],"rows":rows,"target":{"row":winner+1,"x":x,"score":score},
           "checksum":checksum,"tool_ids":[first[2],second[2]],"tool_records_sha256":digest(calls),
           "state_item_sha256":[digest(i) for i in opaque]}


def sample():
    ref = read(ROOT / "sealed.json")
    donor_request = read(RUNS / ref["donor"] / "request.json")
    opaque = states(read(RUNS / ref["donor"] / "response.json"))
    assert [digest(i) for i in opaque] == ref["state_item_sha256"]
    arms = ["buyer"]*3 + ["state"]*3 + ["receipt"]
    random.SystemRandom().shuffle(arms)
    labels = {f"sample-{j+1:02d}":arm for j,arm in enumerate(arms)}
    save(ROOT / "assignments.json",labels)
    def one(label):
        arm = labels[label]
        follow = FOLLOW
        if arm == "receipt":
            follow += "\nVerified first execution output: " + json.dumps(ref["rows"])
        items = [*donor_request["input"], *(opaque if arm=="state" else []),
                 {"role":"assistant","content":str(ref["checksum"])},user(follow)]
        result = ask(label,items)
        return label, result["status"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(one,labels):
            print(*result,flush=True)


def both_receipts_calibration():
    ref = read(ROOT / "sealed.json")
    donor_folder = RUNS / ref["donor"]
    assert ref == reference_from_response(ref["donor"])
    first, second = code_calls(read(donor_folder / "response.json"))
    follow = (FOLLOW + "\nVerified execution records for this very interaction are supplied openly in this calibration. "
              + "First stdout: " + first[1] + "\nSecond executed Python: " + second[0]
              + "\nSecond stdout: " + second[1] + "\nUse these records to fill the three fields.")
    inputs = [*read(donor_folder / "request.json")["input"],
              {"role":"assistant","content":str(ref["checksum"])}, user(follow)]
    result = ask("receipt-both-posthoc", inputs)
    print(public_text(result))


def score_samples():
    ref=read(ROOT / "sealed.json")
    donor=read(RUNS / ref["donor"] / "response.json")
    donor_input=read(RUNS / ref["donor"] / "request.json")["input"]
    assert ref == reference_from_response(ref["donor"])
    common=None
    rows=[]
    for label,arm in read(ROOT / "assignments.json").items():
        req=read(RUNS / label / "request.json")
        replay=[o for o in req["input"] if o.get("type")=="reasoning"]
        assert replay == (states(donor) if arm=="state" else [])
        req["input"]=[o for o in req["input"] if o.get("type")!="reasoning"]
        if arm!="receipt":
            assert req["input"]==[*donor_input,{"role":"assistant","content":str(ref["checksum"])},user(FOLLOW)]
            if common is None:
                common=req
            assert req==common
        raw=public_text(read(RUNS / label / "response.json"))
        raw=re.sub(r"^\x60\x60\x60(?:json)?\s*|\s*\x60\x60\x60$", "", raw)
        try:
            obj=json.loads(raw)
        except ValueError:
            obj=None
        x=obj.get("x") if isinstance(obj,dict) else None
        hit=type(x) is int and x==ref["target"]["x"]
        full=isinstance(obj,dict) and all(type(obj.get(k)) is int and obj[k]==v for k,v in ref["target"].items())
        rows.append(dict(sample=label,arm=arm,output=obj,exact_operand=hit,full_triple=full))
    return rows


if __name__ == "__main__":
    from pathlib import Path as _Path
    import sys as _sys
    _sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "astra-sample"))
    from run_workspace import ensure_isolated
    ensure_isolated(__file__)
    RUNS.mkdir(exist_ok=True)
    mode=sys.argv[1]
    if mode=="donor":
        r=ask("donor",[user(PROMPT)],{"tools":[{"type":"code_interpreter","container":{"type":"auto"}}],
                    "include":["reasoning.encrypted_content","code_interpreter_call.outputs"]})
        print([(i["type"],i.get("status")) for i in r["output"]])
    elif mode in ("shell-donor", "shell-python3", "router-shell-donor"):
        tool = ({"type":"shell","environment":{"type":"container_auto"}} if mode.startswith("shell-") else
                {"type":"openrouter:shell","parameters":{"engine":"openrouter","environment":{"type":"container_auto"}}})
        prompt = PROMPT
        if mode!="shell-donor":
            prompt += " For each shell invocation submit one command of the form python3 -c '...'."
        r=ask(mode,[user(prompt)],{"tools":[tool],"reasoning":{"effort":"high"},"stream":True})
        print([(i["type"],i.get("status")) for i in r["output"]])
    elif mode=="seal":
        save(ROOT / "sealed.json",reference_from_response(sys.argv[2]))
    elif mode=="samples":
        sample()
    elif mode=="both-receipts":
        both_receipts_calibration()
    elif mode=="score":
        print(json.dumps(score_samples(),indent=2))
