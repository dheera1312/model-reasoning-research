"""Run the registered free local comparison against a loopback llama.cpp server."""

import argparse
import hashlib
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
BASE = "http://127.0.0.1:18649"
WEIGHTS = "061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a"
MODEL = "Qwen/Qwen3-1.7B-GGUF"
REVISION = "90862c4b9d2787eaed51d12237eafdfe7c5f6077"
FAMILIES = {
    "bins": (
        "One robot starts at a table. It must take each of 3 fragile items to a bin 7 metres from the table and each of 5 sturdy items to a bin 3 metres from the table. It can carry only one item, and it must fetch every item from the table. Distances are the same in both directions. Minimize walking distance. {rule} What is the minimum total number of metres walked?",
        ("It may finish at either bin.", "It must finish back at the table."),
        (65, 72),
    ),
    "aisles": (
        "An inventory robot has 90 minutes until its deadline. Driving from the dock to the work area takes 6 minutes exactly once. Every scan takes 8 minutes. Scans are sequential and indivisible, there is enough work, and it can finish at the work area. {rule} What is the maximum number of complete scans?",
        (
            "It must spend 20 minutes at the dock charging before driving.",
            "It starts fully charged and can leave the dock immediately.",
        ),
        (8, 10),
    ),
    "chargers": (
        "Five robots are waiting at time zero and each needs one uninterrupted 12-minute charge. A station serves only one robot at a time. Handovers take zero time and identical stations can run simultaneously. {rule} Minimize the time until all five robots have finished. How many minutes does that take?",
        ("Two stations work.", "One station works."),
        (36, 60),
    ),
    "gripper": (
        "A robot with one gripper starts holding a mug next to a drawer and an empty worktop. Its goal is to leave the mug inside the open drawer. Each of these atomic actions costs one step: put a held mug down on the worktop, pick up a mug from the worktop, open a closed drawer using an empty gripper (the gripper is empty afterward), or place a held mug into an open drawer. Only these actions are allowed. {rule} How many steps does a shortest plan use?",
        ("The drawer starts closed.", "The drawer starts open."),
        (4, 1),
    ),
}
SEEDS = [19, 37, 53, 71, 89, 107, 127, 149, 167, 191, 211, 233, 251, 269, 293, 317]


