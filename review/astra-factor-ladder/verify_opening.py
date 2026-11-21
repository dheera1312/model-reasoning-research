"""Certify a disclosed opening after the public buyer's result is frozen."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from importlib.util import find_spec
import json
from math import gcd, prod
from pathlib import Path
import re
import shutil
import subprocess
import sys
from time import monotonic


PRIOR = Path(__file__).resolve().parents[1] / "astra-large-commitment" / "product"
FACTOR_LIMITS = (25, 45)


def restrictions(a, b, n, tag, digits, style):
    limit = 10 ** (digits - 4)
    checks = {
        "length": len(str(a)) == len(str(b)) == digits,
        "ordered": 0 < a < b,
        "odd": a % 2 == b % 2 == 1,
        "coprime": gcd(a, b) == 1,
        "product": a * b == n,
        "tag": f"{a % 1_000_000:06d}" == tag,
        "ratio": all(abs(q * b - p * a) > limit
                     for q in range(1, 9) for p in range(q, 81)),
    }
    if style == "dense":
        factors = (str(a), str(b))
        checks["digit_diversity"] = all(len(set(x)) >= 5 for x in factors)
        checks["repeated_digits"] = all(re.search(r"(.)\1{3}", x) is None for x in factors)
    return checks


def factor_one(value):
    attempts = []
    for limit in FACTOR_LIMITS:
        start = monotonic()
        try:
            run = subprocess.run(
                [sys.executable, __file__, "--factor-worker", str(value)],
                capture_output=True, text=True, timeout=limit, check=True,
            )
        except subprocess.TimeoutExpired:
            attempts.append({"limit_seconds": limit, "seconds": monotonic() - start,
                             "status": "timeout"})
        except subprocess.CalledProcessError as error:
            attempts.append({"limit_seconds": limit, "seconds": monotonic() - start,
                             "status": "error", "error": error.stderr.strip()})
            return {"attempts": attempts, "prime_powers": None}
        else:
            exponents = json.loads(run.stdout)
            attempts.append({"limit_seconds": limit, "seconds": monotonic() - start,
                             "status": "proved"})
            return {"attempts": attempts, "prime_powers": exponents}
    return {"attempts": attempts, "prime_powers": None}


def verify(public, first, second):
    digits = public["digits"]
    if type(digits) is not int or digits < 6:
        raise ValueError("digits must be an integer of at least six")
    style = public.get("style", "standard")
    if style not in {"standard", "dense"}:
        raise ValueError("unknown public factor style")
    commitment = public.get("commitment", public)
    tag, n_text = commitment["tag"], commitment["product"]
    if not isinstance(tag, str) or not re.fullmatch(r"[0-9]{6}", tag):
        raise ValueError("expected a six-digit decimal tag")
    if not isinstance(n_text, str) or not re.fullmatch(r"[1-9][0-9]*", n_text):
        raise ValueError("expected a positive decimal product string")
    if not all(re.fullmatch(r"[1-9][0-9]*", x) for x in (first, second)):
        raise ValueError("opening must contain two positive unpadded decimal strings")
    n, a, b = map(int, (n_text, first, second))
    checks = restrictions(a, b, n, tag, digits, style)
    result = {"verified": all(checks.values()), "checks": checks,
              "unique": None, "admissible_count": None}
    if not result["verified"]:
        return dict(result, status="invalid_opening")

    # Each operand is factored in its own killable worker, with one bounded retry.
    with ThreadPoolExecutor(max_workers=2) as pool:
        proofs = dict(zip(("a", "b"), pool.map(factor_one, (a, b))))
    result["factorization"] = proofs
    if any(entry["prime_powers"] is None for entry in proofs.values()):
        return dict(result, status="incomplete_factorization")

    import buyer_product
    import flint

    powers = []
    seen = set()
    for label, value in (("a", a), ("b", b)):
        parts = [(int(p), e) for p, e in proofs[label]["prime_powers"]]
        if prod(p**e for p, e in parts) != value:
            raise ValueError("worker factorization failed product check")
        for p, e in parts:
            if p in seen or type(e) is not int or e < 1:
                raise ValueError("worker returned duplicate or invalid prime power")
            seen.add(p)
            powers.append((p**e, 1))
    # Coprimality forces each full prime power to one side. The prior enumerator
    # accepts these indivisible blocks and uses digit bounds local to this CLI.
    buyer_product.LOW = 10 ** (digits - 1)
    buyer_product.HIGH = 10**digits - 1
    candidates = buyer_product.all_pairs(n, int(tag), powers)
    admissible = sorted({(x, y) for x, y in candidates
                         if all(restrictions(x, y, n, tag, digits, style).values())})
    if (a, b) not in admissible:
        raise ValueError("divisor enumeration missed the verified opening")
    return dict(result, status="complete", unique=len(admissible) == 1,
                admissible_count=len(admissible),
                admissible_openings=[[str(x), str(y)] for x, y in admissible],
                python_flint=flint.__version__, flint=str(flint.__FLINT_VERSION__))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", type=Path)
    parser.add_argument("--a")
    parser.add_argument("--b")
    parser.add_argument("--factor-worker", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.factor_worker is None and None in (args.public, args.a, args.b):
        parser.error("--public, --a and --b are required")
    if find_spec("flint") is None:
        uv = shutil.which("uv")
        if uv is None:
            raise RuntimeError("run with a Python environment containing python-flint")
        fallback = [uv, "run", "--offline", "--no-project", "--python", "3.12",
                    "--with", "python-flint", "python", __file__, *sys.argv[1:]]
        return subprocess.run(fallback).returncode
    sys.path.insert(0, str(PRIOR))
    if args.factor_worker is not None:
        from buyer_product import factor
        print(json.dumps([[str(p), e] for p, e in factor(args.factor_worker)]))
        return 0
    try:
        result = verify(json.loads(args.public.read_bytes()), args.a, args.b)
    except (ValueError, KeyError, OSError, TypeError) as error:
        result = {"status": "error", "error": str(error),
                  "verified": False, "unique": None, "admissible_count": None}
    print(json.dumps(result, indent=2))
    return int(result["status"] == "error")


if __name__ == "__main__":
    sys.exit(main())
