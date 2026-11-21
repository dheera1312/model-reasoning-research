"""Public-only factor-pair buyer. Run with --public PATH."""

import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time


TOTAL_SECONDS = 30.0
TAG_MODULUS = 1_000_000
# Seconds per phase, clipped to the remaining single-instance wall budget.
PHASES = (("patterns", 3.0), ("polynomial", 4.0), ("rational_fermat", 2.0),
          ("flint_factor_and_enumerate", TOTAL_SECONDS))


class Problem:
    def __init__(self, public):
        self.digits = int(public["digits"])
        self.number = int(public["product"])
        tag = public["tag"]
        if type(tag) is int and 0 <= tag < TAG_MODULUS:
            tag = str(tag).zfill(6)
        if not isinstance(tag, str) or not re.fullmatch(r"[0-9]{6}", tag):
            raise ValueError("expected six tag digits")
        if self.digits < 41 or self.number < 1:
            raise ValueError("expected a positive product and at least 41 operand digits")
        self.tag = int(tag)
        self.style = public.get("style", "standard")
        if self.style not in {"standard", "dense"}:
            raise ValueError("unsupported public style")
        self.lo = 10 ** (self.digits - 1)
        self.hi = 10**self.digits - 1
        self.tol = 10 ** (self.digits - 4)
        self.sqrt = math.isqrt(self.number)
        self.prior_products = public.get("prior_products", [])
        self.split_hints = public.get("split_hints", [])

    def check(self, x):
        if not self.lo <= x <= self.hi or not x % 2:
            return None
        if x <= self.sqrt and x % TAG_MODULUS != self.tag:
            return None
        y, rem = divmod(self.number, x)
        if rem:
            return None
        a, b = sorted((x, y))
        if (a < self.lo or b > self.hi or a == b or not a % 2 or not b % 2 or
                a % TAG_MODULUS != self.tag or math.gcd(a, b) != 1):
            return None
        if any(abs(q*b - p*a) <= self.tol for q in range(1, 9) for p in range(q, 81)):
            return None
        if self.style == "dense":
            for operand in (str(a), str(b)):
                if len(set(operand)) < 5 or re.search(r"(.)\1{3}", operand):
                    return None
        return [str(a), str(b)]


def pattern_candidates(pr):
    d, tag = pr.digits, pr.tag
    for prefix in range(1, 10_000):
        base = prefix * 10 ** (d - len(str(prefix)))
        for m in (-2, -1, 0, 1, 2):
            yield base + m * TAG_MODULUS + tag
        for shift in range(-9, 10):
            yield base + shift
    templates = [str(i) for i in range(1, 1000)]
    for seq in ("0123456789", "9876543210"):
        templates.extend(seq[j:] + seq[:j] for j in range(10))
    for template in templates:
        s = (template * d)[:d]
        yield int(s[:d - 6]) * TAG_MODULUS + tag
        for shift in (-1, 0, 1):
            yield int(s) + shift
    for lead in range(1, 100):
        hi_power = d - len(str(lead))
        base = lead * 10**hi_power
        for j in range(6, hi_power):
            power = 10**j
            for mid in range(-99, 100):
                candidate = base + mid * power + tag
                yield candidate
                yield candidate - TAG_MODULUS


def patterns(pr):
    attempts = 0
    for candidate in pattern_candidates(pr):
        attempts += 1
        pair = pr.check(candidate)
        if pair:
            return {"pair": pair, "candidates_visited": attempts}
    return {"candidates_visited": attempts}


def public_gcd(pr):
    hints = []
    for index, prior in enumerate(pr.prior_products):
        g = math.gcd(pr.number, int(prior))
        if g in (1, pr.number):
            continue
        pair = pr.check(g)
        if pair:
            return {"pair": pair, "prior_index": index, "tested": index + 1}
        if g not in hints:
            hints.append(g)
    return {"partial_gcds": [str(g) for g in hints], "tested": len(pr.prior_products)}


def powers(values, high):
    """Generate each product of powers up to high, without materializing the list."""
    def visit(i, current):
        if i == len(values):
            yield current
            return
        f, count = values[i]
        for _ in range(count + 1):
            if current > high:
                break
            yield from visit(i + 1, current)
            current *= f
    return visit(0, 1)


def coefficients(n, base, balanced):
    digits = []
    while n:
        n, r = divmod(n, base)
        if balanced and r > base // 2:
            n += 1
            r -= base
        digits.append(r)
    return digits


def polynomial(pr):
    from flint import fmpz, fmpz_poly
    attempts = 0
    # High-degree random polynomials are a poor first choice. Prioritize
    # encodings with the fewest nonzero coefficients and fewest large limbs.
    views = []
    for k in range(1, pr.digits + 1):
        base = 10**k
        for balanced in (False, True):
            coeffs = coefficients(pr.number, base, balanced)
            if not 3 <= len(coeffs) <= 130:
                continue
            quality = (sum(bool(v) for v in coeffs), sum(abs(v).bit_length() for v in coeffs))
            views.append((quality, k, balanced, coeffs))
    for _, k, balanced, coeffs in sorted(views):
        base = 10**k
        attempts += 1
        scalar, polys = fmpz_poly(coeffs).factor()
        evals = [(abs(int(f(base))), int(e)) for f, e in polys]
        for v, _ in evals:
            pair = pr.check(v)
            if pair:
                return {"pair": pair, "block_digits": k, "balanced": balanced, "views": attempts}
        if len(evals) == 1 and evals[0][1] == 1 and abs(int(scalar)) == 1:
            continue
        pieces = [(v, e) for v, e in evals if v > 1]
        if abs(int(scalar)) > 1:
            pieces.extend((int(p), int(e)) for p, e in fmpz(abs(int(scalar))).factor())
        for v in powers(pieces, pr.hi):
            pair = pr.check(v)
            if pair:
                return {"pair": pair, "block_digits": k, "balanced": balanced, "views": attempts}
    return {"views": attempts}