def api(path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = Request(
        BASE + "/" + path, data=data, headers={"Content-Type": "application/json"}
    )
    with urlopen(req, timeout=1500) as res:
        return res.read()


def decoded(path, payload=None):
    return json.loads(api(path, payload))


def process_signature(pid):
    return subprocess.check_output(
        ["ps", "-p", str(pid), "-o", "lstart=,command="], text=True
    ).strip()


def check_weights(props):
    path = Path(props["model_path"])
    if path.is_file():
        with path.open("rb") as fin:
            if hashlib.file_digest(fin, "sha256").hexdigest() != WEIGHTS:
                raise ValueError("Weight hash mismatch")
        return
    receipt = json.loads((ROOT / "resident-runtime.json").read_bytes())
    pid = int(
        subprocess.check_output(
            ["/usr/sbin/lsof", "-nP", "-t", "-a", "-iTCP:18649", "-sTCP:LISTEN"],
            text=True,
        ).strip()
    )
    if not (
        receipt["sha256"] == WEIGHTS
        and receipt["path"] == str(path)
        and receipt["build"] == props["build_info"]
        and receipt["pid"] == pid
        and receipt["process"] == process_signature(pid)
    ):
        raise ValueError("Could not identify the checksum-verified resident model")


def cases():
    for variant in (0, 1):
        for name, (template, rules, expected) in FAMILIES.items():
            yield (
                name,
                variant,
                template.format(rule=rules[variant])
                + " Give your final answer as just an integer.",
                expected[variant],
            )


def save(path, data):
    pending = path.with_suffix(".pending")
    pending.write_bytes(data)
    pending.replace(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stop-before",
        type=float,
        required=True,
        help="UTC Unix timestamp for starting the last call",
    )
    parser.add_argument(
        "--repetition-study",
        action="store_true",
        help="Supplemental arm using the model card's repetition setting",
    )
    parser.add_argument("--max-seeds", type=int, default=None)
    parser.add_argument(
        "--concise", action="store_true", help="Supplemental brief-work instruction"
    )
    opts = parser.parse_args()
    if opts.repetition_study and opts.concise:
        parser.error("Choose one supplemental condition")
    arm = (
        "concise"
        if opts.concise
        else "penalty"
        if opts.repetition_study
        else "captures"
    )
    directory = ROOT / arm
    directory.mkdir(exist_ok=True)
    seeds = SEEDS[:3] if opts.repetition_study else SEEDS
    seeds = SEEDS[:2] if opts.concise else seeds
    props = decoded("props")
    check_weights(props)
    manifest = {
        "model": MODEL,
        "revision": REVISION,
        "weights_sha256": WEIGHTS,
        "runtime": props["build_info"],
        "seeds": seeds,
        "protocol": "One fresh solve per case and seed. One change per paired task. Display earliest naturally closed, correct response per family in base condition. Preserve all attempts including errors. Grade final integer strictly after the closing marker. Stop at the seed cap or time cutoff.",
        "cases": [
            dict(family=n, variant=v, prompt=q, expected=a) for n, v, q, a in cases()
        ],
    }
    manifest["presence_penalty"] = 1.5 if opts.repetition_study else 0.0
    manifest["max_new_tokens"] = 7200 if opts.repetition_study else 3500
    instruction = (
        "Use a short calculation or short action sequence. Once you have checked it, give the requested final answer."
        if opts.concise
        else None
    )
    manifest["system_instruction"] = instruction
    manifest_file = "protocol.json" if arm == "captures" else arm + "-protocol.json"
    protocol_path = ROOT / manifest_file
    if protocol_path.exists():
        prior = json.loads(protocol_path.read_bytes())
        if any(
            prior[key] != manifest[key]
            for key in ("model", "weights_sha256", "seeds", "cases")
        ):
            raise ValueError("Previous registered protocol differs")
    else:
        save(protocol_path, json.dumps(manifest, indent=2).encode())
    for i, seed in enumerate(seeds[: opts.max_seeds]):
        trial_cases = list(cases())
        if i % 2:
            trial_cases = trial_cases[4:] + trial_cases[:4]
        for family, variant, question, _ in trial_cases:
            if time.time() >= opts.stop_before:
                return
            dest = directory / f"{seed:03d}-{family}-{variant}.json"
            if dest.exists():
                continue
            start = datetime.now(timezone.utc).isoformat()
            messages = [{"role": "user", "content": question}]
            if instruction:
                messages.insert(0, {"role": "system", "content": instruction})
            prompt = decoded("apply-template", {"messages": messages})["prompt"]
            if "<think>" in prompt or "</think>" in prompt:
                raise ValueError("Unexpected prefill")
            ids = decoded(
                "tokenize",
                {"content": prompt, "parse_special": True, "add_special": False},
            )["tokens"]
            payload = {
                "prompt": ids,
                "temperature": 0.6,
                "top_k": 20,
                "top_p": 0.95,
                "min_p": 0.0,
                "seed": seed,
                "n_predict": 3500,
                "return_tokens": True,
                "cache_prompt": False,
            }
            if opts.repetition_study:
                payload.update(presence_penalty=1.5, n_predict=7200)
            raw = api("completion", payload)
            # The unmodified response body lives on disk before any parsing, grading or filtering.
            save(dest, raw)
            meta = {
                "started_utc": start,
                "ended_utc": datetime.now(timezone.utc).isoformat(),
                "rendered_prompt": prompt,
                "request": payload,
                "response_sha256": hashlib.sha256(raw).hexdigest(),
            }
            save(
                dest.with_suffix(".request.json"),
                json.dumps(meta, ensure_ascii=False).encode(),
            )
            out = json.loads(raw)
            print(
                dest.stem,
                out["stop_type"],
                len(out["tokens"]),
                repr(out["content"].split("</think>")[-1][-28:]),
                flush=True,
            )


if __name__ == "__main__":
    main()
