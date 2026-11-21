"""Original symbolic notation instructions and visible output parser."""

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
