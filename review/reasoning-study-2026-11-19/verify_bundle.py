"""Verify the study ZIP; optionally check sampled IDs using tokenizer.json."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    if not __debug__:
        raise RuntimeError("Run this verifier with Python assertions enabled")
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--tokenizer", type=Path)
    opts = parser.parse_args()
    tokenizer = None
    if opts.tokenizer:
        from tokenizers import Tokenizer

        if (
            digest(opts.tokenizer.read_bytes())
            != "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4"
        ):
            raise ValueError("Unexpected tokenizer")
        tokenizer = Tokenizer.from_file(str(opts.tokenizer))
    with ZipFile(opts.archive) as z:
        manifest = json.loads(z.read("manifest.json"))
        names = z.namelist()
        if len(names) != len(set(names)) or set(names) != set(manifest["sha256"]) | {
            "manifest.json"
        }:
            raise ValueError("Archive inventory mismatch")
        for name, sha in manifest["sha256"].items():
            if digest(z.read(name)) != sha:
                raise ValueError("Hash mismatch: " + name)
        page = z.read("index.html").decode()
        report = json.loads(
            re.search(
                r'<script id="data" type="application/json">(.*?)</script>', page, re.S
            ).group(1)
        )
        local = 0
        unique = set()
        for row in report["records"]:
            for part, expected in zip(row["parts"], row["hashes"], strict=True):
                assert digest(part.encode()) == expected
            if "ids" not in row:
                continue
            local += 1
            unique.add(row["file"])
            raw = z.read(row["file"])
            obj = json.loads(raw)
            req = json.loads(z.read(row["file"].replace(".json", ".request.json")))
            assert digest(raw) == req["response_sha256"]
            ids = obj["tokens"]
            assert ids == row["ids"] and obj["stop_type"] == "eos"
            assert (
                ids[0] == 151667 and ids.count(151667) == 1 and ids.count(151668) == 1
            )
            assert ids.index(151668) - 1 == row["count"] and row["count"] > 0
            text = "<think>" + row["parts"][0] + "</think>" + row["answer"]
            assert obj["content"] in (text, text + "<|im_end|>", text + "<|endoftext|>")
            if tokenizer:
                assert (
                    tokenizer.decode(ids, skip_special_tokens=False) == obj["content"]
                )
                assert (
                    tokenizer.encode(
                        req["rendered_prompt"], add_special_tokens=False
                    ).ids
                    == req["request"]["prompt"]
                )
        astra = [
            json.loads(line) for line in z.read("astra-first-turns.jsonl").splitlines()
        ]
        hosted = [r for r in report["records"] if r["label"] == "Astra · first call"]
        assert len(astra) == len(hosted) == 4
        for e, r in zip(astra, hosted, strict=True):
            assert (
                e["first_call_summary"] == r["parts"][0]
                and e["same_call_answer"] == r["answer"]
                and e["summary_sha256"] == r["hashes"][0]
            )
        exported = [
            json.loads(line) for line in z.read("four-samples.jsonl").splitlines()
        ]
        selected = [
            r for r in report["records"] if r["label"] == "Qwen · selected examples"
        ]
        assert len(exported) == len(selected) == 4
        for e, r in zip(exported, selected, strict=True):
            assert (
                e["sampled_ids"] == r["ids"]
                and e["thinking_text"] == r["parts"][0]
                and e["answer_text"] == r["answer"]
            )
            assert e["thinking_token_range"] == [1, r["ids"].index(151668)]
            assert digest(z.read(e["response_file"])) == e["response_sha256"]
        for name in names:
            if not (name.startswith("extended/") and name.endswith(".request.json")):
                continue
            meta = json.loads(z.read(name))
            old = json.loads(z.read(meta["reference"]))["tokens"]
            new = json.loads(z.read(name.replace(".request.json", ".json")))["tokens"]
            old_meta = json.loads(
                z.read(meta["reference"].replace(".json", ".request.json"))
            )
            assert {k: v for k, v in meta["request"].items() if k != "n_predict"} == {
                k: v for k, v in old_meta["request"].items() if k != "n_predict"
            }
            same = next(
                (i for i, (a, b) in enumerate(zip(old, new)) if a != b),
                min(len(old), len(new)),
            )
            assert same == meta["shared_prefix_length"]
        if "replication.json" in names:
            info = json.loads(z.read("replication.json"))
            a, b = [json.loads(z.read(info[k])) for k in ("reference", "repeat")]
            reqs = [
                json.loads(z.read(info[k].replace(".json", ".request.json")))["request"]
                for k in ("reference", "repeat")
            ]
            assert (
                reqs[0] == reqs[1]
                and (a["tokens"] == b["tokens"]) == info["all_ids_identical"]
            )
        for readout_name in ("span-test.json", "free-readout.json"):
            if readout_name not in names:
                continue
            cases = {}
            for trial in json.loads(z.read(readout_name)):
                body = z.read(trial["file"])
                assert digest(body) == trial["sha256"]
                outcome = json.loads(body)
                settings = outcome["generation_settings"]
                answer = (
                    outcome["content"]
                    .removesuffix("<|im_end|>")
                    .removesuffix("<|endoftext|>")
                    .strip()
                )
                group = trial.get("kind", trial.get("group"))
                cases.setdefault(trial["target"], []).append(group)
                assert (trial["target"] == trial["donor"]) == (
                    group in {"empty", "own"}
                )
                if readout_name == "free-readout.json":
                    assert settings["seed"] == 7331 and settings["n_predict"] == 1100
                    assert trial["stop"] == outcome["stop_type"]
                    assert trial["emitted_ids"] == len(outcome["tokens"])
                    whole = re.fullmatch(r"[+-]?\d+", answer)
                    boxed = re.search(
                        r"\\boxed\{\s*([+-]?\d+)\s*\}\s*(?:\$+|\\\]|\\\)|[.*\s])*\Z",
                        answer,
                    )
                    expected = None
                    if whole:
                        expected = int(whole[0])
                    elif boxed:
                        expected = int(boxed[1])
                    assert expected == trial["terminal_integer"]
                else:
                    assert settings["temperature"] == 0 and settings["n_predict"] == 12
                    assert trial["answer"] == answer and int(answer) == trial["number"]
                    assert trial["eos"] == (outcome["stop_type"] == "eos")
                    assert trial["target_correct"] == (
                        trial["number"] == trial["target_expected"]
                    )
                    assert trial["matches_donor"] == (
                        trial["number"] == trial["donor_expected"]
                    )
                assert outcome["generation_settings"]["grammar"] == trial.get(
                    "grammar", ""
                )
                if tokenizer:
                    meta = json.loads(
                        z.read(trial["target"].replace(".json", ".request.json"))
                    )
                    donor = json.loads(z.read(trial["donor"]))["tokens"]
                    synthetic = trial.get("synthetic_prefix")
                    work = (
                        tokenizer.encode(synthetic, add_special_tokens=False).ids
                        if synthetic
                        else donor[: donor.index(151668) + 1]
                    )
                    context = meta["request"]["prompt"] + work
                    assert (
                        digest(json.dumps(context, separators=(",", ":")).encode())
                        == trial["prefix_ids_sha256"]
                    )
                    assert (
                        tokenizer.decode(context, skip_special_tokens=False)
                        == outcome["prompt"]
                    )
                    assert (
                        tokenizer.decode(outcome["tokens"], skip_special_tokens=False)
                        == outcome["content"]
                    )
            assert len(cases) == 4
            for groups in cases.values():
                assert sorted(groups) == [
                    "empty",
                    "opposite-number-only",
                    "own",
                    "swapped",
                ]
        print(
            f"Verified {len(names) - 1} file checksums and {len(unique)} distinct raw local captures across {local} displayed entries."
        )
        if tokenizer:
            print(
                "All selected ID arrays independently decoded to the full recorded responses."
            )


if __name__ == "__main__":
    main()
