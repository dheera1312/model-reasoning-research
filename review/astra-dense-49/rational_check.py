"""Post-hoc, public-only search over normalized decimal expansions of small fractions.

Run with --public <public.json>. All candidate pairs use the frozen dense buyer verifier.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import time

from buyer_dense import Problem, TAG_MODULUS


MAX_NUMERATOR = 64
MAX_DENOMINATOR = 2048
OFFSET_RADIUS = 128
SUFFIX_BLOCK_RADIUS = 2
TIME_LIMIT_SECONDS = 30.0


def decimal_center(numerator, denominator, digits):
    """First digits of the positive rational, omitting decimal point and leading zeros."""
    exponent = digits + len(str(denominator)) - len(str(numerator))
    scaled = numerator * 10**exponent
    lower = denominator * 10**(digits - 1)
    while scaled >= 10 * lower:
        scaled //= 10
        exponent -= 1
    while scaled < lower:
        scaled *= 10
        exponent += 1
    return scaled // denominator, exponent


def offsets(radius):
    yield 0
    for k in range(1, radius + 1):
        yield k
        yield -k


def solve(public):
    start = time.perf_counter()
    pr = Problem(public)
    centers = set()
    attempts = 0
    fractions = 0
    found = None
    status = 'exhausted'
    small_offsets = tuple(offsets(OFFSET_RADIUS))
    suffix_offsets = tuple(offsets(SUFFIX_BLOCK_RADIUS))
    for denominator in range(1, MAX_DENOMINATOR + 1):
        for numerator in range(1, min(MAX_NUMERATOR, denominator) + 1):
            if time.perf_counter() - start >= TIME_LIMIT_SECONDS:
                status = 'time_limit'
                break
            if math.gcd(numerator, denominator) != 1:
                continue
            fractions += 1
            center, exponent = decimal_center(numerator, denominator, pr.digits)
            if center in centers:
                continue
            centers.add(center)
            # An unknown suffix is relevant for the larger factor. For the
            # smaller factor the public six-digit tag rules out all other offsets.
            tagged = center - center % TAG_MODULUS + pr.tag
            candidates = ((tagged + k * TAG_MODULUS, 'public tag alignment') for k in suffix_offsets)
            for group in [candidates, ((center + delta, 'small offset') for delta in small_offsets)]:
                for value, family in group:
                    if not pr.lo <= value <= pr.hi or not value % 2:
                        continue
                    if value <= pr.sqrt and value % TAG_MODULUS != pr.tag:
                        continue
                    attempts += 1
                    pair = pr.check(value)
                    if pair:
                        found = {
                            'pair': pair, 'matched_factor': 'smaller' if int(pair[0]) == value else 'larger',
                            'numerator': numerator, 'denominator': denominator, 'scale_exponent': exponent,
                            'floor_value': str(center), 'offset': value - center, 'construction': family,
                            'formula': f'floor({numerator} * 10^{exponent} / {denominator}) + ({value-center})',
                        }
                        status = 'verified_public_opening'
                        break
                if found:
                    break
            if found:
                break
        if status != 'exhausted':
            break
    return {
        'status': status, 'public': public, 'opening': found, 'elapsed_seconds': round(time.perf_counter() - start, 6),
        'reduced_fractions_considered': fractions, 'distinct_centers': len(centers),
        'candidates_passing_size_parity_and_suffix_prefilters': attempts,
        'bounds': {'numerator_max': MAX_NUMERATOR, 'denominator_max': MAX_DENOMINATOR,
                   'numerator_at_most_denominator': True, 'offset_radius': OFFSET_RADIUS,
                   'suffix_block_radius': SUFFIX_BLOCK_RADIUS, 'time_limit_seconds': TIME_LIMIT_SECONDS},
        'solver_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'dense_verifier_sha256': hashlib.sha256(Path(__file__).with_name('buyer_dense.py').read_bytes()).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--public', type=Path, required=True)
    args = parser.parse_args()
    data = json.loads(args.public.read_text())
    public = {k: data[k] for k in ('digits', 'style', 'product', 'tag')}
    print(json.dumps(solve(public), indent=2))


if __name__ == '__main__':
    main()
