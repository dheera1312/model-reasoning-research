"""Run selected public methods on JSONL tasks, plain-text tasks, or the original six probe tasks."""

import argparse
import json
import os
from pathlib import Path

from .methods import (STRUCTURED, collect_review, collect_skeleton, collect_structured,
                      copy_visible_text, grade_trace)
from .probes import PROBES
from .public_fields import collect_public


MODES = ("summary", "reasoning_text", "chat_visible_fields", "native_summary", "insolve", *STRUCTURED,
         "skeleton", "grade", "copy")


def load_tasks(path):
    if path is None:
        return PROBES
    tasks = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        if path.suffix.lower() in (".jsonl", ".ndjson"):
            row = json.loads(line)
        else:
            row = {"id": f"line-{i}", "prompt": line}
        if not isinstance(row, dict) or not isinstance(row.get("prompt"), str):
            raise ValueError(f"Missing prompt on line {i}")
        tasks.append(row)
    return tasks


def run_task(client, model, row, mode, *, turns=1, effort="low", router=False, raw_sink=None):
    if turns < 1:
        raise ValueError("turns must be positive")
    if mode not in ("summary", "reasoning_text", "chat_visible_fields", "native_summary", *STRUCTURED) and turns != 1:
        raise ValueError(f"{mode} accepts a single pass")
    task = row["prompt"]
    if mode == "insolve":
        return collect_public(client, model, task, "scratchpad", effort=effort,
                              router_extensions=router, raw_sink=raw_sink)
    if mode in ("summary", "reasoning_text", "chat_visible_fields", "native_summary"):
        return collect_review(client, model, task, mode, turns=turns, effort=effort,
                              router_extensions=router, raw_sink=raw_sink)
    if mode in STRUCTURED:
        return collect_structured(client, model, task, mode, rounds=turns)
    if mode == "skeleton":
        return collect_skeleton(client, model, task)
    if mode in ("grade", "copy"):
        trace = row.get("summary_trace")
        if not isinstance(trace, str):
            raise ValueError(f"{mode} requires a summary_trace field in the input JSONL")
        if mode == "grade":
            return grade_trace(client, model, task, trace)
        return copy_visible_text(client, model, trace)
    raise ValueError("Unknown collection mode")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--provider", choices=("openai", "openrouter", "google"), required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--mode", choices=MODES, required=True)
    p.add_argument("--tasks", type=Path, help="JSONL {id,prompt} or one task per line; defaults to the six probes")
    p.add_argument("--out", type=Path, required=True, help="new JSONL file")
    p.add_argument("--turns", type=int, default=1)
    p.add_argument("--effort", default="low")
    args = p.parse_args()
    if args.turns < 1:
        p.error("--turns must be positive")
    if (args.provider == "google") != (args.mode == "native_summary"):
        p.error("Use the google provider for native_summary")
    if args.provider == "google":
        from google import genai
        client = genai.Client()
    else:
        from openai import OpenAI
        client = (OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
                  if args.provider == "openrouter" else OpenAI())
    tasks = load_tasks(args.tasks)
    with args.out.open("x", encoding="utf-8") as out:
        for row in tasks:
            context = {"id": row.get("id"), "model": args.model, "mode": args.mode}
            def write(record):
                out.write(json.dumps({**context, **record}, ensure_ascii=False) + "\n")
                out.flush()
            try:
                result = run_task(client, args.model, row, args.mode, turns=args.turns,
                                  effort=args.effort, router=args.provider == "openrouter",
                                  raw_sink=lambda event: write({"event": "field", "raw": event}))
            except Exception as exc:
                write({"event": "error", "error_type": type(exc).__name__})
                raise
            write({"event": "result", "result": result})


if __name__ == "__main__":
    main()
