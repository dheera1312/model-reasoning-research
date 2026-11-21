#!/usr/bin/env python3
"""Batch public reasoning fields or task-facing scratchpads into a resumable JSONL."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import errno
from functools import partial
import json
import os
from pathlib import Path
import sys
import threading
import uuid

from cot_harvest.methods import collect_review, collect_skeleton
from cot_harvest.providers import GeminiProvider, OpenRouterProvider
from cot_harvest.providers import OPENROUTER_MODELS as PROVIDER_MODELS
from cot_harvest.public_fields import collect_public

LOG_DIR = Path("logs")
DEFAULT_MODELS = {**PROVIDER_MODELS, "carbon": "google/gemini-4-carbon"}
OPENROUTER_MODELS = dict(DEFAULT_MODELS)
MODES = ("summary", "text", "insolve", "pad", "structured", "neuralese", "skeleton", "native")
_print_lock = threading.Lock()


class RawCaptureError(Exception):
    """Persisting a received text turn failed."""


class RawTextJournal:
    def __init__(self, out_path: Path):
        self.path = out_path.with_name(out_path.name + ".raw.jsonl")
        self.run_id = uuid.uuid4().hex
        self.lock = threading.Lock()

    def append(self, donor, task_id, attempt, mode, turn):
        record = {"run_id": self.run_id, "donor": donor, "model": OPENROUTER_MODELS[donor],
                  "task_id": task_id, "attempt": attempt, "mode": mode, **turn}
        try:
            with self.lock, self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n")
        except OSError as exc:
            raise RawCaptureError(f"Could not save raw text to {self.path}") from exc


def log(*a):
    with _print_lock:
        print(*a, flush=True)


def load_tasks(path: str) -> list[dict]:
    tasks = []
    for i, line in enumerate(Path(path).read_text().splitlines()):
        line = line.strip()
        if not line:
            continue
        if line.startswith("{"):
            obj = json.loads(line)
            tasks.append({"id": obj.get("id", f"task-{i}"), "prompt": obj["prompt"]})
        else:
            tasks.append({"id": f"task-{i}", "prompt": line})
    return tasks


def review_fields(provider, task, channel, turns, effort, raw_sink=None):
    result = collect_review(
        provider.client, provider.model, task, channel, turns=turns, effort=effort,
        router_extensions=isinstance(provider, OpenRouterProvider), raw_sink=raw_sink,
    )
    trace = result["reading_copy"]
    # The old typed-text route retained the last answer, while the summary route retained the first.
    index = -1 if channel == "reasoning_text" else 0
    result.update(donor=provider.model, summary_trace=trace, summary_chars=len(trace),
                  final_answer=result["answers_by_turn"][index])
    return result


def harvest_summary(provider, task, *, turns, resp_mode, raw_sink=None):
    if isinstance(provider, GeminiProvider):
        level = "high" if provider.thinking_level == "xhigh" else provider.thinking_level
        return review_fields(provider, task, "native_summary", turns, level, raw_sink)
    channel = "summary" if resp_mode else "chat_visible_fields"
    return review_fields(provider, task, channel, turns, provider.effort, raw_sink)


def collect_task(donor_name, task, effort, turns, mode, raw_sink=None):
    model = OPENROUTER_MODELS[donor_name]
    if mode == "native":
        from cot_harvest.native import harvest_thoughts
        return harvest_thoughts(task["prompt"], model.split("/")[-1], turns=turns,
                                level=effort, raw_sink=raw_sink)

    provider = OpenRouterProvider(model, effort=effort)
    prompt = task["prompt"]
    if mode == "summary":
        result = harvest_summary(provider, prompt, turns=turns,
                                 resp_mode=donor_name in ("astra", "sol"), raw_sink=raw_sink)
    elif mode == "text":
        result = review_fields(provider, prompt, "reasoning_text", turns, effort, raw_sink)
    elif mode == "insolve":
        result = collect_public(provider.client, model, prompt, "scratchpad", effort=effort, raw_sink=raw_sink)
        scratch = result["fields"].get("scratchpad", {}).get("raw", {}).get("parts", [])
        trace = scratch[0] if scratch else ""
        result.update(summary_trace=trace, summary_chars=len(trace), final_answer=result["same_call_answer"])
    elif mode == "pad":
        from cot_harvest.pad import harvest_pad
        result = harvest_pad(provider, prompt, rounds=turns)
    elif mode == "structured":
        from cot_harvest.codex import harvest_entries
        result = harvest_entries(prompt, rounds=turns, model=model, client=provider.client)
    elif mode == "neuralese":
        from cot_harvest.neuralese import harvest_neuralese
        result = harvest_neuralese(provider, prompt, rounds=turns)
    elif mode == "skeleton":
        result = collect_skeleton(provider.client, model, prompt)
        trace = result["structured_trace"]
        result.update(summary_trace=trace, summary_chars=len(trace), final_answer=result["initial_answer"])
    else:
        raise ValueError(f"Unsupported public mode {mode!r}")
    result.update(donor=model, mode=mode)
    return result


def public_response_error(result):
    """Classify a saved response without discarding its text, finish status or visible parts."""
    if result.get("error") or result.get("structured_error"):
        return result.get("error") or result["structured_error"]
    stops = result.get("statuses", [result.get("status")])
    incomplete = {"length", "max_tokens", "content_filter", "safety", "recitation", "blocklist",
                  "prohibited_content", "incomplete", "failed", "cancelled", "error"}
    return next((f"Provider stop: {stop}" for stop in stops if str(stop).lower() in incomplete), None)


def harvest_one(donor_name: str, task: dict, donor_effort: str, samples: int = 1,
                donor_turns: int = 1, max_attempts: int = 1, mode: str = "summary",
                raw_journal=None, *, first_attempt=1) -> dict:
    """Collect a public task. The historical samples argument has no effect on these modes."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be positive")
    for attempt in range(first_attempt, first_attempt + max_attempts):
        raw_sink = (partial(raw_journal.append, donor_name, task["id"], attempt, mode)
                    if raw_journal is not None else None)
        try:
            res = collect_task(donor_name, task, donor_effort, donor_turns, mode, raw_sink)
            error = public_response_error(res)
            if error:
                res["error"] = error
            break
        except RawCaptureError:
            raise
        except Exception as exc:
            res = {"mode": mode, "error": type(exc).__name__}
            if getattr(exc, "status_code", None) not in (408, 429, 500, 502, 503, 504):
                break
    return {"task": task, "result": res, "attempt": attempt}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("tasks", help="tasks file (.txt lines or .jsonl)")
    ap.add_argument("--donor", default="gemini", help="gemini|argon|carbon|astra|sol, or a label with --model")
    ap.add_argument("--effort", default="high")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--model", help="override the model ID")
    ap.add_argument("--mode", choices=MODES, default="summary")
    ap.add_argument("--out", type=Path, help="results JSONL; completed task IDs are skipped on resume")
    ap.add_argument("--retry-errors", action="store_true",
                    help="append a new numbered attempt for previously failed tasks")
    ap.add_argument("--start", type=int, default=0, help="skip the first N tasks")
    ap.add_argument("--limit", type=int, help="process at most N tasks")
    ap.add_argument("--turns", type=int, help="number of turns or structured follow-up rounds")
    args = ap.parse_args(argv)
    model = args.model or DEFAULT_MODELS.get(args.donor)
    if not model:
        ap.error("Unknown donor; supply --model for a custom label")
    OPENROUTER_MODELS[args.donor] = model
    if args.turns is None:
        args.turns = {"summary": 4, "structured": 8, "native": 8, "pad": 6,
                      "text": 6}.get(args.mode, 1)
    if args.workers < 1 or args.turns < 1 or args.start < 0 or (args.limit is not None and args.limit < 0):
        ap.error("workers and turns must be positive; start and limit must be nonnegative")
    if args.mode in ("insolve", "skeleton") and args.turns != 1:
        ap.error(f"{args.mode} accepts one pass")
    tasks = load_tasks(args.tasks)[args.start:][:args.limit]
    if len(tasks) != len({task["id"] for task in tasks}):
        ap.error("Task IDs must be unique to resume this batch")
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    out_path = args.out or LOG_DIR / f"batch-{stamp}-{args.donor}.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    failures = 0
    with out_path.open("a+", encoding="utf-8") as output:
        try:
            if os.name == "nt":
                import msvcrt
                output.seek(0)
                msvcrt.locking(output.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(output, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                raise
            ap.error(f"Another process has {out_path} open for collection")
        output.seek(0)
        latest = {}
        attempts = Counter()
        for line in output:
            # Refuse incomplete legacy lines instead of appending onto a truncated JSON object.
            if not line.endswith("\n"):
                ap.error(f"Incomplete final line in {out_path}")
            try:
                record = json.loads(line)
                task_id = record["task"]["id"]
                prompt = record["task"]["prompt"]
                if not isinstance(record["result"], dict):
                    raise ValueError("Expected a result object")
                if task_id in latest and latest[task_id]["task"]["prompt"] != prompt:
                    ap.error(f"Conflicting recorded prompts for task {task_id!r} in {out_path}")
                latest[task_id] = record
                attempts[task_id] = max(attempts[task_id] + 1, record.get("attempt", 1))
            except (ValueError, KeyError, TypeError):
                ap.error(f"Invalid task record in {out_path}")
        pending = []
        config = {"donor": args.donor, "mode": args.mode, "model": model, "effort": args.effort,
                  "turns": args.turns}
        for task in tasks:
            previous = latest.get(task["id"])
            if previous is None:
                pending.append(task)
                continue
            if previous["task"]["prompt"] != task["prompt"]:
                ap.error(f"Task {task['id']!r} already has a different prompt in {out_path}")
            if any(k in previous and previous[k] != v for k, v in config.items()):
                ap.error(f"Task {task['id']!r} already has a different collection configuration in {out_path}")
            if public_response_error(previous["result"]):
                if args.retry_errors:
                    pending.append(task)
                else:
                    failures += 1
                    log(f"[{task['id']}] previous attempt failed; use --retry-errors to retry")
        raw_journal = RawTextJournal(out_path) if args.mode in ("text", "summary", "native", "insolve") else None
        def collect(task):
            return harvest_one(args.donor, task, args.effort, donor_turns=args.turns,
                               mode=args.mode, raw_journal=raw_journal, first_attempt=attempts[task["id"]] + 1)
        with ThreadPoolExecutor(args.workers) as executor:
            for record in executor.map(collect, pending):
                record.update(config, ts=stamp)
                output.write(json.dumps(record, ensure_ascii=False) + "\n")
                output.flush()
                error = record["result"].get("error")
                failures += bool(error)
                log(f"[{record['task']['id']}] {error or 'collected'}")
    log(f"Saved {len(pending)} results to {out_path}; {failures} errors.")
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
