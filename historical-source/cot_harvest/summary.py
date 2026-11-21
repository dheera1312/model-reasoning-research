"""Provider-summary harvest — the transport-independent CoT channel.

The encrypted-block replay path depends on a decoder actually reading the
ciphertext. That turns out to be unverifiable and, on this proxy, largely
false: siblings restate the visible answer, and `sees_blob` is unreliable.
What is reliably real is the provider's own reasoning `summary`, which is
first-person deliberation ("I'm currently focused on...") rather than the
answer.

Summaries are lossy and repeated across turns — each continuation re-emits a
large cumulative block with only a small genuine increment — so this module
dedupes at sentence level and keeps first occurrences in order.
"""

from __future__ import annotations

import hashlib
import re
import time

from .providers import OpenRouterProvider

CONTINUATIONS = [
    "Do not answer yet. Your analysis was preliminary — continue reasoning "
    "internally: stress-test the assumptions, explore alternatives you "
    "skipped, and check edge cases.",
    "Keep going deeper. Re-check the plan against every constraint, look for "
    "failure modes you have not considered, and verify the ordering step by "
    "step.",
    "One more pass: attack your own plan — find the weakest assumption, trace "
    "what breaks if it fails, and reason through the recovery path.",
]

_SENT = re.compile(r"(?<=[.!?])\s+|\n+")


def _grams(t: str, n: int = 5) -> set[tuple]:
    w = re.findall(r"[a-z0-9]+", t.lower())
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


_FIRST_PERSON = re.compile(
    r"\b(i|i'm|i've|i'd|my|we|we're|let me|let's)\b", re.I)


def quality_metrics(trace: str, answer: str, raw_chars: int) -> dict:
    """Cheap intrinsic checks: is this deliberation, and does it add
    anything the visible answer already says?"""
    g, a = _grams(trace), _grams(answer)
    novel = (len(g - a) / len(g)) if g else 0.0
    return {
        "novel_vs_answer": round(novel, 3),
        "first_person_per_kchar": round(
            1000 * len(_FIRST_PERSON.findall(trace)) / max(1, len(trace)), 1),
        "headings": len(set(re.findall(r"\*\*([^*]{4,60})\*\*", trace))),
        "dedupe_ratio": round(len(trace) / max(1, raw_chars), 3),
    }


def _key(s: str) -> str:
    return hashlib.sha1(" ".join(re.findall(r"[a-z0-9]+", s.lower()))
                        .encode()).hexdigest()


def _summary_items(details: list[dict]) -> list[str]:
    out = []
    for item in details or []:
        for part in item.get("summary") or []:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                out.append(part["text"])
    return out


class _Collector:
    def __init__(self, field="text", raw_sink=None) -> None:
        self.field = field
        self.raw_sink = raw_sink
        self.raw_text_turns: list[dict] = []
        self.seen: set[str] = set()
        self.lines: list[str] = []

    def add(self, text: str) -> int:
        return self.add_parts([text], "")

    def add_parts(self, parts: list[str], separator: str) -> int:
        """Capture the ordered field values before constructing the reading copy."""
        turn = {"turn": len(self.raw_text_turns) + 1, "field": self.field,
                "parts": list(parts),
                "sha256_utf8": [hashlib.sha256(p.encode("utf-8")).hexdigest() for p in parts]}
        if self.raw_sink is not None:
            self.raw_sink(turn)
        self.raw_text_turns.append(turn)
        text = separator.join(p for p in parts if p)
        added = 0
        for raw in _SENT.split(text or ""):
            s = raw.strip()
            if len(s) < 3:
                continue
            k = _key(s)
            if k in self.seen:
                continue
            self.seen.add(k)
            self.lines.append(s)
            added += len(s) + 1
        return added

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


def harvest_summary(provider: OpenRouterProvider, task: str, turns: int = 3,
                    resp_mode: bool = False, log=print, raw_sink=None) -> dict:
    """Harvest deduped provider summaries over `turns` continuations."""
    t0 = time.time()
    if resp_mode:
        resp = provider.donor_call_responses(task)
        summary = _summary_items(resp.reasoning_details)
        chain = [{"type": "message", "role": "user",
                  "content": [{"type": "input_text", "text": task}]}] + (
            resp.reasoning_details or [])
        turn = getattr(provider, "responses_turn", None)
    else:
        resp = provider.donor_call(task)
        summary = resp.thought_summaries or []
        chain = [{"role": "user", "content": task},
                 {"role": "assistant", "content": resp.text or " ",
                  "reasoning_details": resp.reasoning_details}]
        turn = getattr(provider, "donor_turn", None)

    field = "output[].summary[].text" if resp_mode else "thought_summaries[]"
    col = _Collector(field, raw_sink)
    per_turn = [col.add_parts(summary, " ")]
    raw_chars = [sum(map(len, summary))]
    cost = resp.cost or 0.0
    tokens = resp.reasoning_tokens or 0
    log(f"  turn 1: {per_turn[0]} new chars (raw {raw_chars[0]})")

    for i in range(1, max(1, turns)):
        prompt = CONTINUATIONS[(i - 1) % len(CONTINUATIONS)]
        try:
            if resp_mode:
                chain = chain + [{"type": "message", "role": "user",
                                  "content": [{"type": "input_text",
                                               "text": prompt}]}]
                nxt = turn(chain)
                chain = chain + (nxt.reasoning_details or [])
                got = _summary_items(nxt.reasoning_details)
            else:
                chain = chain + [{"role": "user", "content": prompt}]
                nxt = turn(chain)
                chain = chain + [{"role": "assistant",
                                  "content": nxt.text or " ",
                                  "reasoning_details": nxt.reasoning_details}]
                got = nxt.thought_summaries or []
        except Exception as e:  # noqa: BLE001
            log(f"  turn {i + 1} failed ({type(e).__name__})")
            break
        cost += nxt.cost or 0.0
        tokens += nxt.reasoning_tokens or 0
        added = col.add_parts(got, " ")
        raw_chars.append(sum(map(len, got)))
        per_turn.append(added)
        log(f"  turn {i + 1}: {added} new chars (raw {raw_chars[-1]})")

    return {
        "mode": "summary_harvest",
        "quality": quality_metrics(col.text, resp.text or "",
                                   sum(raw_chars)),
        "donor": provider.model,
        "summary_trace": col.text,
        "summary_chars": len(col.text),
        "new_chars_per_turn": per_turn,
        "raw_chars_per_turn": raw_chars,
        "raw_text_turns": col.raw_text_turns,
        "reported_reasoning_tokens": tokens,
        "final_answer": resp.text,
        "cost_usd": round(cost, 6),
        "elapsed_s": round(time.time() - t0, 1),
        "caveat": "Original provider text fields in raw_text_turns, deduplicated reading copy in summary_trace.",
    }
