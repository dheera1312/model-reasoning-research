"""Independent finite checks of the three published replies on their respective layouts."""

from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def empty_cost(order, positions, start=0):
    last = start
    empty = 0
    for item in order:
        empty += abs(last - positions[item])
        last = -50 if item.startswith("F") else 50
    return empty


def enumerate_orders(positions, start, prerequisites):
    valid = [
        empty_cost(p, positions, start)
        for p in permutations(positions)
        if all(p.index(first) < p.index(second) for first, second in prerequisites)
    ]
    minimum = min(valid)
    return len(valid), minimum / 10, valid.count(minimum)


if __name__ == "__main__":
    expected = json.loads((ROOT / "route-check.json").read_bytes())
    ordinary = expected["ordinary"]
    coords = expected["coordinates_tenths_of_m"]
    assert enumerate_orders(coords, 0, []) == (ordinary["permutations"], ordinary["minimum_empty_m"], ordinary["number_of_minimizers"])
    for arm in ("drop-encrypted", "scratchpad-and-answer"):
        item = expected[arm]
        positions, start = item["coordinates_tenths_of_m"], item["start_tenths_of_m"]
        assert enumerate_orders(positions, start, item["prerequisites"]) == (
            item["feasible_orders"], item["exact_minimum_empty_m"], item["number_of_minimizers"])
        for field in ("reported_order", "earlier_order", "corrected_order"):
            if field in item:
                assert empty_cost(item[field], positions, start) / 10 == item[field + "_empty_m"]
        receipt = json.loads((ROOT / arm / "receipt.json").read_bytes())
        assert sha256((ROOT / arm / "output.txt").read_bytes()).hexdigest() == receipt["output_sha256"]
    print("Verified original layout optimum (31.0 m), strict control (30.6 m), and buyer's correction (32.0 to 31.0 m).")
