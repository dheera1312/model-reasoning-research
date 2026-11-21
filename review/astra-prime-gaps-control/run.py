"""Run the registered blind control. Donor and samples use the paid Responses API."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import sys
from urllib.request import Request, urlopen
from urllib.error import HTTPError



ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1]
BUYER = ROOT / "buyer"
RUNS = ROOT / "runs"
MODEL = "openai/gpt-6-astra"
URL = "https://openrouter.ai/api/v1/responses"


def save(path, value):
    with path.open("x") as f:
        json.dump(value, f, indent=2, ensure_ascii=False)
        f.write("\n")


def query(label, inputs, cap, effort="medium"):
    from run_workspace import safe_label
    safe_label(label)
    folder = RUNS / label
    folder.mkdir(exist_ok=False)
    body = {
        "model": MODEL, "input": inputs, "store": False, "max_output_tokens": cap,
        "reasoning": {"effort": effort}, "include": ["reasoning.encrypted_content"],
        "provider": {"only": ["openai"], "allow_fallbacks": False,
                     "max_price": {"prompt": 10, "completion": 50}},
    }
    save(folder / "request.json", body)
    request = Request(URL, data=json.dumps(body).encode(), headers={
        "Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"],
        "Content-Type": "application/json", "Accept-Encoding": "identity",
    })
    try:
        with urlopen(request, timeout=240) as response:
            data = response.read()
    except HTTPError as err:
        (folder / "http-error.json").write_bytes(err.read())
        raise
    (folder / "response.json").write_bytes(data)
    obj = json.loads(data)
    if obj.get("error") or obj.get("status") != "completed":
        raise RuntimeError(f"{label} status {obj.get('status')}, see saved response")
    assert obj["model"] == MODEL
    return obj


def visible_answer(response):
    return "\n".join(p["text"] for item in response["output"] if item["type"] == "message"
                     for p in item["content"] if p["type"] == "output_text")


def main(mode):
    RUNS.mkdir(exist_ok=True)
    if mode == "donor":
        prompt = (BUYER / "research-question.txt").read_text() + "\n\n" + (BUYER / "proof.txt").read_text()
        inputs = [{"role": "user", "content": prompt}]
        result = query("donor", inputs, 3500)
        answer = visible_answer(result)
        assert answer
        (BUYER / "donor-answer.txt").write_text(answer + "\n")
        print("Donor captured", result["usage"]["cost"])
        return
    inputs = [{"role": "user", "content": (BUYER / "discovery-question.txt").read_text()}]
    if mode == "discovery":
        result = query("discovery", inputs, 7500, "high")
        answer = visible_answer(result)
        assert answer
        (BUYER / "discovery-answer.txt").write_text(answer + "\n")
        print("Discovery donor captured", result["usage"]["cost"])
        return
    if mode != "samples":
        raise ValueError("Use donor, discovery or samples")
    key = (ROOT / "reference" / "key.json").read_bytes()
    assert sha256(key).hexdigest() == (ROOT / "reference" / "key.sha256").read_text().split()[0]
    donor = json.loads((RUNS / "discovery" / "response.json").read_bytes())
    blocks = [o for o in donor["output"] if o["type"] == "reasoning"]
    assert blocks and all(o.get("encrypted_content") and not o.get("summary") and not o.get("content") for o in blocks)
    tail = [
        {"role": "assistant", "content": visible_answer(donor)},
        {"role": "user", "content": "Below is the full text of the published proof.\n\n" +
         (BUYER / "proof.txt").read_text() + "\n\n" + (BUYER / "follow-up.txt").read_text()},
    ]
    labels = [secrets.token_hex(5) for _ in range(4)]
    assignments = dict(zip(labels, ["buyer", "replay", "buyer", "replay"]))
    save(RUNS / "assignments.json", assignments)
    blind = ROOT / "blind"
    blind.mkdir(exist_ok=False)

    def sample(label):
        previous = blocks if assignments[label] == "replay" else []
        result = query(label, inputs + previous + tail, 3500)
        answer = visible_answer(result)
        assert answer
        (blind / (label + ".txt")).write_text(answer)
        return label, result["usage"]["cost"]

    with ThreadPoolExecutor(max_workers=4) as pool:
        for label, cost in pool.map(sample, labels):
            print(label, cost, flush=True)


if __name__ == "__main__":
    from pathlib import Path as _Path
    import sys as _sys
    _sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "astra-sample"))
    from run_workspace import ensure_isolated
    ensure_isolated(__file__)
    main(sys.argv[1])
