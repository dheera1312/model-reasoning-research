"""Verify saved bin response streams offline, including output-limit stops."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def verify(folder):
    request = json.loads((folder / "request.json").read_bytes())
    receipt = json.loads((folder / "receipt.json").read_bytes())
    raw = (folder / "response.sse").read_bytes()
    assert receipt["status"] == 200 and receipt["encoding"] == "identity"
    assert len(raw) == receipt["body_bytes"]
    assert sha256(raw).hexdigest() == receipt["body_sha256"]
    data = [line[5:].lstrip() for line in raw.splitlines() if line.startswith(b"data:")]
    assert data.pop() == b"[DONE]"
    events = [json.loads(line) for line in data]
    final = events[-1]["response"]
    assert events[-1]["type"] in ("response.completed", "response.incomplete")
    assert final["model"] == request["model"]
    assert events[0]["response"]["id"] == final["id"]
    items = [e["item"] for e in events if e["type"] == "response.output_item.done"]
    assert items == final["output"]

    deltas = defaultdict(list)
    for event in events:
        if event["type"].endswith(".delta"):
            kind = event["type"].split(".")[1]
            index = event.get("summary_index", event.get("content_index", 0))
            deltas[(event["output_index"], kind, index)].append(event["delta"])

    parts = []
    encrypted_lengths = []
    for position, item in enumerate(items):
        if item.get("encrypted_content"):
            encrypted_lengths.append(len(item["encrypted_content"]))
        for key in ("summary", "content"):
            for index, part in enumerate(item.get(key) or []):
                kind = part["type"]
                delta_kind = "reasoning_summary_text" if kind == "summary_text" else kind
                pieces = deltas.pop((position, delta_kind, index))
                assert "".join(pieces) == part["text"]
                parts.append({
                    "type": kind,
                    "deltas": len(pieces),
                    "chars": len(part["text"]),
                    "sha256_utf8": sha256(part["text"].encode()).hexdigest(),
                })
    assert not deltas
    return {
        "generation_id": final["id"],
        "model": final["model"],
        "status": final["status"],
        "incomplete_details": final.get("incomplete_details"),
        "event_types": dict(Counter(event["type"] for event in events)),
        "verified_text_fields": parts,
        "opaque_field_lengths": encrypted_lengths,
        "reasoning_tokens": final["usage"]["output_tokens_details"]["reasoning_tokens"],
        "cost_usd": final["usage"]["cost"],
    }


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folders", type=Path, nargs="+", help="Local capture directories with original SSE bodies")
    for folder in cli.parse_args().folders:
        result = verify(folder)
        (folder / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
        print(folder.name, result["status"], result["verified_text_fields"])
