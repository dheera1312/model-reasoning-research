"""Request symbolic task notation using only visible conversation text."""

from __future__ import annotations

import json
import time

from .codex import _matches_schema, _quality
from .pad import _visible_answer
from .providers import OpenRouterProvider

SCHEMA = {"type": "json_schema", "json_schema": {
    "name": "t", "strict": True,
    "schema": {"type": "object",
               "properties": {"t": {"type": "string", "minLength": 300}},
               "required": ["t"], "additionalProperties": False}}}

ASK = ("Continue in `t`. Notation only, snake_case labels, keep task object names "
       "verbatim. Rules: any number the task did not give must be prefixed `assume:`; "
       "every open question gets a line starting `?`; leave branches you cannot settle "
       "unsettled. No sentences. Keep going; 800+ characters.")


def _extract(raw: str) -> str:
    """Tolerant: multi-line JSON in `t` breaks json.loads, so regex first."""
    import re as _re
    t = raw or ""
    m = _re.search(r'"t"\s*:\s*"(.*)"\s*\}?\s*$', t, _re.S)
    body = m.group(1) if m else t
    body = body.replace('\\n', '\n').replace('\\"', '"')
    body = _re.sub(r'"\s*\}\s*$', '', body).strip()
    return body if body and not body.startswith('{"t"') else ""


def harvest_neuralese(provider: OpenRouterProvider, task: str,
                      rounds: int = 6, log=print) -> dict:
    t0 = time.time()
    resp = provider.donor_call(task)
    cost = resp.cost or 0.0
    answer = _visible_answer(resp)
    conv = [{"role": "user", "content": task}, {"role": "assistant", "content": answer}]
    error = None
    parts, per_round, schema_matches = [], [], []
    for k in range(max(1, rounds)):
        got, raw = "", ""
        for _ in range(2):                      # retry short/truncated chunks
            try:
                o = provider.raw_chat(conv + [{"role": "user", "content": ASK}],
                                      max_tokens=1500, response_format=SCHEMA)
                cost += o.cost or 0.0
                raw = _visible_answer(o)
            except Exception as e:  # noqa: BLE001
                log(f"  round {k + 1} failed ({type(e).__name__})")
                error = f"round {k + 1} failed ({type(e).__name__})"
                raw = ""
                break
            try:
                decoded = json.loads(raw)
            except json.JSONDecodeError:
                got = _extract(raw)
            else:
                got = decoded.get("t") if isinstance(decoded, dict) else None
                if not isinstance(got, str):
                    got = ""
            if len(got) >= 150:
                break
        if not raw or not got:
            error = error or f"round {k + 1} returned no notation"
            break
        schema_matches.append(_matches_schema(raw, SCHEMA["json_schema"]["schema"]))
        parts.append(got)
        per_round.append(len(got))
        conv = conv + [{"role": "user", "content": ASK},
                       {"role": "assistant", "content": raw}]
        log(f"  round {k + 1}: {len(got)} chars")
    text = "\n".join(p for p in parts if p.strip())
    return {
        "mode": "neuralese",
        "donor": provider.model,
        "structured_trace": text,
        "summary_trace": text,
        "summary_chars": len(text),
        "new_chars_per_turn": per_round,
        "schema_matched_per_turn": schema_matches,
        "quality": _quality(text, resp.text or ""),
        "final_answer": resp.text,
        "cost_usd": round(cost, 6),
        **({"error": error} if error else {}),
        "elapsed_s": round(time.time() - t0, 1),
        "caveat": "Generated symbolic task notes conditioned on the public task and answer.",
    }
