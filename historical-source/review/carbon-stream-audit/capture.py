"""Capture an HTTP SSE response body before JSON parsing. Running this script calls a paid API."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request

from dotenv import load_dotenv

DIR = Path(__file__).resolve().parent
ROOT = DIR.parents[1]
BASE = ROOT / "logs/insolve-gemini-4-carbon-2026-11-19/task-15.request.json"


def settings(case):
    original = json.loads(BASE.read_bytes())
    if case.startswith("router"):
        for name in (".env", "key.env"):
            load_dotenv(ROOT / name)
        auth = {"Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"]}
        if case == "router-responses":
            task = original["messages"][0]["content"].split("\n\n", 1)[1]
            payload = {
                "model": original["model"],
                "input": task,
                "stream": True,
                "reasoning": {"effort": "medium", "summary": "detailed"},
                "temperature": 0,
                "max_output_tokens": 4000,
                "provider": original["provider"],
            }
            return ("https://openrouter.ai/api/v1/responses", payload, auth)
        original.update(
            stream=True,
            stream_options={"include_usage": True},
            reasoning={"effort": "medium", "exclude": case == "router-exclude"},
        )
        return ("https://openrouter.ai/api/v1/chat/completions", original, auth)
    sys.path.insert(0, str(ROOT))
    from cot_harvest.native import _api_key

    original_task = original["messages"][0]["content"].split("\n\n", 1)[1]
    payload = {
        "model": "gemini-4-carbon",
        "input": original_task,
        "stream": True,
        "store": False,
        "generation_config": {"thinking_summaries": "auto", "max_output_tokens": 8000},
    }
    return (
        "https://generativelanguage.googleapis.com/v1beta/interactions",
        payload,
        {"x-goog-api-key": _api_key(), "Api-Revision": "2026-05-20"},
    )


def capture(case):
    url, payload, auth = settings(case)
    folder = DIR / case
    folder.mkdir(exist_ok=False)
    body = json.dumps(payload, ensure_ascii=False).encode()
    (folder / "request.json").write_bytes(body)
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            **auth,
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
            "Accept-Encoding": "identity",
        },
    )
    metadata = {"endpoint": url, "started": datetime.now(timezone.utc).isoformat()}
    try:
        response = urllib.request.urlopen(req, timeout=300)
    except urllib.error.HTTPError as error:
        data = error.read()
        try:
            msg = json.loads(data)["error"]
            print(case, error.code, str(msg.get("message", ""))[:240], flush=True)
        except (ValueError, TypeError, KeyError):
            print(case, error.code, flush=True)
        (folder / "http-error.json").write_text(
            json.dumps({"status": error.code}, indent=2)
        )
        return 1
    with response, (folder / "response.sse").open("xb", buffering=0) as out:
        metadata.update(
            status=response.status,
            media_type=response.headers.get_content_type(),
            encoding=response.headers.get("Content-Encoding", "identity"),
        )
        if (
            metadata["media_type"] != "text/event-stream"
            or metadata["encoding"] != "identity"
        ):
            raise RuntimeError("Expected identity-encoded event stream")
        digest = hashlib.sha256()
        while chunk := response.read1(32768):
            out.write(chunk)
            digest.update(chunk)
    metadata.update(
        body_sha256=digest.hexdigest(),
        body_bytes=(folder / "response.sse").stat().st_size,
        finished=datetime.now(timezone.utc).isoformat(),
    )
    (folder / "receipt.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(case, metadata["body_bytes"], "received", flush=True)
    return 0


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "case",
        choices=[
            "router-include",
            "router-exclude",
            "router-responses",
            "google-native",
        ],
    )
    sys.exit(capture(cli.parse_args().case))
