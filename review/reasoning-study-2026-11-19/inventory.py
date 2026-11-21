"""Inspect persisted JSON keys in the historical logs for sampler-level references."""

from collections import Counter, defaultdict
import json
from collect import ROOT, save

EXACT_NAMES = {
    "tokens",
    "token_ids",
    "generated_ids",
    "output_ids",
    "input_ids",
    "sampled_ids",
    "generated_token_ids",
    "reasoning_token_ids",
    "thinking_token_ids",
    "logprobs",
    "log_probs",
    "logprobs_result",
    "logprobsResult",
    "chosen_candidates",
    "chosenCandidates",
    "top_logprobs",
    "topCandidates",
    "raw_text_turns",
}


def walk(value, path, paths):
    if isinstance(value, dict):
        for key, v in value.items():
            here = path + "." + key if path else key
            candidate = (
                key in EXACT_NAMES
                or ("token" in key.lower() and isinstance(v, list))
                or "logprob" in key.lower()
            )
            if candidate:
                shape = (
                    "integer array"
                    if isinstance(v, list)
                    and v
                    and all(isinstance(n, int) and not isinstance(n, bool) for n in v)
                    else "empty array"
                    if isinstance(v, list) and not v
                    else type(v).__name__
                )
                paths[(here, shape)] += 1
            if isinstance(v, (dict, list)):
                walk(v, here, paths)
    elif isinstance(value, list):
        for v in value:
            if isinstance(v, (dict, list)):
                walk(v, path + "[]", paths)


def main(project, output):
    files = sorted(
        p for p in (project / "logs").iterdir() if p.suffix in {".json", ".jsonl"}
    )
    files.append(project / "corpus" / "SUMMARY_CORPUS.jsonl")
    hits = defaultdict(Counter)
    stats = []
    for f in files:
        parsed, invalid = 0, 0
        paths = Counter()
        if f.suffix == ".jsonl":
            with f.open() as stream:
                for line in stream:
                    if not line.strip():
                        continue
                    try:
                        obj = json.loads(line)
                    except ValueError:
                        invalid += 1
                        continue
                    parsed += 1
                    walk(obj, "", paths)
        else:
            try:
                obj = json.loads(f.read_bytes())
            except ValueError:
                invalid += 1
            else:
                parsed = 1
                walk(obj, "", paths)
        for key, count in paths.items():
            hits[key][str(f.relative_to(project))] += count
        stats.append(
            {
                "file": str(f.relative_to(project)),
                "json_values": parsed,
                "unparseable_values": invalid,
            }
        )
    out = {
        "scope": "Historical logs/*.json, logs/*.jsonl and corpus/SUMMARY_CORPUS.jsonl. Only JSON structure is inspected; free text is not parsed as provider telemetry.",
        "files": stats,
        "candidate_fields": [
            {"path": path, "shape": shape, "locations": dict(tally)}
            for (path, shape), tally in sorted(hits.items())
        ],
    }
    save(output, json.dumps(out, indent=1).encode())
    print(
        len(files),
        "files,",
        sum(r["json_values"] for r in stats),
        "JSON values,",
        sum(r["unparseable_values"] for r in stats),
        "invalid",
    )
    print([(p, s, sum(v.values())) for (p, s), v in hits.items()])


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workspace", type=Path, help="Research workspace with logs and corpus")
    cli.add_argument("output", type=Path, help="Destination inventory JSON file")
    args = cli.parse_args()
    main(args.workspace, args.output)
