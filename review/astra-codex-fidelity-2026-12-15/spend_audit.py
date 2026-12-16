#!/usr/bin/env python3
"""Sum recorded API costs from local response artifacts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


COST_KEYS = {"cost", "cost_usd", "total_cost", "estimated_total_usd"}
KNOWN_RAW_COPY = "glm-neon-continuation-raw.json"


def sum_costs(value: object) -> tuple[float, int]:
    total = 0.0
    count = 0
    if isinstance(value, dict):
        for key, child in value.items():
            if key in COST_KEYS:
                if isinstance(child, (int, float)):
                    total += child
                    count += 1
            else:
                child_total, child_count = sum_costs(child)
                total += child_total
                count += child_count
    elif isinstance(value, list):
        for child in value:
            child_total, child_count = sum_costs(child)
            total += child_total
            count += child_count
    return total, count


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--out", type=Path, default=Path("spend-audit.json"))
    args = parser.parse_args()

    files = []
    for path in sorted(args.root.rglob("*.json")):
        if any(part in {".venv", "node_modules", "__pycache__"} for part in path.parts):
            continue
        if path.name == KNOWN_RAW_COPY or path.name == args.out.name:
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        total, count = sum_costs(data)
        if count:
            files.append({
                "file": str(path),
                "recorded_cost_usd": total,
                "cost_key_count": count,
            })

    focused_patterns = ("carbon", "neon", "ramekin", "between", "paired-style")
    focused = [
        item for item in files
        if any(pattern in Path(item["file"]).name.lower() for pattern in focused_patterns)
    ]
    output = {
        "protocol_version": 1,
        "method": "sum leaf cost, cost_usd, total_cost, or estimated_total_usd; never sum nested cost_details",
        "deduplication": {
            "excluded_raw_copy": KNOWN_RAW_COPY,
            "reason": "its processed artifact records the same API call",
        },
        "summary": {
            "artifact_count": len(files),
            "recorded_total_usd": sum(item["recorded_cost_usd"] for item in files),
            "carbon_neon_style_artifact_count": len(focused),
            "carbon_neon_style_total_usd": sum(item["recorded_cost_usd"] for item in focused),
        },
        "files": files,
    }
    args.out.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output["summary"], indent=2))


if __name__ == "__main__":
    main()
