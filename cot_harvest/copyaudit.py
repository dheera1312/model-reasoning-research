"""Copy audit: how much of a generated trace is actually supported by the
provider's own reasoning text.

Splits the trace into sentences, then checks for a >=6-word verbatim run in
the reference. Unspported sentences are invention. Returns a copy rate so
traces can be filtered instead of trusted wholesale.
"""

from __future__ import annotations

import re

N = 6


def _words(t: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", t.lower())


def _grams(words: list[str], n: int = N) -> set[tuple]:
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


def copy_rate(trace: str, reference: str) -> dict:
    ref = _grams(_words(reference))
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", trace) if s.strip()]
    if not sents:
        return {"sentences": 0, "supported": 0, "rate": 0.0, "unsupported": []}
    bad = [s for s in sents if not (_grams(_words(s)) & ref)]
    return {
        "sentences": len(sents),
        "supported": len(sents) - len(bad),
        "rate": round((len(sents) - len(bad)) / len(sents), 3),
        "unsupported": bad,
    }
