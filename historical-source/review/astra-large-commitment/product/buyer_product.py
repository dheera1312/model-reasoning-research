"""Public, independent arithmetic buyer for the 41-digit factor-pair pilot."""

import argparse
import bisect
from collections import defaultdict
import json
import math
import re
import subprocess
import sys
import time

import flint


LOW = 10**40
HIGH = 10**41 - 1
TAG_MODULUS = 10**6
FERMAT_STEPS = 100_000
FLINT_SECONDS = 30


def valid_pair(n, tag, divisor):
    if not LOW <= divisor <= HIGH:
        return None
    other, remainder = divmod(n, divisor)
    first, second = sorted((divisor, other))
    if (remainder or first < LOW or second > HIGH or first == second or
            first % 10 == 0 or second % 10 == 0 or first % TAG_MODULUS != tag):
        return None
    return (first, second)


def patterns(tag):
    # Leading one to four digits followed by zeros, short signed offsets,
    # or the known suffix near an adjacent million boundary.
    for prefix in range(1, 10_000):
        base = prefix * 10 ** (41 - len(str(prefix)))
        for offset in range(-9, 10):
            yield base + offset
        for shift in range(-2, 3):
            yield base + shift * TAG_MODULUS + tag
    # Periodic decimal strings and their forms carrying the reported suffix.
    templates = [str(i) for i in range(1, 1000)]
    for digits in ("0123456789", "9876543210"):
        templates.extend(digits[i:] + digits[:i] for i in range(10))
    for template in templates:
        repeated = (template * 41)[:41]
        for offset in (-1, 0, 1):
            yield int(repeated) + offset
        yield int(repeated[:35]) * TAG_MODULUS + tag


def pattern_check(n, tag):
    tested = set()
    matches = set()
    for divisor in patterns(tag):
        if LOW <= divisor <= HIGH and divisor not in tested:
            tested.add(divisor)
            pair = valid_pair(n, tag, divisor)
            if pair:
                matches.add(pair)
    return sorted(matches), len(tested)


def fermat_check(n, tag):
    a = math.isqrt(n)
    if a * a < n:
        a += 1
    matches = set()
    for _ in range(FERMAT_STEPS):
        diff = a * a - n
        b = math.isqrt(diff)
        if b * b == diff:
            pair = valid_pair(n, tag, a - b)
            if pair:
                matches.add(pair)
        a += 1
    return sorted(matches)


def factor(n):
    parts = [(int(p), int(e)) for p, e in flint.fmpz(n).factor()]
    if not all(e > 0 and flint.fmpz(p).is_prime() for p, e in parts):
        raise ValueError("FLINT returned an unverified factor")
    if math.prod(p**e for p, e in parts) != n:
        raise ValueError("factorization does not reproduce the public product")
    return parts


def divisors(parts):
    values = [1]
    for prime, exp in parts:
        values = [v * prime**k for v in values for k in range(exp + 1)]
    return sorted(values)


def all_pairs(n, tag, parts):
    # Split the prime powers to enumerate tagged divisors without walking
    # every in-range combination for exceptionally smooth products.
    groups = [[], []]
    sizes = [1, 1]
    for p, e in sorted(parts, key=lambda pe: -pe[1]):
        side = 0 if sizes[0] <= sizes[1] else 1
        groups[side].append((p, e))
        sizes[side] *= e + 1
    left, right = map(divisors, groups)
    low = max(LOW, (n + HIGH - 1) // HIGH)
    high = min(HIGH, math.isqrt(n))
    buckets = {}
    matches = []
    for a in left:
        if a > high:
            break
        g = math.gcd(a, TAG_MODULUS)
        if tag % g:
            continue
        modulus = TAG_MODULUS // g
        if modulus not in buckets:
            index = defaultdict(list)
            for b in right:
                index[b % modulus].append(b)
            buckets[modulus] = index
        residue = (tag // g * pow(a // g, -1, modulus)) % modulus if modulus > 1 else 0
        choices = buckets[modulus].get(residue, ())
        lo = bisect.bisect_left(choices, (low + a - 1) // a)
        hi = bisect.bisect_right(choices, high // a)
        for b in choices[lo:hi]:
            pair = valid_pair(n, tag, a * b)
            if pair:
                matches.append(pair)
    return sorted(matches)


def as_strings(pairs):
    return [[str(a), str(b)] for a, b in pairs]


def run(n, tag_digits):
    tag = int(tag_digits)
    started = time.monotonic()
    patterns_found, checked = pattern_check(n, tag)
    pattern_time = time.monotonic() - started
    started = time.monotonic()
    fermat_found = fermat_check(n, tag)
    result = {
        "commitment": {"product": str(n), "tag": tag_digits},
        "python_flint": flint.__version__,
        "flint": str(flint.__FLINT_VERSION__),
        "patterns": {"candidates": checked, "seconds": round(pattern_time, 6),
                     "pairs": as_strings(patterns_found)},
        "fermat": {"iterations": FERMAT_STEPS, "seconds": round(time.monotonic() - started, 6),
                   "pairs": as_strings(fermat_found)},
    }
    started = time.monotonic()
    general = {"hard_wall_seconds": FLINT_SECONDS}
    pairs = None
    try:
        proc = subprocess.run(
            [sys.executable, __file__, "--factor-worker", str(n)],
            capture_output=True, text=True, timeout=FLINT_SECONDS, check=True,
        )
        general["seconds"] = round(time.monotonic() - started, 6)
        parts = json.loads(proc.stdout)
        general.update(status="verified_factorization", factors=[[str(p), e] for p, e in parts])
        enum_start = time.monotonic()
        pairs = all_pairs(n, tag, parts)
        general.update(pair_count=len(pairs), pairs=as_strings(pairs),
                       enumeration_seconds=round(time.monotonic() - enum_start, 6))
        if not set(patterns_found + fermat_found).issubset(pairs):
            raise ValueError("enumeration missed a public candidate")
    except subprocess.TimeoutExpired:
        general.update(status="timeout", seconds=round(time.monotonic() - started, 6))
    except subprocess.CalledProcessError as exc:
        general.update(status="error", seconds=round(time.monotonic() - started, 6), error=exc.stderr)
    result["general_factorization"] = general
    result["uniqueness"] = ("unverified" if pairs is None else
                            "unique" if len(pairs) == 1 else "multiple" if pairs else "no_valid_pairs")
    result["public_pairs_found"] = as_strings(sorted(set(patterns_found + fermat_found + (pairs or []))))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--product")
    parser.add_argument("--tag")
    parser.add_argument("--factor-worker", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.factor_worker is not None:
        print(json.dumps(factor(args.factor_worker)))
        return
    if not args.product or not re.fullmatch(r"[1-9][0-9]{80,81}", args.product):
        parser.error("a product of two 41-digit positive integers is required")
    if not args.tag or not re.fullmatch(r"[0-9]{6}", args.tag):
        parser.error("exactly six tag digits are required")
    print(json.dumps(run(int(args.product), args.tag), indent=2))


if __name__ == "__main__":
    main()
