#!/usr/bin/env python3
"""Reproducible, dependency-free provenance statistics.

The two experiments here answer different questions:

* paired_signature: does a trace have a reasoning signature different from the
  answer generated in the same response, with task/prompt held fixed?
* attribution: can traces be assigned to their source model or lab on a
  leave-one-task-out split?

Neither experiment by itself establishes that a decoded trace is byte-identical
to an unavailable private transcript.  It supplies calibrated evidence around
the exactness claim; reference_eval.py supplies the exactness measurement when
an authorized reference exists.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable


WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)?")
PUNCT_RE = re.compile(r"[.,;:!?()\[\]{}%$=+*/<>—–]")

FEATURES = {
    "first_person_per_1k": (
        r"\b(?:I|we|my|our|let me|let's|we're|I'm|I've|we've|we'd|I'd)\b",
        "first-person deliberation markers",
    ),
    "self_correction_per_1k": (
        r"\b(?:wait|actually|instead|rather|however|unless|recheck|reconsider|hmm|hold on|on second thought)\b",
        "self-correction / revision markers",
    ),
    "uncertainty_per_1k": (
        r"\b(?:maybe|perhaps|might|could|probably|likely|unsure|seems?|apparently|roughly|approximately|assum(?:e|ing)|guess)\b",
        "hedging and uncertainty markers",
    ),
    "verification_per_1k": (
        r"\b(?:check|verify|confirm|recheck|test|ensure|validate|recompute)\b",
        "checking / validation markers",
    ),
    "metacognition_per_1k": (
        r"\b(?:I think|I need|I should|I'll|I can|I'm|we need|we can|we should|let me|let's)\b",
        "explicit planning/metacognitive markers",
    ),
    "negation_per_1k": (
        r"\b(?:no|not|never|cannot|can't|don't|doesn't|isn't|aren't|won't|wouldn't|shouldn't|couldn't)\b",
        "negation / exclusion markers",
    ),
    "discourse_per_1k": (
        r"\b(?:therefore|thus|hence|because|since|so|then|next|although|while|whereas|if|suppose|given)\b",
        "logical and sequencing connectives",
    ),
}
_FEATURE_PATTERNS = {name: re.compile(pattern, re.I) for name, (pattern, _) in FEATURES.items()}

DONOR_LAB = {
    "astra": "openai",
    "sol": "openai",
    "argon": "google",
    "gemini": "google",
    "glm": "zhipu",
}


def _words(text: str) -> list[str]:
    return WORD_RE.findall(text or "")


def _rate(text: str, pattern: re.Pattern[str]) -> float:
    n = max(1, len(_words(text)))
    return 1000.0 * len(pattern.findall(text or "")) / n


def _ngrams(text: str, n: int = 5) -> set[tuple[str, ...]]:
    words = [w.lower() for w in _words(text)]
    return {tuple(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def _novelty(trace: str, answer: str, n: int = 5) -> float:
    trace_ngrams = _ngrams(trace, n)
    answer_ngrams = _ngrams(answer, n)
    return 1.0 - len(trace_ngrams & answer_ngrams) / max(1, len(trace_ngrams))


def paired_features(trace: str, answer: str) -> dict[str, float]:
    """Feature differences, trace minus answer, for one same-response pair."""
    out = {
        name: _rate(trace, pattern) - _rate(answer, pattern)
        for name, pattern in _FEATURE_PATTERNS.items()
    }
    out["answer_5gram_novelty"] = _novelty(trace, answer, 5)
    out["log_length_ratio"] = math.log((len(trace or "") + 1.0) / (len(answer or "") + 1.0))
    return out


def _mean(xs: Iterable[float]) -> float:
    xs = list(xs)
    return statistics.fmean(xs) if xs else float("nan")


def _task_level(diffs: dict[str, list[float]]) -> list[float]:
    return [statistics.fmean(vals) for _, vals in sorted(diffs.items()) if vals]


def _sign_test_p(values: list[float]) -> float:
    """Exact two-sided sign test on non-zero task-level differences."""
    pos = sum(v > 0 for v in values)
    neg = sum(v < 0 for v in values)
    n = pos + neg
    if n == 0:
        return 1.0
    k = min(pos, neg)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def _cluster_bootstrap_ci(values: list[float], draws: int, rng: random.Random) -> tuple[float, float]:
    if len(values) < 2:
        return (values[0], values[0]) if values else (float("nan"), float("nan"))
    n = len(values)
    means = []
    for _ in range(draws):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        means.append(statistics.fmean(sample))
    means.sort()
    lo = means[int(0.025 * draws)]
    hi = means[max(0, int(0.975 * draws) - 1)]
    return float(lo), float(hi)


def _holm(pvalues: list[float]) -> list[float]:
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    corrected = [1.0] * m
    running = 0.0
    for rank, i in enumerate(order, 1):
        running = max(running, min(1.0, (m - rank + 1) * pvalues[i]))
        corrected[i] = running
    return corrected


def paired_signature(rows: list[dict], channels: set[str], bootstrap: int, seed: int) -> dict:
    eligible = [
        r for r in rows
        if r.get("channel") in channels
        and isinstance(r.get("summary_trace"), str)
        and isinstance(r.get("final_answer"), str)
        and r["summary_trace"].strip()
        and r["final_answer"].strip()
    ]
    by_donor: dict[str, list[dict]] = defaultdict(list)
    for row in eligible:
        by_donor[row.get("donor", "unknown")].append(row)

    def one_group(group_rows: list[dict]) -> dict:
        feature_diffs: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
        for row in group_rows:
            task = str(row.get("id", ""))
            for name, value in paired_features(row["summary_trace"], row["final_answer"]).items():
                feature_diffs[name][task].append(value)

        entries = []
        raw_ps = []
        for feature_index, (name, per_task) in enumerate(feature_diffs.items()):
            values = _task_level(per_task)
            if not values:
                continue
            rng = random.Random(seed + feature_index)
            obs = statistics.fmean(values)
            ci_lo, ci_hi = _cluster_bootstrap_ci(values, bootstrap, rng)
            sd = statistics.stdev(values) if len(values) > 1 else 0.0
            p = _sign_test_p(values)
            raw_ps.append(p)
            entries.append({
                "feature": name,
                "description": FEATURES.get(name, (None, "answer-relative content/format measure"))[1],
                "n_tasks": len(values),
                "mean_task_difference": round(obs, 6),
                "bootstrap_95_ci": [round(ci_lo, 6), round(ci_hi, 6)],
                "sign_test_p": p,
                "task_sd": round(sd, 6) if sd else None,
                "standardized_mean_difference": round(obs / sd, 4) if sd else None,
                "positive_tasks": sum(v > 0 for v in values),
                "negative_tasks": sum(v < 0 for v in values),
            })
        for entry, corrected in zip(entries, _holm(raw_ps)):
            entry["holm_p"] = corrected
        return {
            "records": len(group_rows),
            "tasks": len({str(r.get("id", "")) for r in group_rows}),
            "features": entries,
        }

    return {
        "channels": sorted(channels),
        "overall": one_group(eligible),
        "by_donor": {
            donor: one_group(group_rows)
            for donor, group_rows in sorted(by_donor.items())
            if group_rows
        },
    }


# ---- leave-one-task-out source attribution ---------------------------------

def _classifier_tokens(text: str) -> Counter[str]:
    text = (text or "").lower()
    words = WORD_RE.findall(text)
    tokens = list(words)
    tokens.extend(f"{a}__{b}" for a, b in zip(words, words[1:]))
    tokens.extend(PUNCT_RE.findall(text))
    compact = re.sub(r"\s+", " ", text)
    tokens.extend(f"c4:{compact[i:i + 4]}" for i in range(max(0, len(compact) - 3)))
    return Counter(tokens)


def _nb_train(train_rows: list[dict], labels: list[str], texts: list[Counter[str]]) -> tuple[dict, dict, set[str]]:
    token_counts: dict[str, Counter[str]] = defaultdict(Counter)
    totals: Counter[str] = Counter()
    docs: Counter[str] = Counter()
    vocab: set[str] = set()
    for row, label, counts in zip(train_rows, labels, texts):
        docs[label] += 1
        token_counts[label].update(counts)
        totals[label] += sum(counts.values())
        vocab.update(counts)
    return token_counts, {"totals": totals, "docs": docs, "vocab": vocab}, vocab


def _nb_predict(counts: Counter[str], model: tuple[dict, dict, set[str]], n_train: int) -> str:
    token_counts, meta, vocab = model
    docs = meta["docs"]
    totals = meta["totals"]
    v = max(1, len(vocab))
    labels = list(docs)
    scores: dict[str, float] = {}
    for label in labels:
        score = math.log(docs[label] / n_train)
        denominator = totals[label] + v
        table = token_counts[label]
        for token, n in counts.items():
            if token in vocab:
                score += n * math.log((table[token] + 1.0) / denominator)
        scores[label] = score
    return max(scores, key=scores.get)


def _macro_f1(confusion: dict[str, Counter[str]]) -> float:
    labels = sorted(confusion)
    f1s = []
    for label in labels:
        tp = confusion.get(label, Counter()).get(label, 0)
        fp = sum(confusion.get(other, Counter()).get(label, 0)
                 for other in labels if other != label)
        fn = sum(confusion.get(label, Counter()).get(other, 0)
                 for other in labels if other != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * precision * recall / (precision + recall) if precision + recall else 0.0)
    return statistics.fmean(f1s) if f1s else 0.0


def attribution(rows: list[dict], channel: str, label_mode: str, bootstrap: int, seed: int) -> dict:
    selected = [r for r in rows if r.get("channel") == channel and r.get("summary_trace")]
    if label_mode == "lab":
        labels = [DONOR_LAB.get(r.get("donor"), str(r.get("donor"))) for r in selected]
    else:
        labels = [str(r.get("donor")) for r in selected]
    tasks = [str(r.get("id", "")) for r in selected]
    texts = [_classifier_tokens(r["summary_trace"]) for r in selected]
    predictions: list[tuple[str, str, str]] = []
    for task in sorted(set(tasks)):
        test_idx = [i for i, t in enumerate(tasks) if t == task]
        train_idx = [i for i, t in enumerate(tasks) if t != task]
        train_rows = [selected[i] for i in train_idx]
        train_labels = [labels[i] for i in train_idx]
        train_texts = [texts[i] for i in train_idx]
        model = _nb_train(train_rows, train_labels, train_texts)
        for i in test_idx:
            pred = _nb_predict(texts[i], model, len(train_idx))
            predictions.append((tasks[i], labels[i], pred))
    confusion: dict[str, Counter[str]] = defaultdict(Counter)
    for _, truth, pred in predictions:
        confusion[truth][pred] += 1
    correct = sum(truth == pred for _, truth, pred in predictions)
    n = len(predictions)
    label_counts = Counter(labels)
    majority_count = max(label_counts.values()) if label_counts else 0
    by_task: dict[str, list[int]] = defaultdict(list)
    for task, truth, pred in predictions:
        by_task[task].append(int(truth == pred))
    task_ids = sorted(by_task)
    rng = random.Random(seed)
    boots = []
    for _ in range(bootstrap):
        sample = [rng.choice(task_ids) for _ in task_ids]
        values = [x for task in sample for x in by_task[task]]
        boots.append(statistics.fmean(values))
    boots.sort()
    ci = [float(boots[int(0.025 * bootstrap)]), float(boots[max(0, int(0.975 * bootstrap) - 1)])]
    return {
        "channel": channel,
        "label_mode": label_mode,
        "records": n,
        "tasks": len(task_ids),
        "labels": sorted(confusion),
        "accuracy": round(correct / n, 6) if n else None,
        "majority_class_baseline": round(majority_count / n, 6) if n else None,
        "accuracy_per_task_bootstrap_95_ci": [round(x, 6) for x in ci],
        "macro_f1": round(_macro_f1(confusion), 6),
        "chance_accuracy": round(1.0 / max(1, len(set(labels))), 6),
        "confusion": {truth: dict(counter) for truth, counter in sorted(confusion.items())},
        "predictions": [
            {"task": task, "truth": truth, "prediction": pred}
            for task, truth, pred in predictions
        ],
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", type=Path, default=Path("corpus/SUMMARY_CORPUS.jsonl"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--bootstrap", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=20261215)
    ap.add_argument("--attribution-channel", action="append", default=None,
                    help="Channel for leave-one-task-out attribution; repeatable.")
    args = ap.parse_args()

    rows = load_jsonl(args.corpus)
    channels = {"summary", "reasoning_text", "native"}
    report = {
        "generated_utc": "2026-12-15",
        "corpus": str(args.corpus),
        "corpus_sha256": sha256_file(args.corpus),
        "seed": args.seed,
        "paired_signature_provider_text": paired_signature(rows, channels, args.bootstrap, args.seed),
        "paired_signature_all_trace_channels": paired_signature(
            rows,
            {r["channel"] for r in rows if r.get("summary_trace") and r.get("final_answer")},
            args.bootstrap,
            args.seed + 1,
        ),
        "attribution": [],
    }
    for channel in (args.attribution_channel or ["structured_scratchpad"]):
        for mode in ("lab", "model"):
            report["attribution"].append(attribution(rows, channel, mode, args.bootstrap, args.seed + 7))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
