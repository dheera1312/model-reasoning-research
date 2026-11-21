"""Bounded verifier and reader refresh for this two-hour experiment."""

import argparse
from datetime import datetime, timezone
import json
import subprocess
import sys
import time
from collect import ROOT


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--until", type=float, required=True)
    p.add_argument("tokenizer")
    args = p.parse_args()
    last = None
    while True:
        count = sum(
            len(list((ROOT / d).glob("*.request.json")))
            for d in (
                "captures",
                "originals",
                "penalty",
                "concise",
                "extended",
                "repeat",
            )
        )
        if count != last:
            subprocess.run(
                [sys.executable, str(ROOT / "verify.py"), args.tokenizer], check=True
            )
            subprocess.run([sys.executable, str(ROOT / "build.py")], check=True)
            rows = json.loads((ROOT / "verification.json").read_bytes())["runs"]
            summary = {
                "time_utc": datetime.now(timezone.utc).isoformat(),
                "verified": len(rows),
                "complete": sum(r["natural_complete"] for r in rows),
                "complete_correct_numeric": sum(r.get("correct", False) for r in rows),
            }
            with (ROOT / "progress.jsonl").open("a") as f:
                f.write(json.dumps(summary) + "\n")
            print(summary, flush=True)
            last = count
        remaining = args.until - time.time()
        if remaining <= 0:
            return
        time.sleep(min(45, remaining))


if __name__ == "__main__":
    main()
