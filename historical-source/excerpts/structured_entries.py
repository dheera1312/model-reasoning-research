"""Original public field schema, text quality metrics and message formatting."""
import re

SCHEMA = {
    "type": "object",
    "properties": {"scratchpad": {"type": "string", "minLength": 1100}},
    "required": ["scratchpad"], "additionalProperties": False}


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


def _msg(role, text):
    key = 'input_text' if role == 'user' else 'output_text'
    return {"type": "message", "role": role,
            "content": [{"type": key, "text": text}]}
