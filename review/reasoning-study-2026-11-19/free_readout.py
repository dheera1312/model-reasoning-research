"""Exploratory unrestricted readout following a failed forced-choice own-span control."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import re
from collect import ROOT, api, check_weights, decoded, save


def trial(target, donor, kind, directory):
    source = ROOT / target["file"]
    meta = json.loads(source.with_suffix(".request.json").read_bytes())
    donor_raw = json.loads((ROOT / donor["file"]).read_bytes())
    work = donor_raw["tokens"][: donor["closed_index"] + 1]
    synthetic = None
    if kind in {"empty", "opposite-number-only"}:
        synthetic = (
            "<think>\n\n</think>"
            if kind == "empty"
            else "<think>\nThe answer is " + str(donor["expected"]) + ".\n</think>"
        )
        work = decoded(
            "tokenize",
            {"content": synthetic, "add_special": False, "parse_special": True},
        )["tokens"]
    prefix = meta["request"]["prompt"] + work
    payload = dict(meta["request"], prompt=prefix, n_predict=1100, seed=7331)
    assert len(prefix) + 1100 <= 8192 and "grammar" not in payload
    dest = directory / (source.stem + "-" + kind + ".json")
    if not dest.exists():
        save(dest, api("completion", payload))
    body = dest.read_bytes()
    out = json.loads(body)
    answer = (
        out["content"].removesuffix("<|im_end|>").removesuffix("<|endoftext|>").strip()
    )
    bare = re.fullmatch(r"[+-]?\d+", answer)
    boxed = re.search(
        r"\\boxed\{\s*([+-]?\d+)\s*\}\s*(?:\$+|\\\]|\\\)|[.*\s])*\Z", answer
    )
    value = int(answer) if bare else int(boxed.group(1)) if boxed else None
    return {
        "target": target["file"],
        "donor": donor["file"],
        "kind": kind,
        "synthetic_prefix": synthetic,
        "file": str(dest.relative_to(ROOT)),
        "target_expected": target["expected"],
        "donor_expected": donor["expected"],
        "terminal_integer": value,
        "stop": out["stop_type"],
        "emitted_ids": len(out["tokens"]),
        "sha256": hashlib.sha256(body).hexdigest(),
        "prefix_ids_sha256": hashlib.sha256(
            json.dumps(prefix, separators=(",", ":")).encode()
        ).hexdigest(),
    }


def main():
    check_weights(decoded("props"))
    directory = ROOT / "free-readout"
    directory.mkdir(exist_ok=True)
    rows = {
        r["case"]: r
        for r in json.loads((ROOT / "verification.json").read_bytes())["runs"]
        if r["group"] == "concise" and r["seed"] == 19 and r.get("conclusion_correct")
    }
    jobs = []
    for family in ("aisles", "gripper"):
        pair = [rows[family + "-" + str(v)] for v in (0, 1)]
        for i, target in enumerate(pair):
            jobs.extend(
                [
                    (target, target, "own", directory),
                    (target, pair[1 - i], "swapped", directory),
                    (target, target, "empty", directory),
                    (target, pair[1 - i], "opposite-number-only", directory),
                ]
            )
    protocol = {
        "reason": "The restricted readout failed to reproduce the original numbers on its own context for some targets.",
        "design": "Four fixed targets in the same two matched families, each with its own trace or the opposite trace. No grammar, extra answer cue, or prefilled answer. Identical new random seed in each condition. Preserve every response.",
        "follow_up": "After the four full-span swaps, compare an empty span and a synthetic span containing only the opposite conclusion at the same four targets.",
        "seed": 7331,
        "max_new_tokens": 1100,
        "score": "EOS plus a bare integer or explicit terminal boxed integer. Other terminal formats remain unscored.",
    }
    save(ROOT / "free-readout-protocol.json", json.dumps(protocol, indent=2).encode())
    previous = ROOT / "free-readout.json"
    report = json.loads(previous.read_bytes()) if previous.exists() else []
    done = {(r["target"], r["kind"]) for r in report}
    jobs = [j for j in jobs if (j[0]["file"], j[2]) not in done]
    with ThreadPoolExecutor(max_workers=8) as pool:
        for f in as_completed([pool.submit(trial, *j) for j in jobs]):
            report.append(f.result())
            save(
                ROOT / "free-readout.json",
                json.dumps(
                    sorted(report, key=lambda r: (r["target"], r["kind"])), indent=1
                ).encode(),
            )
    print(len(report), "unrestricted continuations recorded", flush=True)


if __name__ == "__main__":
    main()
