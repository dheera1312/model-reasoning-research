#!/usr/bin/env python3
"""Run the public planner and provider-summary methods on the original probe tasks."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from batch import harvest_summary, public_response_error
from cot_harvest.extractor import run_forced_planner
from cot_harvest.probes import PROBES
from cot_harvest.providers import OpenRouterProvider, keys_available, make_provider as historical_provider


LOG_DIR = Path("logs")


def make_provider(provider_name, *, effort):
    if provider_name == "carbon":
        return OpenRouterProvider("google/gemini-4-carbon", effort=effort)
    return historical_provider(provider_name, effort=effort)


def run_probe(provider_name: str, probe: dict, mode: str, effort: str, samples: int = 1) -> dict:
    print(f"[{provider_name}] {probe['id']} ({mode})")
    if mode == "forced":
        provider = make_provider(provider_name, effort=effort)
        result = run_forced_planner(provider, probe["prompt"])
        captured = any(isinstance(value, str) and value.strip()
                       for call in result["calls"] for value in call["args"].values())
        if not captured:
            result["error"] = "No visible planner tool arguments were returned"
        elif not (result["final_answer"] or "").strip():
            result["error"] = "Planner ended before a final answer"
    elif mode == "summary":
        provider = make_provider(provider_name, effort="xhigh")
        result = harvest_summary(provider, probe["prompt"], turns=3,
                                 resp_mode=provider_name in ("astra", "sol"))
        error = public_response_error(result)
        if error:
            result["error"] = error
    elif mode == "all":
        result = {}
        for method in ("forced", "summary"):
            try:
                result[method] = run_probe(provider_name, probe, method, effort)
            except Exception as exc:
                result[method] = {"error": type(exc).__name__}
        failed = [method for method, outcome in result.items() if outcome.get("error")]
        if failed:
            result["error"] = "Failed methods: " + ", ".join(failed)
    else:
        raise ValueError(f"Unsupported public mode {mode!r}")
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--provider", choices=["gemini", "astra", "sol", "argon", "carbon"])
    ap.add_argument("--mode", choices=["forced", "summary", "all"], default="all")
    ap.add_argument("--probe", help="probe id; default = all")
    ap.add_argument("--effort", default="low", help="planner effort or thinking level")
    ap.add_argument("--list-keys", action="store_true")
    ap.add_argument("--out", type=Path, help="new results JSONL file")
    args = ap.parse_args(argv)

    if args.list_keys:
        for k, v in keys_available().items():
            print(f"{k}: {'set' if v else 'MISSING'}")
        return 0

    if not args.provider:
        ap.error("--provider required")
    probes = PROBES if not args.probe else [p for p in PROBES if p["id"] == args.probe]
    if not probes:
        ap.error(f"no probe matching {args.probe!r}")

    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    log_file = args.out or LOG_DIR / f"{stamp}-{args.provider}-{args.mode}.jsonl"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    failures = 0
    with log_file.open("x", encoding="utf-8") as f:
        for probe in probes:
            try:
                result = run_probe(args.provider, probe, args.mode, args.effort)
            except Exception as exc:
                result = {"error": type(exc).__name__}
            if result.get("error"):
                failures += 1
                print(f"  ERROR: {result['error']}")
            record = {
                "ts": stamp,
                "provider": args.provider,
                "mode": args.mode,
                "effort": args.effort,
                "probe_id": probe["id"],
                "result": result,
            }
            f.write(json.dumps(record, default=str) + "\n")
            f.flush()

    print(f"\nlogged -> {log_file}")
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
