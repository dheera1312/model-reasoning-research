"""Package the reader and the original sampler responses used by its examples."""

import hashlib
import json
import re
from zipfile import ZIP_DEFLATED, ZipFile
from collect import ROOT, save


def main():
    page = (ROOT / "index.html").read_text()
    snapshots = {"index.html": page.encode()}
    data = json.loads(
        re.search(
            r'<script id="data" type="application/json">(.*?)</script>', page, re.S
        ).group(1)
    )
    protocol = json.loads((ROOT / "protocol.json").read_bytes())
    export = []
    for row in data["records"]:
        if row["label"] != "Qwen · selected examples":
            continue
        req = json.loads((ROOT / row["file"]).with_suffix(".request.json").read_bytes())
        raw = json.loads((ROOT / row["file"]).read_bytes())
        close = raw["tokens"].index(151668)
        export.append(
            {
                "task_id": row["task_id"],
                "model": protocol["model"],
                "revision": protocol["revision"],
                "weights_sha256": protocol["weights_sha256"],
                "question": row["question"],
                "rendered_prompt": req["rendered_prompt"],
                "seed": req["request"]["seed"],
                "sampled_ids": raw["tokens"],
                "thinking_token_range": [1, close],
                "range_convention": "zero-based start inclusive, end exclusive",
                "thinking_text": row["parts"][0],
                "answer_text": row["answer"],
                "stop_type": raw["stop_type"],
                "response_file": row["file"],
                "response_sha256": req["response_sha256"],
                "thinking_sha256": row["hashes"][0],
                "task_assessment": row["note"],
                "sampling_note": row["provenance"],
            }
        )
    save(
        ROOT / "four-samples.jsonl",
        ("\n".join(json.dumps(r, ensure_ascii=False) for r in export) + "\n").encode(),
    )
    astra = [
        {
            "task_id": r["task_id"],
            "model": r["model"],
            "question": r["question"],
            "first_call_summary": r["parts"][0],
            "same_call_answer": r["answer"],
            "evidence": r["source"],
            "provenance": r["provenance"],
            "summary_sha256": r["hashes"][0],
            "source_log": r["file"],
            "source_line": r["line"],
            "task_assessment": r["note"],
        }
        for r in data["records"]
        if r["label"] == "Astra · first call"
    ]
    assert len(astra) == 4
    save(
        ROOT / "astra-first-turns.jsonl",
        ("\n".join(json.dumps(r, ensure_ascii=False) for r in astra) + "\n").encode(),
    )
    files = {
        "astra-first-turns.jsonl",
        "four-samples.jsonl",
        "index.html",
        "verify_bundle.py",
        "protocol.json",
        "verification.json",
        "hosted.json",
        "token-identity.json",
        "original-reviews.json",
    }
    files.update(p.name for p in ROOT.glob("*-protocol.json"))
    for optional in (
        "collector-check.json",
        "interruptions.jsonl",
        "span-test.json",
        "free-readout.json",
        "findings.md",
        "hosted-token-inventory.json",
        "turn-boundaries.json",
    ):
        if (ROOT / optional).exists():
            files.add(optional)
    for row in data["records"]:
        if "ids" in row:
            files.add(row["file"])
            files.add(row["file"].replace(".json", ".request.json"))
    for path in sorted((ROOT / "extended").glob("*.request.json")):
        meta = json.loads(path.read_bytes())
        files.update(
            (
                str(path.relative_to(ROOT)),
                str(path.relative_to(ROOT)).replace(".request.json", ".json"),
                meta["reference"],
                meta["reference"].replace(".json", ".request.json"),
            )
        )
    if (ROOT / "replication.json").exists():
        rep = json.loads((ROOT / "replication.json").read_bytes())
        files.add("replication.json")
        for key in ("reference", "repeat"):
            files.update((rep[key], rep[key].replace(".json", ".request.json")))
    for name in ("span-test.json", "free-readout.json"):
        if not (ROOT / name).exists():
            continue
        snapshots[name] = (ROOT / name).read_bytes()
        for r in json.loads(snapshots[name]):
            files.update(
                (
                    r["file"],
                    r["target"],
                    r["donor"],
                    r["target"].replace(".json", ".request.json"),
                    r["donor"].replace(".json", ".request.json"),
                )
            )
    manifest = {
        "edition": "2026-11-19",
        "sha256": {},
        "coverage": "Full raw local responses and requests for displayed samples and retained span comparisons. Verification metrics cover additional trials retained in the study directory. Hosted entries contain source paths and stored plaintext fields.",
    }
    temp = ROOT / "reasoning-samples.pending"
    with ZipFile(temp, "w", compression=ZIP_DEFLATED, compresslevel=6) as out:
        for name in sorted(files):
            body = snapshots[name] if name in snapshots else (ROOT / name).read_bytes()
            manifest["sha256"][name] = hashlib.sha256(body).hexdigest()
            out.writestr(name, body)
        out.writestr("manifest.json", json.dumps(manifest, indent=2))
    temp.replace(ROOT / "reasoning-samples.zip")


if __name__ == "__main__":
    main()
