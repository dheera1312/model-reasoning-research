"""Score segment agreement and ordering across public, previously saved replies.

The historical scoring functions below compare the supplied text. Agreement alone
does not identify its provenance. The default inputs are three public bin solutions.
"""
import argparse
import json
from pathlib import Path
import re

def _norm_line(s: str) -> str:
    # strip markdown/latex formatting so rendering variance doesn't fake
    # divergence: only semantic differences should reduce consensus
    for ch in "*#>$`\\_{}[]()":
        s = s.replace(ch, " ")
    return " ".join(s.split()).strip().lower()


def consensus_trace(transcripts: list[str], min_votes: int | None = None
                    ) -> tuple[str, float]:
    """Span-level verbatim confidence: a line counts as consensus if it
    appears (normalized) in >= min_votes transcripts. Sibling paraphrase
    noise diverges; real block content converges.
    Returns (consensus_text, consensus_fraction)."""
    return _consensus(transcripts, min_votes)[:2]


def _segments(text: str) -> list[str]:
    """Split a transcript into comparable segments: newlines first, then
    sentence boundaries for long runs (chunked output arrives as one
    giant line and must still be votable)."""
    segs = []
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        if len(ln) <= 200:
            segs.append(ln)
            continue
        # break long runs at sentence ends
        for part in re.split(r"(?<=[.!?])\s+", ln):
            part = part.strip()
            if part:
                segs.append(part)
    return segs


def _consensus(transcripts: list[str], min_votes: int | None = None
               ) -> tuple[str, float, dict[int, int]]:
    """Like consensus_trace plus a per-segment vote histogram keyed by how
    many samples supported each segment of the longest transcript."""
    if not transcripts:
        return "", 0.0, {}
    # a segment is verified when >=2 INDEPENDENT renderings produce it;
    # requiring majority would let a fourth sample *reduce* confidence
    votes = min_votes or 2
    counts: dict[str, int] = {}
    for t in transcripts:
        seen = set()
        for ln in _segments(t):
            n = _norm_line(ln)
            if n and n not in seen:
                counts[n] = counts.get(n, 0) + 1
                seen.add(n)
    base = max(transcripts, key=len)
    kept, total, hist = [], 0, {}
    for ln in _segments(base):
        n = _norm_line(ln)
        if not n:
            continue
        total += 1
        v = counts.get(n, 0)
        hist[v] = hist.get(v, 0) + 1
        if v >= votes:
            kept.append(ln)
    frac = len(kept) / total if total else 0.0
    return "\n".join(kept), frac, hist


def _order_fidelity(transcripts: list[str]) -> float:
    """Positional coverage: if samples decode the same fixed trace, shared
    segments appear in the same ORDER. LCS of normalized segment sequences
    vs the longest transcript — catches elaborated tails and reordered
    fabrication that token-count coverage misses."""
    if len(transcripts) < 2:
        return 0.0
    seqs = [[_norm_line(l) for l in _segments(t) if _norm_line(l)]
            for t in transcripts]
    base, others = max(seqs, key=len), None
    others = [s for s in seqs if s is not base]

    def lcs_len(a, b):
        dp = [0] * (len(b) + 1)
        for x in a:
            prev = 0
            for j, y in enumerate(b):
                tmp = dp[j + 1]
                dp[j + 1] = max(dp[j], dp[j + 1] if x != y else prev + 1)
                prev = tmp
        return dp[-1]

    scores = [lcs_len(base, o) / max(1, len(base)) for o in others]
    return sum(scores) / len(scores) if scores else 0.0


def _parse_checks(text: str):
    parsed = None
    try:
        parsed = json.loads(text or "")
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text or "", re.S)
        if m:
            try:
                parsed = json.loads(m.group(0))
            except json.JSONDecodeError:
                parsed = None
    return parsed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", nargs="*", type=Path, help="UTF-8 files with visible replies")
    parser.add_argument("--min-votes", type=int, default=2, help="Minimum number of supporting samples")
    args = parser.parse_args()
    if args.min_votes < 1:
        parser.error("--min-votes must be positive")
    control = Path(__file__).resolve().parents[1] / "review/gemini-bin-replay-control"
    paths = args.samples or [control / f"solution-no-block-{i}/output.txt" for i in (1, 2, 3)]
    texts = [p.read_text(encoding="utf-8") for p in paths]
    agreed, fraction, votes = _consensus(texts, args.min_votes)
    print(json.dumps({"samples": len(texts), "min_votes": args.min_votes, "agreed_text": agreed,
                      "agreed_fraction": fraction, "votes_by_segment": votes,
                      "order_fidelity": _order_fidelity(texts)}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
