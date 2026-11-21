"""Check the fork's reader against each exported output and reproduce its original ZIP."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
SLUGS = {"bins": "task-15", "drawer": "task-0", "corridors": "task-22", "ledge": "task-16"}
NOTICE = ('<p style="margin:1rem 0;max-width:80ch">The Carbon Reasoning view shows a visible worked '
          'solution from a later call using saved state. Its companion answer comes from the original '
          'call. The two texts have different generation IDs. The scratchpad view pairs fields written '
          'in one solving call.</p>')


def read(path):
    return json.loads(path.read_bytes())


def table(page, name):
    match = re.search(r'<script id="' + name + '" type="application/json">(.*?)</script>', page, re.S)
    if match is None:
        raise ValueError(f"Missing reader table {name}")
    return json.loads(match[1])


def records(filename):
    return {r["task_id"]: r for r in map(json.loads, (ROOT / filename).read_text().splitlines())}


def verify_original():
    receipt = read(ROOT / "sample-bundle-receipt.json")
    local = (ROOT / "bin-reasoning-demo.html").read_bytes()
    bundle = ROOT / "gemini-carbon-sample.zip"
    assert sha256(bundle.read_bytes()).hexdigest() == receipt["upstream_zip_sha256"]
    assert sha256(local).hexdigest() == receipt["exported_reader_sha256"]
    with ZipFile(bundle) as archive:
        assert archive.namelist() == [receipt["zip_original_member"]] and archive.testzip() is None
        original = archive.read(receipt["zip_original_member"])
    assert sha256(original).hexdigest() == receipt["upstream_reader_sha256"]
    assert local.count(NOTICE.encode()) == 1 and local.replace(NOTICE.encode(), b"", 1) == original
    page = original.decode()
    gemini = records("gemini-3.8-four-scratchpads.jsonl")
    carbon = records("gemini-4-carbon-four-scratchpads.jsonl")
    replay = records("gemini-selected-visible-replays.jsonl")
    cases = table(page, "data")
    assert len(cases) == 4 and set(t["slug"] for t in cases) == set(SLUGS)
    for task in cases:
        key = SLUGS[task["slug"]]
        assert task["prompt"] == gemini[key]["original_task_prompt"] == carbon[key]["original_task_prompt"]
        for label, record in (("gemini", gemini[key]), ("carbon", carbon[key])):
            original_field = task[label]["scratchpad"]
            assert original_field["text"] == record["scratchpad"]
            assert original_field["answer"] == record["same_call_answer"]
        g = task["gemini"]["reasoning"]
        assert g["text"] == replay[key]["selected_reader_output"] and g["answer"] == replay[key]["donor_answer"]
        assert sha256(g["text"].encode()).hexdigest() == replay[key]["reader_output_sha256"]
        assert sha256(g["answer"].encode()).hexdigest() == replay[key]["donor_answer_sha256"]
        c = task["carbon"]["reasoning"]
        folder = ROOT / "carbon-replays" / key
        assert c["text"].encode() == (folder / "output.txt").read_bytes()
        assert c["answer"] == carbon[key]["same_call_answer"]
        assert sha256(c["text"].encode()).hexdigest() == read(folder / "receipt.json")["output_sha256"]
    folder = ROOT / "carbon-replays" / "fixed-bin-pairs"
    reference = read(folder / "results.json")["pairs"]
    pairs = table(page, "paired-data")
    for actual, expected in zip(pairs, reference, strict=True):
        assert actual["number"] == expected["pair"]
        for arm in ("with", "without"):
            scored, shown = expected[arm], actual[arm]
            assert shown["text"] == (folder / scored["trial"] / "output.txt").read_text()
            assert (shown["route"], shown["distance"], shown["routePass"], shown["proofPass"]) == (
                scored["route"], scored["empty_m"], scored["route_pass"], scored["bound_pass"])
    if '<script id="exact-data"' in page:
        exact = table(page, "exact-data")
        folder = ROOT / "carbon-replays" / "fixed-bin-no-readable"
        expected = read(folder / "results.json")["pairs"]
        for actual, scored in zip(exact, expected, strict=True):
            assert actual["number"] == scored["pair"]
            for arm in ("with", "without"):
                reply = (folder / f'pair-{scored["pair"]:02}' / arm / "output.txt").read_text()
                declared = scored[arm]
                route = " → ".join(declared["route"])
                if route:
                    label = "Exact match" if declared["exact"] else "Different order"
                    verdict = f"{label}. {route}."
                else:
                    verdict = "No final order."
                    if declared["finish"] == "length":
                        verdict += " The call reached the token limit."
                if declared["empty_m"] is not None:
                    verdict += f" Empty travel {declared['empty_m']:.1f} m."
                assert actual[arm]["text"] == reply and actual[arm]["verdict"] == verdict
    return receipt, original


def repack(path, receipt, html):
    member = ZipInfo(receipt["zip_original_member"], tuple(receipt["zip_metadata"]["date_time"]))
    for k, v in receipt["zip_metadata"].items():
        if k != "date_time":
            setattr(member, k, v)
    with ZipFile(path, "x") as archive:
        archive.writestr(member, html, compress_type=member.compress_type, compresslevel=9)
    if sha256(path.read_bytes()).hexdigest() != receipt["upstream_zip_sha256"]:
        raise ValueError("Repacked archive differs from the original bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repack", type=Path, help="Create a byte-verified ZIP at a new path")
    args = parser.parse_args()
    receipt, original = verify_original()
    if args.repack:
        repack(args.repack, receipt, original)
    print("Verified the shareable ZIP, reader data, four original tasks and all displayed matched pairs.")
