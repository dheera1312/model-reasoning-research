"""Collect visible structured entries through the public Responses API."""

from __future__ import annotations

import json
import re
import time


SCHEMA = {
    "type": "object",
    "properties": {"scratchpad": {"type": "string", "minLength": 1100}},
    "required": ["scratchpad"], "additionalProperties": False}

FIRST = ("Write a worked entry in `scratchpad` explaining how to solve the task. "
         "Show a calculation, assumption or check. Use at least 1100 characters.")
NEXT = ("Extend or correct the previous worked entry in `scratchpad`. "
        "Give a concrete calculation or verification. Use at least 1100 characters.")
FORMAT = {"type": "json_schema", "name": "scratchpad", "strict": True,
          "schema": SCHEMA}


def _quality(text: str, answer: str) -> dict:
    w = re.findall(r"[a-z0-9]+", text.lower())
    grams = {tuple(w[i:i + 5]) for i in range(len(w) - 4)}
    a = re.findall(r"[a-z0-9]+", (answer or "").lower())
    ag = {tuple(a[i:i + 5]) for i in range(len(a) - 4)}
    return {
        "novel_vs_answer": round(1 - len(grams & ag) / max(1, len(grams)), 3),
        "first_person_per_kchar": round(1000 * len(re.findall(
            r"(?i)\b(i|i'm|i've|my|we)\b", text)) / max(1, len(text)), 1),
        "self_corrections": len(re.findall(
            r"(?i)\b(wait|actually|hmm|no,|but if|unless|recheck|let me)\b",
            text)),
        "dedupe_ratio": 1.0,
    }


def _matches_schema(raw, schema):
    """Check the single visible string-field schemas used by these collectors."""
    name, = schema["required"]
    try:
        fields = json.loads(raw)
    except json.JSONDecodeError:
        return False
    return (isinstance(fields, dict) and set(fields) == {name}
            and isinstance(fields[name], str)
            and len(fields[name]) >= schema["properties"][name].get("minLength", 0))


def _msg(role, text):
    key = 'input_text' if role == 'user' else 'output_text'
    return {"type": "message", "role": role,
            "content": [{"type": key, "text": text}]}


def stream(model: str, items: list[dict], effort: str = 'high',
           fmt: dict | None = None, timeout: int = 600, *, client=None) -> tuple[list, str]:
    """Stream a public Responses request and return its completed visible messages and text."""
    messages = []
    for item in items:
        if not isinstance(item, dict) or set(item) != {"type", "role", "content"}:
            raise ValueError("Expected a public text message")
        role = item["role"]
        if item["type"] != "message" or role not in ("user", "assistant"):
            raise ValueError("Expected a user or assistant message")
        parts = item["content"]
        kind = "input_text" if role == "user" else "output_text"
        if not isinstance(parts, list) or not parts or not all(
            isinstance(p, dict) and set(p) == {"type", "text"} and p["type"] == kind
            and isinstance(p["text"], str) for p in parts
        ):
            raise ValueError("Expected only visible text parts")
        messages.append({"role": role, "content": "".join(p["text"] for p in parts)})
    if client is None:
        from openai import OpenAI
        client = OpenAI()
    options = {"text": {"format": fmt}} if fmt is not None else {}
    with client.responses.create(model=model, input=messages, store=False, stream=True,
                                 reasoning={"effort": effort}, timeout=timeout, **options) as events:
        for event in events:
            if event.type in {"error", "response.failed", "response.incomplete"}:
                raise ValueError(f"Responses stream ended with {event.type}")
            if event.type == "response.completed":
                out, text = [], []
                for item in event.response.output:
                    if item.type != "message" or item.role != "assistant":
                        continue
                    for part in item.content:
                        if part.type == "refusal":
                            raise ValueError("Provider refused the request")
                        if part.type == "output_text":
                            out.append(_msg("assistant", part.text))
                            text.append(part.text)
                if not any(text):
                    raise ValueError("Provider returned no assistant text")
                return out, ''.join(text)
    raise ValueError("Responses stream ended before a completed response")


def harvest_entries(task: str, rounds: int = 8, model: str = 'gpt-6-astra',
                    log=print, *, client=None) -> dict:
    """Collect a first answer and subsequent schema-constrained worked entries."""
    if client is None:
        from openai import OpenAI
        client = OpenAI()
    t0 = time.time()
    _, answer = stream(model, [_msg('user', task)], effort='high', client=client)
    conv = [_msg('user', task), _msg('assistant', answer)]
    error = None
    entries, per_round, schema_matches = [], [], []
    for k in range(max(1, rounds)):
        try:
            _, raw = stream(model, conv + [_msg('user', FIRST if k == 0 else NEXT)],
                            effort='low', fmt=FORMAT, client=client)
            got = json.loads(raw).get('scratchpad')
            if not isinstance(got, str) or not got.strip():
                raise ValueError("Empty scratchpad")
        except Exception as e:  # noqa: BLE001
            error = f"round {k + 1} failed ({type(e).__name__})"
            log(error)
            break
        schema_matches.append(_matches_schema(raw, SCHEMA))
        entries.append(got)
        per_round.append(len(got))
        log(f"  round {k + 1}: {len(got)} chars")
        conv = conv + [_msg('user', FIRST if k == 0 else NEXT),
                       _msg('assistant', raw)]
    text = "\n\n".join(entries)
    return {
        "mode": "structured",
        "donor": model,
        "structured_trace": text,
        "structured_chars": len(text),
        "entries": len(entries),
        "schema_matched_per_turn": schema_matches,
        "quality": _quality(text, answer),
        "new_chars_per_turn": per_round,
        "final_answer": answer,
        "elapsed_s": round(time.time() - t0, 1),
        **({"error": error} if error else {}),
        "caveat": "Generated entries conditioned on the public conversation.",
    }