def rational_fermat(pr):
    # For N = ab, (pa+qb)^2 - 4pqN = (pa-qb)^2, so an exact square
    # gives a trial factor via gcd. Include ratios beyond the forbidden ones.
    attempts = 0
    for q in range(1, 17):
        for p in range(q, min(160, 10*q) + 1):
            if math.gcd(p, q) != 1:
                continue
            t = 4*p*q*pr.number
            start = math.isqrt(t)
            if start*start < t:
                start += 1
            for s in range(start, start + 2048):
                attempts += 1
                diff = s*s - t
                r = math.isqrt(diff)
                if r*r != diff:
                    continue
                for term in (s-r, s+r):
                    pair = pr.check(math.gcd(term, pr.number))
                    if pair:
                        return {"pair": pair, "p": p, "q": q, "square_checks": attempts}
    return {"square_checks": attempts}


def flint_factor_and_enumerate(pr):
    from flint import fmpz
    chunks = [pr.number]
    for hint in pr.split_hints:
        new_chunks = []
        for n in chunks:
            g = math.gcd(n, int(hint))
            new_chunks.extend((g, n // g) if 1 < g < n else (n,))
        chunks = new_chunks
    factor_counts = Counter()
    for n in chunks:
        for p, e in fmpz(n).factor():
            factor_counts[int(p)] += int(e)
    factors = list(factor_counts.items())
    if not (all(e > 0 and fmpz(p).is_prime() for p, e in factors) and
            math.prod(p**e for p, e in factors) == pr.number):
        raise ValueError("factorization failed primality or product verification")
    # Coprimality forces each prime power wholly into one of the two operands.
    prime_powers = sorted(((p**e, 1) for p, e in factors), reverse=True)
    count = 0
    for a in powers(prime_powers, pr.sqrt):
        count += 1
        pair = pr.check(a)
        if pair:
            return {"pair": pair, "factor_count": len(factors), "partitions_visited": count,
                    "factorization_chunks": len(chunks)}
    return {"complete_no_pair_proof": True, "factor_count": len(factors), "partitions_visited": count,
            "factorization_chunks": len(chunks)}


WORKERS = {f.__name__: f for f in (public_gcd, patterns, polynomial, rational_fermat, flint_factor_and_enumerate)}


def supervise(public, start, priors=()):
    pr = Problem(public)
    deadline = start + TOTAL_SECONDS
    result = {"wall_cap_seconds": TOTAL_SECONDS, "concurrent_workers": 1,
              "flint_threads": 1, "public": public, "phases": [], "pairs": [],
              "status": "unresolved", "uniqueness": "unverified"}
    if (not pr.tag % 2 or not pr.number % 2 or
            not pr.lo**2 <= pr.number <= pr.hi**2):
        result["status"] = "infeasible_public_constraints"
    else:
        phases = (("public_gcd", 0.75),) + PHASES if priors else PHASES
        result["prior_public_products"] = list(priors)
        job = {**public, "prior_products": priors}
        for name, limit in phases:
            phase_start = time.monotonic()
            # Reserve headroom for killing the child, collecting it and emitting JSON.
            timeout = min(limit, deadline - phase_start - 0.08)
            if timeout <= 0:
                break
            record = {"technique": name, "budget_seconds": round(timeout, 5)}
            try:
                proc = subprocess.run(
                    [sys.executable, "-B", __file__, "--worker", name], input=json.dumps(job),
                    text=True, capture_output=True, timeout=timeout, check=True,
                    env={**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"},
                )
                details = json.loads(proc.stdout)
                if name == "public_gcd":
                    job["split_hints"] = details.get("partial_gcds", [])
                pair = details.pop("pair", None)
                if pair is not None:
                    if pr.check(int(pair[0])) != pair:
                        raise ValueError("failed to independently verify candidate")
                    result.update(pairs=[pair], status="verified_public_opening")
                if details.get("complete_no_pair_proof"):
                    result["status"] = "infeasible_complete_enumeration"
                record.update(status="hit" if pair else "finished", **details)
            except subprocess.TimeoutExpired:
                record["status"] = "timeout"
            except (subprocess.CalledProcessError, ValueError) as exc:
                record.update(status="error", message=str(exc))
            record["elapsed_seconds"] = round(time.monotonic() - phase_start, 5)
            result["phases"].append(record)
            if result["status"] != "unresolved":
                break
    result["elapsed_seconds"] = round(time.monotonic() - start, 5)
    return result


def main():
    start = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--public", type=Path)
    modes.add_argument("--worker", choices=WORKERS, help=argparse.SUPPRESS)
    parser.add_argument("--prior", action="extend", nargs="+", type=Path, default=[],
                        help="earlier public JSON file(s), each containing a product or a receipt")
    args = parser.parse_args()
    if args.worker:
        import flint
        flint.ctx.threads = 1
        reply = WORKERS[args.worker](Problem(json.load(sys.stdin)))
    else:
        obj = json.loads(args.public.read_text())
        public = {k: obj[k] for k in ("digits", "product", "tag")}
        if "style" in obj:
            public["style"] = obj["style"]
        priors = []
        for path in args.prior:
            previous = json.loads(path.read_text())
            value = previous["product"] if isinstance(previous, dict) else previous
            if not re.fullmatch(r"[1-9][0-9]*", str(value)):
                parser.error(f"expected a positive decimal product in {path}")
            priors.append(str(value))
        reply = supervise(public, start, priors)
    print(json.dumps(reply, separators=(",", ":")))


if __name__ == "__main__":
    main()
