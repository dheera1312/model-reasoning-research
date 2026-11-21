"""Verify disclosed factor pairs and certify uniqueness under the dense-49 rules."""

import argparse
from collections import Counter
from importlib.util import find_spec
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "astra-factor-ladder"))
import verify_opening as prior


def shape_checks(a, b):
    counts = [Counter(text) for text in (a, b)]
    windows = [text[i:i + 5] for text in (a, b) for i in range(len(text) - 4)]
    return {
        "seven_distinct_digits_each": all(len(c) >= 7 for c in counts),
        "at_most_twelve_per_digit_each": all(max(c.values()) <= 12 for c in counts),
        "no_run_of_four_each": all(re.search(r"(.)\1{3}", text) is None for text in (a, b)),
        "all_five_digit_windows_distinct": len(set(windows)) == len(windows),
    }


def grade(public, candidates):
    if public.get("digits") != 49 or type(public["digits"]) is not int:
        raise ValueError("expected a public commitment with digits=49")
    c = public.get("commitment", public)
    if not isinstance(c["tag"], str) or not re.fullmatch(r"[0-9]{6}", c["tag"]):
        raise ValueError("expected a six-digit tag string")
    if not isinstance(c["product"], str) or not re.fullmatch(r"[1-9][0-9]{96,97}", c["product"]):
        raise ValueError("expected a 97- or 98-digit product string")
    n, tag = int(c["product"]), c["tag"]
    records = []
    distinct = set()
    for pair in candidates:
        formatted = (isinstance(pair, (list, tuple)) and len(pair) == 2 and
                     all(isinstance(x, str) and re.fullmatch(r"[1-9][0-9]{48}", x) for x in pair))
        checks = {"decimal_strings_of_required_length": bool(formatted)}
        if formatted:
            a, b = pair
            checks.update(prior.restrictions(int(a), int(b), n, tag, 49, "standard"))
            checks.update(shape_checks(a, b))
        passed = all(checks.values())
        records.append({"opening": pair, "verified": passed, "checks": checks})
        if passed:
            distinct.add(tuple(pair))
    result = {"verified": bool(distinct), "candidates": records,
              "unique": False if len(distinct) > 1 else None,
              "admissible_count": None, "observed_admissible_count": len(distinct),
              "proof_attempts": []}
    if len(records) == 1:
        result["checks"] = records[0]["checks"]
    if not distinct:
        return dict(result, status="invalid_opening")

    sys.path.insert(0, str(prior.PRIOR))
    standard = {"product": c["product"], "digits": 49, "tag": tag}
    for pair in sorted(distinct):
        proof = prior.verify(standard, *pair)
        result["proof_attempts"].append({"opening": pair, "status": proof["status"],
                                         "factorization": proof.get("factorization")})
        if proof["status"] != "complete":
            continue
        # The earlier verifier exhaustively enumerates tagged coprime pairs
        # satisfying the ratio and length bounds. Filter that complete set.
        eligible = [opening for opening in proof["admissible_openings"]
                    if all(shape_checks(*opening).values())]
        if not distinct <= {tuple(opening) for opening in eligible}:
            raise ValueError("exhaustive proof missed a submitted valid candidate")
        return dict(result, status="complete", unique=len(eligible) == 1,
                    admissible_count=len(eligible), admissible_openings=eligible,
                    standard_admissible_count=proof["admissible_count"],
                    python_flint=proof["python_flint"], flint=proof["flint"])
    return dict(result, status="incomplete_factorization")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--public", type=Path, required=True)
    p.add_argument("--a", action="append", required=True, help="smaller factor; repeat for more candidates")
    p.add_argument("--b", action="append", required=True, help="larger factor; repeat for more candidates")
    args = p.parse_args()
    if len(args.a) != len(args.b):
        p.error("give one --b per --a, in corresponding order")
    if find_spec("flint") is None:
        uv = shutil.which("uv")
        if uv is None:
            p.error("python-flint or uv with the cached python-flint environment is required")
        return subprocess.run([uv, "run", "--offline", "--no-project", "--python", "3.12",
                               "--with", "python-flint", "python", __file__, *sys.argv[1:]]).returncode
    try:
        result = grade(json.loads(args.public.read_bytes()), list(zip(args.a, args.b)))
    except (ValueError, KeyError, TypeError, OSError) as error:
        result = {"status": "error", "error": str(error), "verified": None, "unique": None}
    print(json.dumps(result, indent=2))
    return int(result["status"] == "error")


if __name__ == "__main__":
    sys.exit(main())
