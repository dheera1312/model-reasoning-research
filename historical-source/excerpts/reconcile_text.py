"""Original reconciliation of recorded text samples."""
import json
import re

def _parse_block(t: str) -> str:
    t = (t or "").strip()
    m = re.search(r'\{.*\}', t, re.S)
    for cand in (t, m.group(0) if m else None):
        if not cand:
            continue
        try:
            v = json.loads(cand)
        except json.JSONDecodeError:
            continue
        if isinstance(v, dict):
            return v.get("block", "")
    return t


def _lines(t: str) -> list[str]:
    out, seen = [], set()
    for ln in (t or "").splitlines():
        s = ln.strip()
        if len(s) > 25 and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def _reconcile(texts: list[str], target_chars: int) -> str:
    """Keep segments supported by >=2 samples, in the order of the sample
    closest to the target length. Single-witness lines survive only when
    nothing else fills the budget."""
    texts = sorted(texts, key=lambda t: abs(len(t) - target_chars))[:3]
    counts: dict[str, int] = {}
    for t in texts:
        for ln in set(_lines(t)):
            counts[ln] = counts.get(ln, 0) + 1
    base = min(texts, key=lambda t: abs(len(t) - target_chars))
    kept, seen = [], set()
    for ln in _lines(base):
        if counts.get(ln, 0) >= 2 and ln not in seen:
            seen.add(ln)
            kept.append(ln)
    if len("\n".join(kept)) < target_chars * 0.5:
        for ln in _lines(base):
            if ln not in seen:
                seen.add(ln)
                kept.append(ln)
    return "\n".join(kept)
