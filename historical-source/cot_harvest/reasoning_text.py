"""Collect exposed reasoning.text parts and a deduplicated reading copy."""

from __future__ import annotations

import time

from .codex import _quality
from .providers import OpenRouterProvider
from .summary import CONTINUATIONS, _Collector


def _texts(details) -> list[str]:
    return [d["text"] for d in (details or [])
            if d.get("type") == "reasoning.text" and isinstance(d.get("text"), str)]


def harvest_text(provider: OpenRouterProvider, task: str, turns: int = 6,
                 log=print, raw_sink=None) -> dict:
    t0 = time.time()
    col = _Collector("reasoning_details[reasoning.text].text", raw_sink)
    try:
        resp = provider.donor_call(task)
    except Exception as e:  # noqa: BLE001
        return {"mode": "reasoning_text", "error": type(e).__name__}
    got = _texts(resp.reasoning_details)
    per_turn = [col.add_parts(got, "\n")]
    if not any(got):
        return {"mode": "reasoning_text", "error": "no reasoning.text",
                "raw_text_turns": col.raw_text_turns}
    answer = resp.text or ""
    chain = [{"role": "user", "content": task},
             {"role": "assistant", "content": answer,
              "reasoning_details": resp.reasoning_details}]
    for i in range(1, max(1, turns)):
        chain.append({"role": "user",
                      "content": CONTINUATIONS[(i - 1) % len(CONTINUATIONS)]})
        try:
            resp = provider.donor_turn(chain)
        except Exception as e:  # noqa: BLE001
            log(f"  turn {i + 1} failed ({type(e).__name__})")
            break
        per_turn.append(col.add_parts(_texts(resp.reasoning_details), "\n"))
        answer = resp.text or answer
        chain.append({"role": "assistant", "content": answer,
                      "reasoning_details": resp.reasoning_details})
    raw_chars = [sum(map(len, t["parts"])) for t in col.raw_text_turns]
    quality = _quality(col.text, answer)
    quality["dedupe_ratio"] = round(len(col.text) / max(1, sum(raw_chars)), 3)
    return {
        "mode": "reasoning_text",
        "donor": provider.model,
        "summary_trace": col.text,
        "raw_text_turns": col.raw_text_turns,
        "raw_chars_per_turn": raw_chars,
        "summary_chars": len(col.text),
        "new_chars_per_turn": per_turn,
        "quality": quality,
        "final_answer": answer,
        "cost_usd": round(resp.cost or 0.0, 6),
        "elapsed_s": round(time.time() - t0, 1),
        "caveat": "Original reasoning.text parts in raw_text_turns, deduplicated reading copy in summary_trace.",
    }
