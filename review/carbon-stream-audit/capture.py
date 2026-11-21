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


DIR = Path(__file__).resolve().parent
ROOT = DIR.parents[1]
def settings(case):
    payload = json.loads((DIR / case / "request.json").read_bytes())
    if case.startswith("router-"):
        suffix = "responses" if case == "router-responses" else "chat/completions"
        return ("https://openrouter.ai/api/v1/" + suffix, payload,
                {"Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"]})
    return ("https://generativelanguage.googleapis.com/v1beta/interactions", payload,
            {"x-goog-api-key": os.environ["GOOGLE_API_KEY"], "Api-Revision": "2026-05-20"})


def capture(case, output_root):
    url, payload, auth = settings(case)
    folder = output_root / case
    folder.mkdir(parents=True, exist_ok=False)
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
    cli.add_argument("--out", type=Path, default=ROOT / "raw-captures" / "carbon-stream-audit")
    args = cli.parse_args()
    sys.exit(capture(args.case, args.out))
