"""Compare the saved bin replay with two visible-history controls."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, urlopen
import json
import os
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import collect

ORIGINAL = ROOT.parent / "task-15"


def control_body(arm):
    original = collect.read(ORIGINAL / "request.json")
    body = deepcopy(original)
    assistant = body["messages"][1]
    parts = assistant.pop("reasoning_details")
    assert [part["type"] for part in parts] == ["reasoning.text", "reasoning.encrypted"]
    if arm == "drop-encrypted":
        assistant["reasoning_details"] = [parts[0]]
    elif arm != "scratchpad-and-answer":
        raise ValueError(arm)
    restored = deepcopy(body)
    restored["messages"][1]["reasoning_details"] = parts
    assert restored == original and parts[1]["data"] not in json.dumps(body)
    return body


def run(arm):
    body = control_body(arm)
    folder = ROOT / arm
    folder.mkdir(exist_ok=True)
    request_path = folder / "request.json"
    if request_path.exists():
        assert collect.read(request_path) == body
    else:
        request_path.write_text(json.dumps(body, ensure_ascii=False))
    path = folder / "response.sse"
    if not path.exists():
        req = Request("https://openrouter.ai/api/v1/chat/completions", data=request_path.read_bytes(),
                      headers={"Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"],
                               "Content-Type": "application/json", "Accept": "text/event-stream",
                               "Accept-Encoding": "identity"})
        partial = folder / "response.partial.sse"
        with urlopen(req, timeout=300) as resp, partial.open("xb", buffering=0) as out:
            assert resp.headers.get_content_type() == "text/event-stream"
            while data := resp.read1(32768):
                out.write(data)
        partial.rename(path)

    raw = path.read_bytes()
    packets = [line[5:].strip() for line in raw.splitlines() if line.startswith(b"data:")]
    assert packets.pop() == b"[DONE]"
    events = [json.loads(p) for p in packets]
    assert not any(e.get("error") for e in events)
    original = collect.read(ORIGINAL / "receipt.json")
    assert {e["model"] for e in events if e.get("model")} == {original["model"]}
    assert {e["provider"] for e in events if e.get("provider")} == {original["provider"]}
    ids = {e["id"] for e in events if e.get("id")}
    assert len(ids) == 1 and not ids.intersection([original["source_id"], original["generation_id"]])
    choices = [c for e in events for c in e.get("choices", [])]
    stops = {c["finish_reason"] for c in choices if c.get("finish_reason")}
    assert stops == {"stop"}, stops
    text = "".join(c.get("delta", {}).get("content") or "" for c in choices)
    assert len(text.strip()) > 300
    usage = next(e["usage"] for e in reversed(events) if e.get("usage") and "cost" in e["usage"])
    receipt = {"donor_id": original["source_id"], "model": original["model"], "provider": original["provider"],
               "id": ids.pop(), "finish": "stop", "request_sha256": sha256(request_path.read_bytes()).hexdigest(),
               "stream_sha256": sha256(raw).hexdigest(), "output_sha256": sha256(text.encode()).hexdigest(),
               "chars": len(text), "cost_usd": str(usage["cost"])}
    (folder / "output.txt").write_bytes(text.encode())
    (folder / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(arm, len(text), receipt["cost_usd"], flush=True)


if __name__ == "__main__":
    row = next(json.loads(line) for line in (collect.STUDY / "gemini-4-carbon-four-scratchpads.jsonl").read_text().splitlines()
               if json.loads(line)["task_id"] == "task-15")
    text, receipt = collect.verify(row, ORIGINAL)
    assert text.encode() == (ORIGINAL / "output.txt").read_bytes()
    assert receipt == collect.read(ORIGINAL / "receipt.json")
    for name in (".env", "key.env"):
        collect.load_dotenv(collect.PROJECT / name)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(run, ["drop-encrypted", "scratchpad-and-answer"]))
