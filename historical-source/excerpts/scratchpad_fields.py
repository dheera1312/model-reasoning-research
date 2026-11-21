"""Original scratchpad schema and visible-answer parser."""
import json
import re

SCHEMA = {"type": "json_schema",
          "json_schema": {"name": "pad", "strict": True,
                          "schema": {"type": "object",
                                     "properties": {"scratchpad": {
                                         "type": "string", "minLength": 1500}},
                                     "required": ["scratchpad"],
                                     "additionalProperties": False}}}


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
