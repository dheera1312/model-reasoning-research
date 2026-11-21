"""Check published eight-item bin claims by enumerating all possible class orders.

Run with Python 3. Distances use integer decimetres internally. In every fixture,
all four items of a class share a pickup coordinate, so their identities are
interchangeable. Straight-line travel is the only cost. The robot starts at 0.
The crossed-pickup fixture comes from Carbon's saved answer. The other fixtures
are evaluator-created controls. They do not represent additional model calls.
"""

from itertools import combinations


def orders():
    for fragile_positions in combinations(range(8), 4):
        yield "".join("F" if i in fragile_positions else "S" for i in range(8))


def distance(order, trips, return_to_table):
    position = 0
    total = 0
    for item in order:
        pickup, bin_position = trips[item]
        total += abs(position - pickup) + abs(pickup - bin_position)
        position = bin_position
    if return_to_table:
        total += abs(position)
    return total


def main():
    # (pickup coordinate, bin coordinate) in decimetres.
    crossed = {"F": (8, -50), "S": (-8, 50)}
    near_own_bin = {"F": (-8, -50), "S": (8, 50)}
    common_pickup = {"F": (0, -50), "S": (0, 30)}
    cases = [
        ("Carbon's worked layout", crossed, False, (862, 766, 766, 2)),
        ("Pickup sides reversed", near_own_bin, False, (654, 750, 654, 2)),
        ("Common pickup, stop at last bin", common_pickup, False, (610, 610, 590, 35)),
        ("Common pickup, return to table", common_pickup, True, (640, 640, 640, 70)),
    ]
    print("Layout | fragile-first batch | F-first alternating | minimum | optimal orders")
    for label, trips, return_to_table, expected in cases:
        costs = {order: distance(order, trips, return_to_table) for order in orders()}
        assert len(costs) == 70
        minimum = min(costs.values())
        count = sum(value == minimum for value in costs.values())
        actual = (costs["FFFFSSSS"], costs["FSFSFSFS"], minimum, count)
        assert actual == expected, (label, actual, expected)
        print(f"{label} | {actual[0]/10:g} m | {actual[1]/10:g} m | "
              f"{minimum/10:g} m | {count}/70")


if __name__ == "__main__":
    main()
