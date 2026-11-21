"""Original request serialization, write-once capture and HTTP submission. Set ROOT to a fresh local capture folder before calling run()."""
import json
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from pathlib import Path

ROOT: Path

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def put(path, data):
    if path.exists():
        assert path.read_bytes() == data
        return
    with path.open("xb") as file:
        file.write(data)


def run(name, body):
    path = ROOT / name
    path.mkdir(exist_ok=True)
    put(path / "request.json", json.dumps(body, indent=2).encode())
    response = path / "response.json"
    if response.exists():
        return
    req = Request("https://openrouter.ai/api/v1/chat/completions", data=canonical(body),
                  headers={"Content-Type": "application/json",
                           "Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"]})
    try:
        with urlopen(req, timeout=210) as transport:
            raw = transport.read()
    except HTTPError as error:
        data = json.loads(error.read())
        print(name, "HTTP error", error.code, str(data.get("error", {}).get("message"))[:240], flush=True)
        (path / "http-error.json").write_text(json.dumps(data, indent=2))
        return
    obj = json.loads(raw)
    if not obj.get("choices"):
        (path / "api-error.json").write_bytes(raw)
        print(name, "unscored response", flush=True)
        return
    assert obj["model"] == body["model"]
    put(response, raw)
    text = obj["choices"][0]["message"].get("content") or ""
    put(path / "output.txt", text.encode())
    print(name, obj.get("provider"), obj["choices"][0]["finish_reason"], len(text),
          obj["usage"].get("cost"), flush=True)
