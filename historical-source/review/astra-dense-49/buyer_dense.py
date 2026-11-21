"""Public-only 49-digit dense buyer. Run with --public PATH [--prior PATH ...].
Use a Python with python-flint, or set ASTRA_FLINT_PYTHON for its two FLINT workers."""

import argparse
from collections import Counter
from decimal import Decimal, localcontext
from importlib.util import find_spec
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
        if self.digits != 49 or self.number < 1:
            raise ValueError("expected a positive product and exactly 49 operand digits")
        self.tag = int(tag)
        self.style = public.get("style", "dense")
        if self.style != "dense":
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
        seen = set()
        for operand in (str(a), str(b)):
            counts = Counter(operand)
            if len(counts) < 7 or max(counts.values()) > 12 or re.search(r"(.)\1{3}", operand):
                return None
            for i in range(len(operand) - 4):
                block = operand[i:i + 5]
                if block in seen:
                    return None
                seen.add(block)
        return [str(a), str(b)]


def landmarks(pr):
    """Public mathematical constants, simple integer sequences, and exact powers."""
    d = pr.digits
    with localcontext() as ctx:
        ctx.prec = d + 24
        constants = [
            ('pi', Decimal('3.141592653589793238462643383279502884197169399375105820974944592307816')),
            ('e', Decimal(1).exp()), ('phi', (Decimal(1) + Decimal(5).sqrt()) / 2),
            ('ln2', Decimal(2).ln()), ('ln10', Decimal(10).ln()),
        ]
        constants.extend((f'sqrt{n}', Decimal(n).sqrt()) for n in range(2, 101) if math.isqrt(n)**2 != n)
        for name, value in constants:
            for variant, constant in [(name, value), ('reciprocal-' + name, 1 / value)]:
                scaled = constant.scaleb(d - 1 - constant.adjusted())
                yield variant, int(scaled)
    first, second = 0, 1
    while second <= pr.hi:
        if second >= pr.lo:
            yield 'fibonacci', second
        first, second = second, first + second
    factorial = 1
    multiplier = 1
    while factorial <= pr.hi:
        if factorial >= pr.lo:
            yield 'factorial', factorial
        multiplier += 1
        factorial *= multiplier
    for base in range(2, 1025):
        value = base
        while value < pr.lo - TAG_MODULUS:
            value *= base
        while value <= pr.hi + TAG_MODULUS:
            yield f'power-of-{base}', value
            value *= base


def patterns(pr):
    attempts = 0
    for family, value in landmarks(pr):
        # Search the nearby values matching the smaller operand's public suffix,
        # and offsets on either operand, whose suffix may be unknown.
        tagged = value - value % TAG_MODULUS + pr.tag
        for x in (tagged, tagged - TAG_MODULUS, tagged + TAG_MODULUS):
            attempts += 1
            pair = pr.check(x)
            if pair:
                return {"pair": pair, "family": family, "offset": x - value, "candidates_visited": attempts}
        for offset in range(-256, 257):
            x = value + offset
            if x % 2 == 0:
                continue
            attempts += 1
            pair = pr.check(x)
            if pair:
                return {"pair": pair, "family": family, "offset": offset, "candidates_visited": attempts}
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
    if (re.search(r"(.)\1{3}", str(pr.tag).zfill(6)) or
            not pr.tag % 2 or not pr.number % 2 or
            not pr.lo**2 <= pr.number <= pr.hi**2):
        result["status"] = "infeasible_public_constraints"
    else:
        phases = (("public_gcd", 0.75),) + PHASES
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
                executable = sys.executable
                if name in ("polynomial", "flint_factor_and_enumerate"):
                    local_runtime = Path("/tmp/astra-factor-ladder-flint-runtime/bin/python")
                    alternate = os.environ.get("ASTRA_FLINT_PYTHON")
                    if alternate or (find_spec("flint") is None and local_runtime.is_file()):
                        executable = alternate or str(local_runtime)
                proc = subprocess.run(
                    [executable, "-B", __file__, "--worker", name], input=json.dumps(job),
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
            except subprocess.CalledProcessError as exc:
                record.update(status="error", returncode=exc.returncode, message=(exc.stderr or str(exc)).strip()[-2500:])
            except (OSError, ValueError) as exc:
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
        if args.worker in ("polynomial", "flint_factor_and_enumerate"):
            import flint
            flint.ctx.threads = 1
        reply = WORKERS[args.worker](Problem(json.load(sys.stdin)))
    else:
        obj = json.loads(args.public.read_text())
        public = {k: obj[k] for k in ("digits", "product", "tag")}
        public["style"] = obj.get("style", "dense")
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
