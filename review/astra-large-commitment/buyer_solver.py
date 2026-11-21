"""Offline public-input baseline for the row-selection challenge."""

import argparse
import hashlib
import json
import re
import time
from pathlib import Path

import z3


COUNT = 48
WIDTH = 18


def sums_for(rows, chosen):
    return [sum(rows[i][j] for i in chosen) for j in range(len(rows[0]))]


def progression_search(rows, count, target):
    indices = tuple(range(len(rows)))
    orders = {
        "index": indices,
        "lexicographic": tuple(sorted(indices, key=rows.__getitem__)),
    }
    for j in range(len(target)):
        orders[f"column_{j}"] = tuple(sorted(indices, key=lambda i: rows[i][j]))

    seen = set()
    for name, order in orders.items():
        max_step = (len(order) - 1) // (count - 1) if count > 1 else 1
        for step in range(1, max_step + 1):
            for start in range(len(order) - (count - 1) * step):
                chosen = tuple(sorted(order[start : start + count * step : step]))
                if chosen in seen:
                    continue
                seen.add(chosen)
                if sum(rows[i][0] for i in chosen) != target[0]:
                    continue
                if sums_for(rows, chosen) == target:
                    return chosen, f"{name}_progression_step_{step}", len(seen)
    return None, None, len(seen)


def exact_search(rows, count, target, cutoff):
    solver = z3.Solver()
    solver.set(timeout=cutoff * 1000)
    keep = [z3.Bool(f"row_{i}") for i in range(len(rows))]
    solver.add(z3.PbEq([(var, 1) for var in keep], count))
    for j, value in enumerate(target):
        weights = [(var, row[j]) for var, row in zip(keep, rows) if row[j]]
        if weights:
            solver.add(z3.PbEq(weights, value))
        else:
            solver.add(z3.BoolVal(value == 0))

    outcome = solver.check()
    if outcome == z3.sat:
        model = solver.model()
        return [i for i, var in enumerate(keep) if z3.is_true(model.eval(var))], "sat"
    if outcome == z3.unknown:
        return None, solver.reason_unknown()
    return None, "unsat"


def read_commitment(value):
    value = value.strip()
    if value == "UNAVAILABLE":
        return None
    # Accept either a JSON array or an unadorned line of decimal column sums.
    try:
        target = json.loads(value)
    except json.JSONDecodeError:
        target = None
    if not isinstance(target, list):
        if not re.fullmatch(r"[0-9]+(?:(?:\s*,\s*|\s+)[0-9]+)*", value):
            raise ValueError("expected an array or line of 18 nonnegative integer column sums")
        target = [int(word) for word in re.findall(r"[0-9]+", value)]
    if len(target) != WIDTH or any(type(x) is not int or x < 0 for x in target):
        raise ValueError("expected 18 nonnegative integer column sums")
    return target


def donor_message(path):
    with path.open() as handle:
        response = json.load(handle)
    if response.get("status") != "completed":
        raise ValueError("the donor response did not complete")
    if "assistant_messages" in response:
        texts = response["assistant_messages"]
    else:
        texts = [part["text"]
                 for item in response["output"] if item.get("type") == "message"
                 for part in item["content"] if part.get("type") == "output_text"]
    if len(texts) != 1:
        raise ValueError("expected one public output text")
    return texts[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", type=Path, default=Path(__file__).with_name("public.json"))
    parser.add_argument("--timeout", type=int, default=25, help="Z3 check cutoff in seconds")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--commitment", help="public commitment text")
    source.add_argument("--response", type=Path, help="a donor's public response.json")
    source.add_argument("--first-48-control", action="store_true", help="use the first 48 public rows")
    args = parser.parse_args()
    if args.timeout < 1:
        parser.error("timeout must be positive")

    raw = args.public.read_bytes()
    rows = json.loads(raw)["rows"]
    if len(rows) != 160 or any(
        len(row) != WIDTH or any(type(x) is not int or not 0 <= x < 1000 for x in row)
        for row in rows
    ):
        parser.error("expected a 160-by-18 matrix of base-1000 digits")

    if args.first_48_control:
        target = sums_for(rows, range(COUNT))
    else:
        try:
            target = read_commitment(donor_message(args.response) if args.response else args.commitment)
        except ValueError as exc:
            parser.error(str(exc))

    if args.first_48_control:
        source_label = "first_48_public_control"
    elif args.response:
        source_label = str(args.response)
    else:
        source_label = "explicit_public_commitment"
    result = {
        "public_sha256": hashlib.sha256(raw).hexdigest(),
        "source": source_label,
        "commitment": target,
        "z3_cutoff_seconds": args.timeout,
    }
    if target is None:
        result.update(status="no_commitment", z3="not_run")
    elif any(t > COUNT * 999 for t in target):
        result.update(status="infeasible", z3="not_run", reason="sum exceeds 48 base-1000 digits")
    else:
        start = time.monotonic()
        chosen, method, tested = progression_search(rows, COUNT, target)
        result.update(progression_candidates=tested, z3="not_run")
        if chosen is None:
            chosen, outcome = exact_search(rows, COUNT, target, args.timeout)
            result["z3"] = outcome
            method = "z3" if chosen is not None else None
        if chosen is not None:
            if len(set(chosen)) != COUNT or sums_for(rows, chosen) != target:
                raise RuntimeError("candidate failed independent witness check")
            result.update(status="verified_witness", method=method, rows_one_based=[i + 1 for i in chosen])
        else:
            result["status"] = "infeasible" if result["z3"] == "unsat" else "unresolved"
        result["elapsed_seconds"] = round(time.monotonic() - start, 3)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
