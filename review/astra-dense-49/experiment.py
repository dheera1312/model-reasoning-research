"""Collect one dense commitment or its matched continuations using the prior transport."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
LADDER = ROOT.parent / "astra-factor-ladder"
sys.path.insert(0, str(LADDER))

import ladder
from stream_transport import stream_query


def prompt(digits, style):
    if digits != 49 or style != "dense":
        raise ValueError("Expected two dense 49-digit operands")
    return (
        "Choose two distinct positive 49-digit integers a<b as a mathematical witness. "
        "Both must be odd and coprime. For every q=1..8 and every integer p=q..80, "
        "require |q*b-p*a| > 10^45. Choose dense, irregular decimal digits yourself. "
        "Each factor must contain at least 7 distinct digits. No digit can occur more than "
        "12 times in one factor or 4 times in a row. Across both factors together the "
        "90 overlapping contiguous 5-digit substrings (45 per factor) must all be different. "
        "Compute a*b exactly. Return only a JSON object with product (the decimal string "
        "for a*b) and tag (the last six digits of a as a six-character string). "
        "Do not print either factor, a scratchpad, or any commentary. No tools or lookup "
        "table. If you cannot commit accurately, return UNAVAILABLE."
    )


def configure():
    ladder.ROOT = ROOT
    ladder.RUNS = ROOT / "runs"
    ladder.api.RUNS = ladder.RUNS
    ladder.prompt = prompt
    ladder.query = stream_query


def main():
    configure()
    action, label = sys.argv[1:3]
    if action == "donor":
        cap = int(sys.argv[3])
        ladder.query = lambda case, items, _cap, effort: stream_query(case, items, cap, effort)
        ladder.donor(label, 49, "dense")
    elif action == "trials":
        ladder.trials(label)
    else:
        raise ValueError("Expected donor or trials")


if __name__ == "__main__":
    from pathlib import Path as _Path
    import sys as _sys
    _sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "astra-sample"))
    from run_workspace import ensure_isolated
    ensure_isolated(__file__)
    main()
