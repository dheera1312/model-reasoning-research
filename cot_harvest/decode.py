"""Evaluate the first saved reply verbatim. Only the legacy demo reconciles samples."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median


def first_attempt(samples):
    """Freeze input order. A missing or empty first attempt cannot be replaced by a retry."""
    if not samples:
        raise ValueError("At least one planned attempt is required")
    text = samples[0]
    if text is not None and not isinstance(text, str):
        raise TypeError("Expected the raw text of the first attempt or None")
    return {"policy": "first", "attempts": len(samples), "index": 0,
            "status": "missing" if text is None else "empty" if not text.strip() else "present",
            "sha256": sha256(text.encode()).hexdigest() if text is not None else None,
            "text": text}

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


def reconcile_samples(samples, target_chars=None):
    texts = [_parse_block(sample) for sample in samples]
    if not texts or any(not isinstance(text, str) for text in texts):
        raise ValueError("Supply text files or JSON objects with a string block field")
    if target_chars is None:
        target_chars = max(1, int(median(len(text) for text in texts)))
    if target_chars < 1:
        raise ValueError("target_chars must be positive")
    return {"target_chars": target_chars, "sample_chars": [len(text) for text in texts],
            "reconciled_text": _reconcile(texts, target_chars)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", nargs="*", type=Path, help="UTF-8 files with visible replies")
    parser.add_argument("--reference", type=Path, help="Known UTF-8 text, opened after freezing attempt one")
    parser.add_argument("--historical", action="store_true", help="Run the old line-selection demo only")
    parser.add_argument("--target-chars", type=int, help="Historical demo only")
    args = parser.parse_args()
    control = Path(__file__).resolve().parents[1] / "review/gemini-bin-replay-control"
    paths = args.samples or [control / f"solution-no-block-{i}/output.txt" for i in (1, 2, 3)]
    if args.reference and (args.historical or not args.samples):
        parser.error("Supply actual attempts without --historical when using a reference")
    legacy = args.historical or not args.samples
    if args.target_chars is not None and not legacy:
        parser.error("Length targets are disabled for evaluation")
    if legacy:
        result = reconcile_samples([p.read_text(encoding="utf-8") for p in paths], args.target_chars)
        result["policy"] = "historical_selection_demo"
    else:
        # Path.read_text would silently normalize CRLF.
        first = paths[0]
        result = first_attempt([first.read_bytes().decode() if first.is_file() else None])
        result["attempts"] = len(paths)
        if args.reference:
            if __package__:
                from .known import compare
            else:
                from known import compare
            result["comparison"] = compare(args.reference.read_bytes().decode(), result["text"])
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
