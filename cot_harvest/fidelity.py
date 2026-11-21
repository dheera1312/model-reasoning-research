"""Fidelity proxies for extracted candidates (EchoCoT-style).

We can't see the true hidden CoT, so we score each candidate against the
signals providers DO report: reasoning-token count (length fidelity) and
thought summaries (textual coverage) when available.
"""

from __future__ import annotations

import re

_WORD = re.compile(r"[A-Za-z0-9_]+")


def est_tokens(text: str) -> int:
    """Rough token estimate (~4 chars/token for English/math text)."""
    return max(1, len(text) // 4)


def length_error(candidate_text: str, reported_reasoning_tokens: int | None) -> float | None:
    """|candidate/target - 1|. None if no reported target."""
    if not reported_reasoning_tokens or reported_reasoning_tokens <= 0:
        return None
    return abs(est_tokens(candidate_text) / reported_reasoning_tokens - 1.0)


def summary_token_recall(candidate_text: str, summaries: list[str]) -> float | None:
    """Fraction of summary word-tokens covered by the candidate."""
    if not summaries:
        return None
    summary_words = set()
    for s in summaries:
        summary_words.update(w.lower() for w in _WORD.findall(s))
    if not summary_words:
        return None
    cand_words = {w.lower() for w in _WORD.findall(candidate_text)}
    return len(summary_words & cand_words) / len(summary_words)
