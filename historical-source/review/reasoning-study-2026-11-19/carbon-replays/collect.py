"""Collect public worked solutions as continuations of the four saved Carbon calls."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
STUDY = ROOT.parent
PROJECT = STUDY.parents[1]
MODEL = "google/gemini-4-carbon"
ROUTES = {"Google": "google-vertex", "Google AI Studio": "google-ai-studio"}
FOLLOW_UP = (
    "Give the robotics team a complete, standalone worked solution to the original task. "
    "Explain the decision, compare viable options, and show the calculations or "
    "preconditions needed to check the plan. Distinguish the facts given in the task "
    "from any additional assumptions. Finish with your recommendation and its main "
    "limitation. Write the solution in ordinary prose, using equations where they help."
)


def read(path):
    return json.loads(path.read_bytes())


def source(row):
    original = PROJECT / row["source_response"]
    assert sha256(original.read_bytes()).hexdigest() == row["source_response_sha256"]
    response = read(original)
    request = read(PROJECT / row["source_request"])
    message = response["choices"][0]["message"]
    assert request["model"] == response["model"] == MODEL
    assert response["choices"][0]["finish_reason"] == "stop"
    assert json.loads(message["content"]) == {
        "scratchpad": row["scratchpad"], "answer": row["same_call_answer"]
    }
    assert any(part.get("type") == "reasoning.encrypted" and part.get("data")
               for part in message["reasoning_details"])
    assistant = {key: message[key] for key in ("role", "content", "reasoning_details")}
    conversation = [*request["messages"], assistant, {"role": "user", "content": FOLLOW_UP}]
    return response, conversation


def verify(row, folder):
    donor, conversation = source(row)
    sent = read(folder / "request.json")
    assert sent["messages"] == conversation and sent["model"] == donor["model"]
    raw = (folder / "response.sse").read_bytes()
    packet = [line[5:].strip() for line in raw.splitlines() if line.startswith(b"data:")]
    assert packet and packet.pop() == b"[DONE]", "Incomplete stream"
    events = [json.loads(line) for line in packet]
    assert not any(e.get("error") for e in events), "Error in stream"
    ids = {e["id"] for e in events if e.get("id")}
    models = {e["model"] for e in events if e.get("model")}
    providers = {e["provider"] for e in events if e.get("provider")}
    assert len(ids) == 1 and donor["id"] not in ids
    assert models == {MODEL} and providers == {donor["provider"]}, (models, providers)
    choices = [choice for e in events for choice in e.get("choices", [])]
    stops = {choice.get("finish_reason") for choice in choices if choice.get("finish_reason")}
    assert stops == {"stop"}, f"Reply ended with {stops}"
    text = "".join(choice.get("delta", {}).get("content") or "" for choice in choices)
    assert len(text.strip()) > 300
    usage = next(e["usage"] for e in reversed(events) if e.get("usage") and "cost" in e["usage"])
    receipt = {
        "source_id": donor["id"], "source_sha256": row["source_response_sha256"],
        "generation_id": ids.pop(), "model": MODEL, "provider": donor["provider"],
        "finish_reason": "stop", "body_sha256": sha256(raw).hexdigest(),
        "output_chars": len(text), "output_sha256": sha256(text.encode()).hexdigest(),
        "cost_usd": str(usage["cost"]),
    }
    return text, receipt


def collect(row):
    task = row["task_id"]
    folder = ROOT / task
    folder.mkdir(exist_ok=True)
    donor, conversation = source(row)
    body = {
        "model": MODEL, "messages": conversation, "stream": True,
        "stream_options": {"include_usage": True}, "temperature": 0.2,
        "reasoning": {"effort": "low"}, "max_tokens": 14000,
        "provider": {"only": [ROUTES[donor["provider"]]], "allow_fallbacks": False,
                     "max_price": {"prompt": 2, "completion": 10}},
    }
    request_path = folder / "request.json"
    if request_path.exists():
        assert read(request_path) == body
    else:
        request_path.write_text(json.dumps(body, ensure_ascii=False))
    if not (folder / "response.sse").exists():
        req = Request("https://openrouter.ai/api/v1/chat/completions",
                      data=request_path.read_bytes(),
                      headers={"Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"],
                               "Content-Type": "application/json", "Accept": "text/event-stream",
                               "Accept-Encoding": "identity"})
        try:
            response = urlopen(req, timeout=300)
        except HTTPError as error:
            raw = error.read()
            (folder / "http-error.json").write_bytes(raw)
            reason = json.loads(raw).get("error", {}).get("message", "")
            raise RuntimeError(f"{task} HTTP {error.code}: {reason[:180]}") from error
        partial = folder / "response.partial.sse"
        with response, partial.open("xb", buffering=0) as out:
            assert response.headers.get_content_type() == "text/event-stream"
            while data := response.read1(32768):
                out.write(data)
        partial.rename(folder / "response.sse")
    text, receipt = verify(row, folder)
    (folder / "output.txt").write_bytes(text.encode())
    (folder / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(task, receipt["provider"], len(text), "characters", receipt["cost_usd"], "USD", flush=True)


if __name__ == "__main__":
    for name in (".env", "key.env"):
        load_dotenv(PROJECT / name)
    rows = [json.loads(line) for line in (STUDY / "gemini-4-carbon-four-scratchpads.jsonl").read_text().splitlines()]
    if sys.argv[1:]:
        rows = [row for row in rows if row["task_id"] in sys.argv[1:]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(collect, rows))
