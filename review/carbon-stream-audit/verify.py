"""Offline verification of captured OpenRouter SSE bodies. Does not call a model."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from sdk_check import inspect

DIR = Path(__file__).resolve().parent


def digest(value):
    return sha256(value.encode("utf-8")).hexdigest()


def events(raw):
    # SSE frames use blank lines; preserve payload text, including embedded Unicode.
    chunks = []
    done = False
    for frame in re.split(r"\r?\n\r?\n", raw.decode("utf-8")):
        values = [
            line[5:].removeprefix(" ")
            for line in frame.split("\n")
            if line.startswith("data:")
        ]
        if not values:
            continue
        data = "\n".join(values)
        if done:
            raise ValueError("Data after end of stream")
        if data == "[DONE]":
            done = True
        else:
            item = json.loads(data)
            if item.get("error") or item.get("type") in ("error", "response.failed"):
                raise ValueError("Error event in model response")
            chunks.append(item)
    return chunks, done


def inventory(value, keys, prefix=""):
    if isinstance(value, dict):
        for key, child in value.items():
            path = prefix + "." + key if prefix else key
            keys.add(path)
            inventory(child, keys, path)
    elif isinstance(value, list):
        for item in value:
            inventory(item, keys, prefix + "[]")


def chat(folder, chunks, done):
    assert done and set(c["model"] for c in chunks) == {"google/gemini-4-carbon"}
    fields = defaultdict(list)
    kinds = Counter()
    timeline = defaultdict(list)
    for n, c in enumerate(chunks):
        for choice in c["choices"]:
            assert choice["index"] == 0
            d = choice["delta"]
            for key in ("content", "reasoning", "reasoning_content"):
                if d.get(key):
                    fields[key].append(d[key])
                    timeline[key].append(n)
            for part in d.get("reasoning_details", []) or []:
                kind = part["type"]
                kinds[kind] += 1
                if kind == "reasoning.text":
                    fields["typed"].append(part["text"])
                    timeline["typed"].append(n)
    sdk = inspect(folder / "response.sse")
    assert sdk["decoded_chunks"] == len(chunks)
    for name, sdk_name in [
        ("reasoning", "reasoning_alias"),
        ("typed", "typed_text"),
        ("content", "content"),
    ]:
        assert digest("".join(fields[name])) == sdk[sdk_name]["sha256_utf8"]
    provider_text = "".join(fields["typed"])
    pair = json.loads("".join(fields["content"]))
    for key in ("scratchpad", "answer"):
        assert digest(pair[key]) == sdk["structured_pair"][key]["sha256_utf8"]
    # The trailing usage chunk can repeat the same finish reason.
    assert set(sdk["finish_reasons"]) == {"stop"}
    (folder / "reconstructed.json").write_text(
        json.dumps(
            {
                "provider_reasoning_text": provider_text,
                "scratchpad": pair["scratchpad"],
                "answer": pair["answer"],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    return {
        "sdk_check": sdk,
        "typed_delta_counts": dict(kinds),
        "field_event_range": {k: [min(v), max(v)] for k, v in timeline.items()},
        "provider_text_chars": len(provider_text),
        "alias_matches_typed": "".join(fields["reasoning"]) == provider_text,
        "reasoning_tokens": sdk["usage"]
        .get("completion_tokens_details", {})
        .get("reasoning_tokens"),
        "cost": sdk["usage"].get("cost"),
    }


def responses(folder, chunks):
    counts = Counter(c["type"] for c in chunks)
    final = next(c["response"] for c in chunks if c["type"] == "response.completed")
    assert final["status"] == "completed" and final["model"] == "google/gemini-4-carbon"
    included = []
    for item in final["output"]:
        for part in (item.get("summary") or []) + (item.get("content") or []):
            if isinstance(part.get("text"), str):
                included.append(
                    {
                        "item_type": item["type"],
                        "part_type": part["type"],
                        "text": part["text"],
                    }
                )
    delta_kinds = {k for k in counts if k.endswith(".delta")}
    comparisons = {}
    for k in sorted(delta_kinds):
        parts = [c.get("delta") for c in chunks if c["type"] == k]
        if all(isinstance(v, str) for v in parts):
            text = "".join(parts)
            matches = [i["part_type"] for i in included if i["text"] == text]
            comparisons[k] = {
                "chars": len(text),
                "sha256": digest(text),
                "matches_final": matches,
            }
    usage = final.get("usage") or {}
    (folder / "reconstructed.json").write_text(
        json.dumps(included, ensure_ascii=False, indent=2) + "\n"
    )
    return {
        "event_types": dict(counts),
        "deltas": comparisons,
        "output_item_types": [i["type"] for i in final["output"]],
        "final_fields": [[i["part_type"], len(i["text"])] for i in included],
        "reasoning_tokens": (usage.get("output_tokens_details") or {}).get(
            "reasoning_tokens"
        ),
        "usage": usage,
        "response_id": final.get("id"),
        "cost": usage.get("cost"),
    }


def verify(folder):
    raw = (folder / "response.sse").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == json.loads((folder / "receipt.json").read_bytes())["body_sha256"]
    )
    chunks, done = events(raw)
    keys = set()
    for c in chunks:
        inventory(c, keys)
    result = (
        responses(folder, chunks)
        if folder.name == "router-responses"
        else chat(folder, chunks, done)
    )
    result.update(events=len(chunks), wire_paths=sorted(keys), done_marker=done)
    (folder / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(
        folder.name,
        {
            k: result.get(k)
            for k in (
                "events",
                "provider_text_chars",
                "final_fields",
                "reasoning_tokens",
                "cost",
            )
        },
    )


if __name__ == "__main__":
    for name in sys.argv[1:]:
        verify(DIR / name)
