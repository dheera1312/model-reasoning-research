"""Historical text-overlap and style measures for visible outputs."""

import re


def _grams(t: str, n: int = 5) -> set[tuple]:
    w = re.findall(r"[a-z0-9]+", t.lower())
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


_FIRST_PERSON = re.compile(
    r"\b(i|i'm|i've|i'd|my|we|we're|let me|let's)\b", re.I)


def quality_metrics(trace: str, answer: str, raw_chars: int) -> dict:
    """Cheap intrinsic checks: is this deliberation, and does it add
    anything the visible answer already says?"""
    g, a = _grams(trace), _grams(answer)
    novel = (len(g - a) / len(g)) if g else 0.0
    return {
        "novel_vs_answer": round(novel, 3),
        "first_person_per_kchar": round(
            1000 * len(_FIRST_PERSON.findall(trace)) / max(1, len(trace)), 1),
        "headings": len(set(re.findall(r"\*\*([^*]{4,60})\*\*", trace))),
        "dedupe_ratio": round(len(trace) / max(1, raw_chars), 3),
    }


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
