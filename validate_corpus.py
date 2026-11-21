"""Verify the archived corpus from its source logs without modifying any files."""

import hashlib
import json
import sys
from collections import Counter
from build_summary_corpus import OUT, PROVIDER_CHANNELS, ROOT, assemble_records

REQUIRED = ("id", "donor", "channel", "fidelity", "caveat", "summary_trace", "chars")


def main() -> int:
    corpus = OUT / "SUMMARY_CORPUS.jsonl"
    rows = [json.loads(l) for l in corpus.read_text().splitlines()]
    reconstructed, rejected = assemble_records()
    sources = {}
    for src in {r["source_log"] for r in rows if r["channel"] in PROVIDER_CHANNELS}:
        sources[src] = {(v["donor"], v["task"]["id"], v["result"].get("summary_trace"))
                        for v in map(json.loads, (ROOT / src).read_text().splitlines())}
    provider_rows = {}
    expected = Counter()
    bad = []
    invalid = 0
    for r in rows:
        before = len(bad)
        missing = [k for k in REQUIRED if not r.get(k)]
        if missing:
            bad.append((r.get("id"), "missing:" + ",".join(missing)))
            invalid += 1
            continue
        h = hashlib.sha256(r["summary_trace"].encode()).hexdigest()
        if len(r["summary_trace"]) != r["chars"]:
            bad.append((r["id"], "length_mismatch"))
        elif h != r.get("sha256"):
            bad.append((r["id"], "sha256_mismatch"))
        if r["channel"] in PROVIDER_CHANNELS:
            key = (r["source_log"], r["donor"], r["id"], r["channel"], r["sha256"])
            expected[key] += 1
            provider_rows[key] = r["summary_trace"]
            if (r["donor"], r["id"], r["summary_trace"]) not in sources[r["source_log"]]:
                bad.append((r["id"], "provider_log_mismatch"))
        elif r["summary_trace"].lstrip().startswith("{"):
            bad.append((r["id"], "raw_json_wrapper"))
        invalid += len(bad) > before
    receipt = {
        "records": len(rows),
        "valid": len(rows) - invalid,
        "sha256": hashlib.sha256(corpus.read_bytes()).hexdigest(),
        "matches_rebuilt_records": rows == reconstructed,
    }
    if not receipt["matches_rebuilt_records"]:
        bad.append(("corpus", "source_rebuild_mismatch"))
    manifest = json.loads((OUT / "MANIFEST.json").read_text())
    expected_manifest = {"records": len(rows), "rejected": rejected, "sha256": receipt["sha256"],
                         "chars": sum(r.get("chars", 0) for r in rows)}
    if any(manifest.get(k) != v for k, v in expected_manifest.items()):
        bad.append(("manifest", "counts_or_digest_mismatch"))
    st = OUT / "PROVIDER_STRUCTURED.jsonl"
    seen = Counter()
    bad_st = 0
    for line in st.read_text().splitlines() if st.exists() else ():
        r2 = json.loads(line)
        key = (r2.get("source_log"), r2["donor"], r2["id"], r2["channel"], r2["sha256_source"])
        seen[key] += 1
        if "".join(r2["segments"]) != provider_rows.get(key):
            bad_st += 1
            bad.append((r2["id"], "structured_rejoin_mismatch"))
    receipt["structured_records"] = sum(seen.values())
    receipt["structured_rejoin_failures"] = bad_st
    receipt["structured_missing"] = sum((expected - seen).values())
    receipt["structured_unexpected"] = sum((seen - expected).values())
    if seen != expected:
        bad.append(("structured", "coverage_mismatch"))
    receipt["failures"] = bad[:50]
    print(json.dumps(receipt, indent=2))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
