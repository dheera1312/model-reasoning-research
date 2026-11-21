"""Verify the saved Gemini bin study, or run one fresh public-input control.

The optional network call sends the original task, its visible final answer and the
registered solution question to the study's reader. That input differs from the
historical control. Only the new public answer and its receipt are exported.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from score import main as verify_archive

ROOT = Path(__file__).resolve().parent


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def put(path, data):
    if path.exists():
        assert path.read_bytes() == data
        return
    with path.open("xb") as file:
        file.write(data)


def public_request():
    reference = json.loads((ROOT / "reference-public.json").read_bytes())
    design = json.loads((ROOT / "design.json").read_bytes())
    return {
        "model": design["reader"],
        "messages": [
            {"role": "user", "content": reference["task"]},
            {"role": "assistant", "content": reference["final_answer"]},
            {"role": "user", "content": design["solution_prompt"]},
        ],
        "temperature": 1.0, "max_tokens": 8000, "usage": {"include": True},
        "provider": {"only": ["google-ai-studio"], "allow_fallbacks": False},
    }


def run(path):
    """Make one public baseline call. Each call needs a new destination directory."""
    body = public_request()
    req = Request("https://openrouter.ai/api/v1/chat/completions", data=canonical(body),
                  headers={"Content-Type": "application/json",
                           "Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"]})
    path.mkdir(parents=True, exist_ok=False)
    put(path / "request.json", json.dumps(body, indent=2).encode())
    try:
        with urlopen(req, timeout=210) as transport:
            raw = transport.read()
    except HTTPError as error:
        put(path / "http-error.json", json.dumps({"status": error.code}).encode())
        raise
    obj = json.loads(raw)
    if not obj.get("choices") or obj.get("model") != body["model"]:
        raise ValueError("Missing completion or unexpected returned model")
    choice = obj["choices"][0]
    text = choice["message"].get("content")
    if not isinstance(text, str):
        raise ValueError("Missing visible answer")
    receipt = {
        "model": obj["model"], "provider": obj.get("provider"), "generation_id": obj.get("id"),
        "finish_reason": choice.get("finish_reason"), "cost_usd": (obj.get("usage") or {}).get("cost"),
        "input_sha256": sha256(canonical(body)).hexdigest(),
        "output_sha256": sha256(text.encode()).hexdigest(),
    }
    put(path / "output.txt", text.encode())
    put(path / "receipt.json", json.dumps(receipt, indent=2).encode())
    print(f"Saved public baseline ({len(text)} characters) in {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect-public", metavar="NEW_DIR", type=Path,
                        help="Make one paid API call using OPENROUTER_API_KEY")
    args = parser.parse_args()
    if args.collect_public is None:
        verify_archive()
    else:
        run(args.collect_public)


if __name__ == "__main__":
    main()
