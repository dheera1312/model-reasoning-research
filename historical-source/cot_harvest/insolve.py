"""In-solve structured capture.

The solving call requests a scratchpad and an answer. OpenRouter may also
return typed plaintext reasoning parts outside that structured output.
"""

from __future__ import annotations

import json
import os
import re
import time

from .codex import _quality
from .codex import stream as codex_stream
from .codex import _msg as codex_msg
from .pad import _parse
from .providers import OpenRouterProvider
from .reasoning_text import _texts

SCHEMA_BODY = {
    "type": "object",
    "properties": {"scratchpad": {"type": "string", "minLength": int(os.environ.get("INSOLVE_FLOOR", 1500))},
                   "answer": {"type": "string", "minLength": 2500}},
    "required": ["scratchpad", "answer"], "additionalProperties": False}

PROMPT = ("Solve this. Think inside `scratchpad` as working memory — uncertainties, "
          "options weighed, numbers and units, what would change your mind; not a "
          "report. Then write the COMPLETE deliverable in `answer`, as full as you "
          "would normally answer.\n\n")


def _result(task: str, scratch: str, answer: str, t0: float,
            cost: float | None = None) -> dict:
    return {
        "mode": "insolve",
        "donor": "",
        "summary_trace": scratch,
        "summary_chars": len(scratch),
        "final_answer": answer,
        "quality": _quality(scratch, answer),
        "cost_usd": round(cost or 0.0, 6),
        "elapsed_s": round(time.time() - t0, 1),
        "caveat": "first-generation reasoning from the solving call, "
                  "structured; not a hidden-buffer transcript",
    }


def harvest_insolve(provider: OpenRouterProvider, task: str, log=print) -> dict:
    t0 = time.time()
    fmt = {"type": "json_schema",
           "json_schema": {"name": "solve", "strict": True,
                           "schema": SCHEMA_BODY}}
    resp = provider.raw_chat([{"role": "user", "content": PROMPT + task}],
                             max_tokens=14000, response_format=fmt)
    scratch, answer = _parse(resp.text, strict=True)
    result = _result(task, scratch, answer, t0, resp.cost)
    result["provider_reasoning_text_parts"] = _texts(resp.reasoning_details)
    return result


def harvest_insolve_codex(task: str, model: str = 'gpt-6-astra',
                          log=print) -> dict:
    t0 = time.time()
    fmt = {"type": "json_schema", "name": "solve", "strict": True,
           "schema": SCHEMA_BODY}
    _, raw = codex_stream(model, [codex_msg('user', PROMPT + task)],
                          effort='high', fmt=fmt, timeout=900)
    scratch, answer = _parse(raw, strict=True)
    return _result(task, scratch, answer, t0)


def _unused() -> None:  # keep json imported for callers
    json.dumps({})
