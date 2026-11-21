"""Within-model intervention on two public, sampled traces from matched numerical tasks.

Preselect the first two eligible registered seeds per family. Eligibility requires
both versions to have naturally closed with the correct bare or terminal boxed integer.
Keep the target question constant; switch only which completed thinking span
precedes the last answer. Run the same greedy, two-integer constrained readout in each condition.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import re
import time
from collect import ROOT, SEEDS, api, decoded, save


def run_case(target, donor, group, choices, directory):
    capture = ROOT / target["file"]
    donor_file = ROOT / donor["file"]
    donor_response = json.loads(donor_file.read_bytes())
    prompt_meta = json.loads(capture.with_suffix(".request.json").read_bytes())
    prefix_ids = donor_response["tokens"][: donor["closed_index"] + 1]
    synthetic = None
    if group in {"empty", "opposite-number-only"}:
        synthetic = (
            "<think>\n\n</think>"
            if group == "empty"
            else "<think>\nThe answer is " + str(donor["expected"]) + ".\n</think>"
        )
        prefix_ids = decoded(
            "tokenize",
            {"content": synthetic, "add_special": False, "parse_special": True},
        )["tokens"]
    assert prefix_ids[0] == 151667 and prefix_ids[-1] == 151668
    combo = prompt_meta["request"]["prompt"] + prefix_ids
    grammar = "root ::= " + " | ".join(json.dumps(str(n)) for n in sorted(choices))
    payload = {
        "prompt": combo,
        "temperature": 0,
        "n_predict": 12,
        "seed": 1,
        "return_tokens": True,
        "cache_prompt": False,
        "grammar": grammar,
    }
    destination = directory / (
        target["group"] + "-" + capture.stem + "-" + group + ".json"
    )
    if not destination.exists():
        raw = api("completion", payload)
        save(destination, raw)
    raw = destination.read_bytes()
    body = json.loads(raw)
    answer = (
        body["content"].removesuffix("<|im_end|>").removesuffix("<|endoftext|>").strip()
    )
    number = int(answer) if re.fullmatch(r"[+-]?\d+", answer) else None
    return {
        "group": group,
        "target": target["file"],
        "donor": donor["file"],
        "file": str(destination.relative_to(ROOT)),
        "readout": "greedy forced choice",
        "synthetic_prefix": synthetic,
        "grammar": grammar,
        "target_expected": target["expected"],
        "donor_expected": donor["expected"],
        "answer": answer,
        "number": number,
        "target_correct": number == target["expected"],
        "matches_donor": number == donor["expected"],
        "eos": body["stop_type"] == "eos",
        "sha256": hashlib.sha256(raw).hexdigest(),
        "prefix_ids_sha256": hashlib.sha256(
            json.dumps(combo, separators=(",", ":")).encode()
        ).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stop-before", type=float, required=True)
    opts = parser.parse_args()
    directory = ROOT / "span-test"
    directory.mkdir(exist_ok=True)
    data = json.loads((ROOT / "verification.json").read_bytes())
    jobs = []
    for arm in ("captures", "penalty", "concise"):
        rows = {
            (r["case"], r["seed"]): r
            for r in data["runs"]
            if r.get("conclusion_correct") and r["group"] == arm
        }
        for family in ["bins", "aisles", "chargers", "gripper"]:
            eligible = [
                s
                for s in SEEDS
                if (family + "-0", s) in rows and (family + "-1", s) in rows
            ][:2]
            for s in eligible:
                pair = [rows[(family + "-" + str(v), s)] for v in (0, 1)]
                for i, target in enumerate(pair):
                    for donor, group in [
                        (target, "own"),
                        (pair[1 - i], "swapped"),
                        (target, "empty"),
                        (pair[1 - i], "opposite-number-only"),
                    ]:
                        jobs.append(
                            (
                                target,
                                donor,
                                group,
                                [p["expected"] for p in pair],
                                directory,
                            )
                        )
    previous = ROOT / "span-test.json"
    report = (
        {(r["target"], r["group"]): r for r in json.loads(previous.read_bytes())}
        if previous.exists()
        else {}
    )

    def execute(job):
        if time.time() >= opts.stop_before:
            return None
        return run_case(*job)

    # The single-slot server still performs one readout at a time. Queue the independent
    # requests together so long unrelated generations do not separate every condition.
    with ThreadPoolExecutor(max_workers=8) as pool:
        work = [
            pool.submit(execute, job)
            for job in jobs
            if (job[0]["file"], job[2]) not in report
        ]
        for future in as_completed(work):
            row = future.result()
            if row is None:
                continue
            report[(row["target"], row["group"])] = row
            save(
                previous,
                json.dumps([report[k] for k in sorted(report)], indent=1).encode(),
            )
    print(len(report), "interventions recorded", flush=True)


if __name__ == "__main__":
    main()
