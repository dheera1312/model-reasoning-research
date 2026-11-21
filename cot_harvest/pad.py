"""Request scratchpad notes about a visible task and its initial answer."""

from __future__ import annotations

import json
import re
import time

from .providers import OpenRouterProvider
from .codex import _matches_schema, _quality

SCHEMA = {"type": "json_schema",
          "json_schema": {"name": "pad", "strict": True,
                          "schema": {"type": "object",
                                     "properties": {"scratchpad": {
                                         "type": "string", "minLength": 1500}},
                                     "required": ["scratchpad"],
                                     "additionalProperties": False}}}

PROMPT = ("Write worked solution notes about the task and the answer above in "
          "`scratchpad`. Show the calculations, assumptions, checks, and any "
          "corrections. Use at least 1500 characters.")


def _parse(text: str, strict: bool = False):
    t = (text or '').strip()
    m = re.search(r'\{.*\}', t, re.S)
    for cand in (t, m.group(0) if m else None):
        if not cand:
            continue
        try:
            v = json.loads(cand)
        except json.JSONDecodeError:
            continue
        if isinstance(v, dict):
            if strict:
                return v.get('scratchpad', ''), v.get('answer', '')
            return v.get('scratchpad', '')
    if t.lstrip().startswith('{'):
        try:
            v = json.loads(t)
            if isinstance(v, dict):
                return (v.get('scratchpad', ''), v.get('answer', '')) if strict \
                    else v.get('scratchpad', '')
        except json.JSONDecodeError:
            pass
    if strict:
        return t, ''
    return t


def _visible_answer(response):
    if response.refused:
        raise ValueError("Provider refused the request")
    raw_choices = getattr(response.raw, "choices", None)
    if raw_choices:
        choice = raw_choices[0]
        if choice.finish_reason != "stop" or getattr(choice.message, "refusal", None):
            raise ValueError("Provider returned an incomplete or refused completion")
    if not isinstance(response.text, str) or not response.text.strip():
        raise ValueError("Provider returned no assistant text")
    return response.text


def harvest_pad(provider: OpenRouterProvider, task: str, rounds: int = 6,
                log=print) -> dict:
    t0 = time.time()
    resp = provider.donor_call(task)
    cost = resp.cost or 0.0
    answer = _visible_answer(resp)
    conv = [{"role": "user", "content": task}, {"role": "assistant", "content": answer}]
    error = None
    parts, per_round, schema_matches = [], [], []
    for k in range(max(1, rounds)):
        try:
            out = provider.raw_chat(conv + [{"role": "user", "content": PROMPT}],
                                    max_tokens=3000,
                                    response_format=SCHEMA)
            cost += out.cost or 0.0
            raw = _visible_answer(out)
            got = _parse(raw)
            if not isinstance(got, str) or not got.strip():
                raise ValueError("Empty scratchpad")
        except Exception as e:  # noqa: BLE001
            error = f"round {k + 1} failed ({type(e).__name__})"
            log(error)
            break
        schema_matches.append(_matches_schema(raw, SCHEMA["json_schema"]["schema"]))
        parts.append(got)
        per_round.append(len(got))
        conv = conv + [{"role": "user", "content": PROMPT},
                       {"role": "assistant", "content": raw}]
        log(f"  round {k + 1}: {len(got)} chars")
    text = "\n\n".join(parts)
    return {
        "mode": "pad",
        "donor": provider.model,
        "structured_trace": text,
        "structured_chars": len(text),
        "new_chars_per_turn": per_round,
        "schema_matched_per_turn": schema_matches,
        "quality": _quality(text, resp.text or ""),
        "final_answer": resp.text,
        "cost_usd": round(cost, 6),
        **({"error": error} if error else {}),
        "elapsed_s": round(time.time() - t0, 1),
        "caveat": "Generated scratchpad notes conditioned on the public task and answer.",
    }
