"""Audit immutable sampler responses using the upstream Hugging Face tokenizer."""

import argparse
from collections import deque
import hashlib
import itertools
import json
from pathlib import Path
import re
from tokenizers import Tokenizer
from collect import ROOT, save

TOKENIZER_SHA = "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4"


def oracle(family, variant):
    if family == "bins":
        distances = (7,) * 3 + (3,) * 5
        return min(
            sum(leg * 2 for leg in route[:-1]) + route[-1] * (1 + variant)
            for route in set(itertools.permutations(distances))
        )
    if family == "aisles":
        arrival = (20 if variant == 0 else 0) + 6
        return sum(arrival + 8 * n <= 90 for n in range(1, 12))
    if family == "chargers":
        stations = [0] * (2 - variant)
        for _ in range(5):
            stations[stations.index(min(stations))] += 12
        return max(stations)
    if family != "gripper":
        raise ValueError(family)
    queue = deque([(("held", bool(variant)), 0)])
    seen = set()
    while queue:
        state, n = queue.popleft()
        if state in seen:
            continue
        seen.add(state)
        mug, opened = state
        if mug == "inside":
            return n
        if mug == "held":
            queue.append((("worktop", opened), n + 1))
            if opened:
                queue.append((("inside", True), n + 1))
        if mug == "worktop":
            queue.append((("held", opened), n + 1))
            if not opened:
                queue.append((("worktop", True), n + 1))
    raise ValueError("Unreachable goal")


def fingerprint(text):
    return hashlib.sha256(text.encode()).hexdigest()


def check(path, tk, expected):
    raw = path.read_bytes()
    d = json.loads(raw)
    meta = json.loads(path.with_suffix(".request.json").read_bytes())
    if hashlib.sha256(raw).hexdigest() != meta["response_sha256"]:
        raise ValueError("Response checksum changed: " + str(path))
    ids, content = d["tokens"], d["content"]
    req = meta["request"]
    open_id, close_id = tk.token_to_id("<think>"), tk.token_to_id("</think>")
    assert (
        "<think>" not in meta["rendered_prompt"]
        and "</think>" not in meta["rendered_prompt"]
    )
    assert (
        tk.encode(meta["rendered_prompt"], add_special_tokens=False).ids
        == req["prompt"]
    )
    assert req["return_tokens"] and d["generation_settings"]["seed"] == req["seed"]
    assert d["truncated"] is False

    def decode(seq):
        return tk.decode(seq, skip_special_tokens=False)

    assert decode(ids) == content, ("Independent decode mismatch", path)
    assert ids[0] == open_id and ids.count(open_id) == 1
    assert ids.count(close_id) <= 1
    stop = d["stop_type"]
    split = ids.index(close_id) if close_id in ids else len(ids)
    body = ids[1:split]
    trace = decode(body)
    final = decode(ids[split + 1 :]) if split < len(ids) else ""
    assert content == "<think>" + trace + (
        "</think>" + final if split < len(ids) else ""
    )
    end_ids = {tk.token_to_id("<|im_end|>"), tk.token_to_id("<|endoftext|>")}
    includes_eos = stop == "eos" and ids[-1] in end_ids
    answer_ids = ids[split + 1 : -1] if includes_eos else ids[split + 1 :]
    answer = decode(answer_ids).strip()
    complete = stop == "eos" and split < len(ids) and bool(body) and bool(answer)
    is_integer = bool(re.fullmatch(r"[+-]?\d+", answer))
    boxed = re.search(
        r"\\boxed\{\s*([+-]?\d+)\s*\}\s*(?:\$+|\\\]|\\\)|[.*\s])*\Z", answer
    )
    conclusion = int(answer) if is_integer else int(boxed.group(1)) if boxed else None
    result = {
        "file": str(path.relative_to(ROOT)),
        "seed": req["seed"],
        "stop": stop,
        "natural_complete": complete,
        "has_closing_marker": split < len(ids),
        "sampled_eos_id": ids[-1] if includes_eos else None,
        "closed_index": split if split < len(ids) else None,
        "trace_tokens": len(body),
        "emitted_ids": len(ids),
        "trace_bytes": len(trace.encode()),
        "decoded_matches_response": True,
        "retokenization_matches_sampled_span": tk.encode(
            trace, add_special_tokens=False
        ).ids
        == body,
        "response_sha256": meta["response_sha256"],
        "trace_sha256": fingerprint(trace),
        "duration_seconds": round(d["timings"]["predicted_ms"] / 1000, 3),
    }
    if expected is not None:
        result.update(
            expected=expected,
            conclusion=conclusion,
            conclusion_correct=complete and conclusion == expected,
            final_integer=int(answer) if is_integer else None,
            correct=complete and is_integer and int(answer) == expected,
        )
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("tokenizer")
    args = parser.parse_args()
    source = Path(args.tokenizer)
    if hashlib.sha256(source.read_bytes()).hexdigest() != TOKENIZER_SHA:
        raise ValueError("Wrong tokenizer")
    tk = Tokenizer.from_file(str(source))
    manifest = json.loads((ROOT / "protocol.json").read_bytes())
    outcomes = {}
    for case in manifest["cases"]:
        family, variant = case["family"], case["variant"]
        label = f"{family}-{variant}"
        outcomes[label] = oracle(family, variant)
        assert case["expected"] == outcomes[label]
    rows = []
    for directory in [
        "captures",
        "originals",
        "penalty",
        "concise",
        "extended",
        "repeat",
    ]:
        for path in sorted((ROOT / directory).glob("*.request.json")):
            raw = Path(str(path).removesuffix(".request.json") + ".json")
            case = raw.stem.split("-", 1)[1]
            expected = outcomes.get(case)
            row = check(raw, tk, expected)
            rows.append(dict(row, case=case, group=directory))
    # One-token negative control with the same ID count and valid delimiters.
    negative = None
    for row in rows:
        if row["natural_complete"]:
            record = json.loads((ROOT / row["file"]).read_bytes())
            changed = record["tokens"].copy()
            ix = 2
            changed[ix] = (
                tk.encode(" robot", add_special_tokens=False).ids[0]
                if changed[ix] != tk.encode(" robot", add_special_tokens=False).ids[0]
                else tk.encode(" table", add_special_tokens=False).ids[0]
            )
            negative = {
                "file": row["file"],
                "index": ix,
                "same_count": len(changed) == len(record["tokens"]),
                "detected": tk.decode(changed, skip_special_tokens=False)
                != record["content"],
            }
            assert negative["detected"]
            break
    save(
        ROOT / "verification.json",
        json.dumps(
            {
                "tokenizer_sha256": TOKENIZER_SHA,
                "marker_ids": [tk.token_to_id("<think>"), tk.token_to_id("</think>")],
                "negative_control": negative,
                "oracles": outcomes,
                "runs": rows,
            },
            indent=1,
        ).encode(),
    )
    for name in ("captures", "originals", "penalty", "concise", "extended", "repeat"):
        rs = [r for r in rows if r["group"] == name]
        print(
            name,
            len(rs),
            "verified",
            sum(r["natural_complete"] for r in rs),
            "complete",
            sum(r.get("correct", False) for r in rs),
            "strict numeric passes",
        )


if __name__ == "__main__":
    main()
