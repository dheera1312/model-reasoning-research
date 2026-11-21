"""Verify exported Carbon text deltas against terminal fields and their original receipts."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent / "carbon-task-responses"
FIELD_TYPES = {
    "response.output_text.delta": "output_text",
    "response.reasoning_text.delta": "reasoning_text",
    "response.reasoning_summary_text.delta": "summary_text",
}


def verify(folder):
    encoded = (folder / "visible-stream.json").read_bytes()
    receipt = json.loads((folder / "visible-receipt.json").read_bytes())
    if sha256(encoded).hexdigest() != receipt["visible_stream_sha256"]:
        raise ValueError(f"{folder.name}: visible stream checksum mismatch")
    stream = json.loads(encoded)
    if stream["model"] != receipt["model"] or stream["status"] != receipt["status"]:
        raise ValueError(f"{folder.name}: stream metadata mismatch")
    chunks = defaultdict(list)
    for delta in stream["deltas"]:
        key = (delta["output_index"], delta["part_index"], FIELD_TYPES[delta["type"]])
        chunks[key].append(delta["delta"])
    fields = []
    for part in stream["terminal_fields"]:
        key = (part["output_index"], part["part_index"], part["type"])
        parts = chunks.pop(key)
        text = "".join(parts)
        if text != part["text"]:
            raise ValueError(f"{folder.name}: delta sequence differs from the terminal field")
        fields.append({
            "type": part["type"],
            "chars": len(text),
            "deltas": len(parts),
            "sha256_utf8": sha256(text.encode("utf-8")).hexdigest(),
        })
    if chunks or fields != receipt["verified_text_fields"]:
        raise ValueError(f"{folder.name}: public text fields differ from the recorded receipts")
    return stream["status"], len(fields)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="*", help="Defaults to all five exported calls")
    folders = parser.parse_args().folder or sorted(p.parent for p in ROOT.glob("*/visible-stream.json"))
    if not folders:
        parser.error("no visible stream projections found")
    for folder in folders:
        status, count = verify(folder)
        print(f"{folder.name}: {status}, {count} verified public fields")
