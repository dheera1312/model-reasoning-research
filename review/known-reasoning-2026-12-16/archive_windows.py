"""Read the fixed Qwen windows offline. Both arms generate reasoning."""

import hashlib
import json
import math
from collections import Counter
from pathlib import Path


PREFIX, WIDTH = 160, 192
ARMS = ("continuation", "independent")
# Pin this archive, including requests absent from the study's own manifest.
MANIFEST_SHA = "0dd39a605dd1818a9e9cebf259460f3b252dffdf92d69c26a386b83504dc082a"
REQUESTS_SHA = "8757bc01a1b7c31d72d93a3cb7b8197ffd041a6495bfb902c16fc5df5c88566d"
FAMILIES = {"task-0": "drawer", "task-4": "aisles", "task-8": "forklift",
            "task-15": "bins", "gripper": "drawer"}


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _prompt_sha(ids):
    # Match the legacy JSON encoding, including its spaces.
    return _sha(json.dumps(ids).encode())


def _check(condition, detail):
    if not condition:
        raise ValueError(f"Qwen archive mismatch: {detail}")


def _verified(path, digest):
    data = path.read_bytes()
    _check(_sha(data) == digest, path.name)
    return data


def pairs(study: Path, qdir: Path) -> tuple[dict, list[dict]]:
    """Return metadata and one row per reference × arm, preserving source order."""
    manifest = _verified(study / "SHA256SUMS", MANIFEST_SHA)
    hashes = {name: digest for digest, name in
              (line.split(maxsplit=1) for line in manifest.decode().splitlines())}
    identity = json.loads(_verified(study / "run-identity.json", hashes["run-identity.json"]))
    for name, field in (("openstudy.py", "code"), ("PROTOCOL.md", "protocol")):
        _verified(study / name, identity[field])
    archive = json.loads(_verified(qdir / "verification.json", identity["inputs"]))
    head, tail = archive["marker_ids"]
    request_hash = hashlib.sha256()
    all_prompts, included_prompts = set(), set()
    eligible, included, families = Counter(), Counter(), Counter()
    rows = []
    for record in archive["runs"]:
        path = qdir / record["file"]
        raw = path.with_suffix(".request.json").read_bytes()
        request_hash.update(hashlib.sha256(raw).digest())
        meta = json.loads(raw)
        request = meta["request"]
        prompt = request["prompt"]
        prompt_hash = _prompt_sha(prompt)
        source = json.loads(_verified(path, record["response_sha256"]))
        _check(meta["response_sha256"] == record["response_sha256"]
               and source["prompt"] == meta["rendered_prompt"]
               and record["seed"] == request["seed"], record["file"])
        settings = source["generation_settings"]
        for key in ("temperature", "top_k", "top_p", "min_p", "seed",
                    "n_predict", "presence_penalty"):
            _check(math.isclose(settings[key], request.get(key, 0), abs_tol=1e-6),
                   f"{record['file']} {key}")
        group = record["group"]
        if group == "repeat":
            continue
        eligible[group] += 1
        all_prompts.add(prompt_hash)
        if not record["natural_complete"]:
            continue
        included[group] += 1
        included_prompts.add(prompt_hash)
        case = record["case"]
        base = case.split("-")[0]
        families[FAMILIES.get(case, FAMILIES.get(base, base))] += 1
        index = sum(included.values())
        ids = source["tokens"]
        trace, close, _ = source["content"].removeprefix("<think>").partition("</think>")
        _check(source["content"].startswith("<think>") and close
               and _sha(trace.encode()) == record["trace_sha256"]
               and ids[0] == head and ids.index(tail) == record["trace_tokens"] + 1
               and record["trace_tokens"] > PREFIX + WIDTH, record["file"])
        target = ids[PREFIX:PREFIX + WIDTH]
        for arm in ARMS:
            name = f"open/{index:02d}-{arm}.json"
            item = json.loads(_verified(study / name, hashes[name]))
            independent = arm == "independent"
            offset = PREFIX if independent else 0
            prefix = [] if independent else ids[:PREFIX]
            seed = 84700 + index * 2 + int(independent)
            sampler = {k: v for k, v in request.items() if k != "prompt"}
            sampler.update(seed=seed, n_predict=WIDTH + offset, n_probs=20,
                           post_sampling_probs=True, stream=False)
            _check(item["id"] == index and item["arm"] == arm
                   and item["refhash"] == record["response_sha256"]
                   and item["prompt_sha256"] == _prompt_sha(prompt + prefix)
                   and item["sampler"] == sampler and item["seed"] == seed, name)
            full = item["full_ids"]
            _check(item["outcome"] == "limit" and len(full) == WIDTH + offset
                   and (not independent or full[0] == head)
                   and not {tail, 151645, 151643}.intersection(full)
                   and full[offset:] == item["token_ids"]
                   and _sha(item["full_text"].encode()) == item["emitted_sha256"]
                   and item["full_text"].endswith(item["text"])
                   and item["source_token_ids"] == target and item["source"] in trace, name)
            rows.append(dict(id=f"{index:02d}", arm=arm, prompt_sha256=prompt_hash,
                             ref_ids=target.copy(), pred_ids=item["token_ids"],
                             ref_text=item["source"], pred_text=item["text"]))
        _check(rows[-1]["ref_text"] == rows[-2]["ref_text"], record["file"])
    _check(request_hash.hexdigest() == REQUESTS_SHA, "request archive")
    _check(len(rows) == 50 and len(list((study / "open").glob("*.json"))) == 50,
           "expected exactly 25 paired references")
    total, selected = sum(eligible.values()), sum(included.values())
    metadata = {
        "model": identity["model"], "model_sha256": identity["digest"],
        "manifest_sha256": MANIFEST_SHA, "verification_sha256": identity["inputs"],
        "request_digests_sha256": REQUESTS_SHA,
        "total_records": len(archive["runs"]), "excluded_repeats": len(archive["runs"]) - total,
        "nonrepeat_records": total, "excluded_incomplete": total - selected,
        "paired_references": selected, "arm_rows": len(rows),
        "nonrepeat_distinct_prompts": len(all_prompts), "distinct_prompts": len(included_prompts),
        "nonrepeat_by_group": dict(eligible), "included_by_group": dict(included),
        "families": dict(families), "prefix_tokens_including_opener": PREFIX,
        "window_tokens": WIDTH, "different_seeds_between_arms": True,
        "both_arms_generate_reasoning": True,
    }
    return metadata, rows
