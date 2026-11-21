"""Native Gemini transport (Google AI Studio).

OpenRouter credits are finite; the AI Studio key is independent. Native
`include_thoughts` returns thought parts, and a `chats` session preserves the
thought signatures server-side, so later prompts continue the same provider chat.
The returned fields are public summaries.
"""

from __future__ import annotations

import os
import time

from google import genai
from google.genai import types as T

from .collector import _Collector
from .metrics import quality_metrics

# Keep the original sequence of public-answer critiques for this native-chat variant.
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

def _api_key() -> str:
    try:
        return os.environ["GOOGLE_API_KEY"]
    except KeyError as error:
        raise RuntimeError("Set GOOGLE_API_KEY for the native Google SDK") from error


def _thoughts(resp) -> list[str]:
    parts = getattr(resp.candidates[0].content, "parts", None) or []
    return [p.text for p in parts
            if getattr(p, "thought", False) and isinstance(p.text, str)]


def _answer(resp) -> str:
    parts = getattr(resp.candidates[0].content, "parts", None) or []
    return "\n".join(p.text for p in parts
                     if not getattr(p, "thought", False) and p.text)


def _send(chat, text, tries=4):
    last = None
    for k in range(tries):
        try:
            return chat.send_message(text)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(5 * (k + 1))
    raise last


def harvest_thoughts(task: str, model: str, turns: int = 8,
                     level: str = "high", log=print, raw_sink=None) -> dict:
    t0 = time.time()
    client = genai.Client(api_key=_api_key())
    cfg = T.GenerateContentConfig(
        thinking_config=T.ThinkingConfig(include_thoughts=True,
                                         thinking_level=level))
    chat = client.chats.create(model=model, config=cfg)
    col = _Collector("candidates[0].content.parts[thought].text", raw_sink)
    try:
        resp = _send(chat, task)
    except Exception as e:  # noqa: BLE001
        return {"mode": "native_thoughts", "error": type(e).__name__}
    per_turn = [col.add_parts(_thoughts(resp), "\n")]
    answer = _answer(resp)
    log(f"  turn 1: {per_turn[0]} new chars")
    for i in range(1, max(1, turns)):
        try:
            resp = _send(chat, CONTINUATIONS[(i - 1) % len(CONTINUATIONS)])
        except Exception as e:  # noqa: BLE001
            log(f"  turn {i + 1} failed ({type(e).__name__})")
            break
        per_turn.append(col.add_parts(_thoughts(resp), "\n"))
        answer = _answer(resp) or answer
        log(f"  turn {i + 1}: {per_turn[-1]} new chars")
    return {
        "mode": "native_thoughts",
        "donor": model,
        "summary_trace": col.text,
        "raw_text_turns": col.raw_text_turns,
        "summary_chars": len(col.text),
        "quality": quality_metrics(col.text, answer, sum(per_turn)),
        "new_chars_per_turn": per_turn,
        "final_answer": answer,
        "elapsed_s": round(time.time() - t0, 1),
        "caveat": "native thought parts, state-conditioned; sanitised, lossy",
    }
