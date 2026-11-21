"""Capture unmodified corpus prompts using the same local sampler and weights."""

import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from collect import ROOT, check_weights, api, decoded, save


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stop-before", type=float, required=True)
    args = parser.parse_args()
    directory = ROOT / "originals"
    directory.mkdir(exist_ok=True)
    tasks = (ROOT.parents[1] / "corpus.txt").read_text().splitlines()
    props = decoded("props")
    check_weights(props)
    for seed in (19, 37, 53, 71):
        for ix in (15, 4, 0, 8):
            if time.time() >= args.stop_before:
                return
            path = directory / f"{seed:03d}-task-{ix}.json"
            if path.exists():
                continue
            question = tasks[ix]
            prompt = decoded(
                "apply-template", {"messages": [{"role": "user", "content": question}]}
            )["prompt"]
            if "<think>" in prompt or "</think>" in prompt:
                raise ValueError("Unexpected prefill")
            ids = decoded(
                "tokenize",
                {"content": prompt, "parse_special": True, "add_special": False},
            )["tokens"]
            request = {
                "prompt": ids,
                "temperature": 0.6,
                "top_p": 0.95,
                "top_k": 20,
                "min_p": 0.0,
                "n_predict": 6000,
                "return_tokens": True,
                "cache_prompt": False,
                "seed": seed,
            }
            start = datetime.now(timezone.utc).isoformat()
            raw = api("completion", request)
            save(path, raw)
            save(
                path.with_suffix(".request.json"),
                json.dumps(
                    {
                        "question": question,
                        "rendered_prompt": prompt,
                        "request": request,
                        "started_utc": start,
                        "ended_utc": datetime.now(timezone.utc).isoformat(),
                        "response_sha256": hashlib.sha256(raw).hexdigest(),
                    },
                    ensure_ascii=False,
                ).encode(),
            )
            record = json.loads(raw)
            print(path.stem, record["stop_type"], len(record["tokens"]), flush=True)


if __name__ == "__main__":
    main()
