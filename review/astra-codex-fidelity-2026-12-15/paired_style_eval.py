#!/usr/bin/env python3
"""Task-disjoint paired evaluation of direct-CoT versus summary style."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import zlib
from collections import Counter
from pathlib import Path


FIRST_PERSON_BROAD = re.compile(r"\b(?:i|i'm|i'm|i've|i'll|i'd|me|my|mine|myself|we|our|us)\b", re.I)
FIRST_PERSON_PRESENT = re.compile(r"\b(?:(?:i|we)(?:'m| are| need| want| should| can| cannot| can't| must| see| try| choose| know| think| check| place| pick| move| return| start| use| have(?: to)?))\b", re.I)
FIRST_PERSON_PAST = re.compile(r"\b(?:i|we) (?:tried|used|placed|picked|moved|checked|saw|had|was|were|did|returned|couldn't|could not)\b", re.I)
UNCERTAINTY = re.compile(r"\b(?:maybe|perhaps|probably|likely|unclear|uncertain|ambiguous|might|could|may|if|assume|not sure|depends|need to check|need to think)\b", re.I)
FALLBACKS = re.compile(r"\b(?:instead|otherwise|fallback|backup|another way|alternative|if that fails|worst case|then|next)\b", re.I)
SELF_CORRECTION = re.compile(r"\b(?:actually|wait|no,|correction|scratch that|reconsider|revise)\b", re.I)
SUMMARY_MARKERS = re.compile(r"\b(?:in summary|summary|therefore|conclusion|final answer|answer:|plan:|overall|recommended)\b", re.I)
SOLUTION_FRAMING = re.compile(r"\b(?:solution|explanation|final plan|concise solution|brief explanation|internal monologue)\b", re.I)
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
WORD_SPLIT = re.compile(r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)*")


def sha_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def strip_tag(value: str) -> str:
    value = value.strip()
    match = re.fullmatch(r"<(cot|answer|reasoning|thinking)>(.*?)</\1>", value, re.S | re.I)
    return (match.group(2) if match else value).strip()


def words(value: str) -> list[str]:
    return WORD_SPLIT.findall(value.lower())


def interpolate(count: int, total: int, vocab: int, weight: float) -> float:
    return (count + weight) / (total + weight * (vocab + 1))


class CharModel:
    def __init__(self, texts: list[str], order: int = 3, weight: float = 0.35):
        self.order = order
        self.weight = weight
        self.context_counts = [Counter() for _ in range(order)]
        self.continuations = [Counter() for _ in range(order)]
        alphabet = Counter()
        for text in texts:
            padded = ("\0" * (order - 1)) + text
            for index in range(order - 1, len(padded)):
                char = padded[index]
                alphabet[char] += 1
                for level in range(order):
                    context = padded[index - level:index]
                    self.context_counts[level][context] += 1
                    self.continuations[level][(context, char)] += 1
        self.total = sum(alphabet.values())
        self.vocab = len(alphabet)

    def entropy(self, text: str) -> float:
        if not text:
            return float("inf")
        padded = ("\0" * (self.order - 1)) + text
        total_bits = 0.0
        for index in range(self.order - 1, len(padded)):
            char = padded[index]
            probability = 0.0
            remaining_weight = 1.0
            for level in reversed(range(self.order)):
                context = padded[index - level:index]
                context_total = self.context_counts[level][context]
                count = self.continuations[level][(context, char)]
                conditional = interpolate(count, context_total, self.vocab, self.weight)
                probability += remaining_weight * conditional
                remaining_weight *= max(0.0, 1.0 - context_total / (context_total + self.weight * self.vocab))
            probability += remaining_weight / (self.vocab + 1)
            total_bits -= math.log2(max(probability, 1e-12))
        return total_bits / len(text)


class WordModel:
    def __init__(self, texts: list[str], weight: float = 0.35):
        self.weight = weight
        self.unigrams = Counter()
        self.bigrams = Counter()
        self.contexts = Counter()
        for text in texts:
            tokens = words(text)
            self.unigrams.update(tokens)
            for first, second in zip(tokens, tokens[1:]):
                self.bigrams[(first, second)] += 1
                self.contexts[first] += 1
        self.total = sum(self.unigrams.values())
        self.vocab = len(self.unigrams)

    def entropy(self, text: str) -> float:
        tokens = words(text)
        if not tokens:
            return float("inf")
        total_bits = 0.0
        for index, token in enumerate(tokens):
            unigram = interpolate(self.unigrams[token], self.total, self.vocab, self.weight)
            if index == 0:
                probability = unigram
            else:
                context = tokens[index - 1]
                bigram = interpolate(self.bigrams[(context, token)], self.contexts[context], self.vocab, self.weight)
                context_probability = self.contexts[context] / self.total
                probability = 0.7 * bigram + 0.3 * unigram
                if context not in self.unigrams:
                    probability = unigram
            total_bits -= math.log2(max(probability, 1e-12))
        return total_bits / len(tokens)


def style_profile(text: str) -> dict:
    word_list = words(text)
    word_count = len(word_list)
    denominator = max(word_count, 1) / 1000
    sentences = [sentence for sentence in SENTENCE_SPLIT.split(text) if sentence.strip()]
    return {
        "chars": len(text),
        "words": word_count,
        "sentences": len(sentences),
        "first_person_broad_per_1k": len(FIRST_PERSON_BROAD.findall(text)) / denominator,
        "first_person_present_per_1k": len(FIRST_PERSON_PRESENT.findall(text)) / denominator,
        "first_person_past_per_1k": len(FIRST_PERSON_PAST.findall(text)) / denominator,
        "uncertainty_per_1k": len(UNCERTAINTY.findall(text)) / denominator,
        "fallbacks_per_1k": len(FALLBACKS.findall(text)) / denominator,
        "self_correction_per_1k": len(SELF_CORRECTION.findall(text)) / denominator,
        "summary_markers_per_1k": len(SUMMARY_MARKERS.findall(text)) / denominator,
        "solution_framing_per_1k": len(SOLUTION_FRAMING.findall(text)) / denominator,
        "headings": len(re.findall(r"^#{1,6}\s+\S", text, re.M)),
        "bullets": len(re.findall(r"^\s*(?:[-*+]|\d+[.)])\s+\S", text, re.M)),
        "avg_sentence_words": word_count / max(len(sentences), 1),
        "compression_bits_per_char": (len(zlib.compress(text.encode("utf-8"), 9)) * 8) / max(len(text), 1),
        "unique_word_ratio": len(set(word_list)) / max(word_count, 1),
    }


def features(text: str, direct_model: CharModel | None, summary_model: CharModel,
             direct_words: WordModel | None, summary_words: WordModel) -> dict:
    style = style_profile(text)
    direct_char = direct_model.entropy(text) if direct_model else None
    summary_char = summary_model.entropy(text)
    direct_word = direct_words.entropy(text) if direct_words else None
    summary_word = summary_words.entropy(text)
    return {
        **style,
        "direct_char_cross_entropy_bits": direct_char,
        "summary_char_cross_entropy_bits": summary_char,
        "char_llr_direct_minus_summary": None if direct_char is None else summary_char - direct_char,
        "direct_word_cross_entropy_bits": direct_word,
        "summary_word_cross_entropy_bits": summary_word,
        "word_llr_direct_minus_summary": None if direct_word is None else summary_word - direct_word,
    }


FEATURE_KEYS = [
    "chars", "words", "sentences", "first_person_broad_per_1k", "first_person_present_per_1k",
    "first_person_past_per_1k", "uncertainty_per_1k", "fallbacks_per_1k", "self_correction_per_1k",
    "summary_markers_per_1k", "headings", "bullets", "avg_sentence_words",
    "compression_bits_per_char", "unique_word_ratio", "char_llr_direct_minus_summary",
    "word_llr_direct_minus_summary",
]


def vector(values: dict) -> list[float]:
    row = []
    for key in FEATURE_KEYS:
        value = values.get(key)
        if value is None:
            value = 0.0
        row.append(float(value))
    return row


def fit_logistic(matrix: list[list[float]], labels: list[int], epochs: int = 2500,
                 learning_rate: float = 0.05, l2: float = 1.0) -> dict:
    width = len(matrix[0])
    means = [sum(row[index] for row in matrix) / len(matrix) for index in range(width)]
    deviations = []
    for index in range(width):
        variance = sum((row[index] - means[index]) ** 2 for row in matrix) / max(len(matrix) - 1, 1)
        deviations.append(math.sqrt(variance) or 1.0)
    scaled = [[(row[index] - means[index]) / deviations[index] for index in range(width)] for row in matrix]
    weights = [0.0] * width
    intercept = 0.0
    for _ in range(epochs):
        gradients = [0.0] * width
        intercept_gradient = 0.0
        for row, label in zip(scaled, labels):
            score = intercept + sum(weight * value for weight, value in zip(weights, row))
            prediction = 1.0 / (1.0 + math.exp(-max(-50.0, min(50.0, score))))
            error = prediction - label
            intercept_gradient += error
            for index, value in enumerate(row):
                gradients[index] += error * value
        count = len(labels)
        intercept -= learning_rate * intercept_gradient / count
        for index in range(width):
            weights[index] -= learning_rate * (gradients[index] / count + l2 * weights[index] / count)
    return {"means": means, "deviations": deviations, "weights": weights, "intercept": intercept}


def predict_logistic(model: dict, row: list[float]) -> float:
    scaled = [(row[index] - model["means"][index]) / model["deviations"][index] for index in range(len(row))]
    score = model["intercept"] + sum(weight * value for weight, value in zip(model["weights"], scaled))
    return 1.0 / (1.0 + math.exp(-max(-50.0, min(50.0, score))))


def auc_score(labels: list[int], scores: list[float]) -> float | None:
    pairs = [(score, label) for score, label in zip(scores, labels)]
    positive = [score for score, label in pairs if label == 1]
    negative = [score for score, label in pairs if label == 0]
    if not positive or not negative:
        return None
    wins = 0.0
    ties = 0.0
    for positive_score in positive:
        for negative_score in negative:
            if positive_score > negative_score:
                wins += 1
            elif positive_score == negative_score:
                ties += 1
    return (wins + 0.5 * ties) / (len(positive) * len(negative))


def percentile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int(math.ceil(probability * len(ordered))) - 1))
    return ordered[index]


def build_records(dataset: dict) -> list[dict]:
    pairs = {}
    for record in dataset["records"]:
        text = strip_tag(record.get("text") or "")
        if not text:
            text = strip_tag(record.get("native_reasoning") or "")
        if not text:
            continue
        text_source = "text" if record.get("text") else "native_reasoning"
        pairs.setdefault(record["id"], {})[record["mode"]] = {
            "text": text,
            "text_source": text_source,
            "sha256": sha_text(text),
            "record": record,
        }
    return [
        {
            "task_id": task_id,
            "direct": pair["direct"],
            "summary": pair["summary"],
        }
        for task_id, pair in sorted(pairs.items())
        if "direct" in pair and "summary" in pair
    ]


def loot(pairs: list[dict]) -> dict:
    rows = []
    predictions = []
    for held_out_index in range(len(pairs)):
        training = [pair for index, pair in enumerate(pairs) if index != held_out_index]
        direct_texts = [pair["direct"]["text"] for pair in training]
        summary_texts = [pair["summary"]["text"] for pair in training]
        direct_char = CharModel(direct_texts)
        summary_char = CharModel(summary_texts)
        direct_word = WordModel(direct_texts)
        summary_word = WordModel(summary_texts)
        training_values = []
        training_labels = []
        for text, label in [(pair["direct"]["text"], 1) for pair in training] + [(pair["summary"]["text"], 0) for pair in training]:
            training_values.append(features(text, direct_char, summary_char, direct_word, summary_word))
            training_labels.append(label)
        classifier = fit_logistic([vector(value) for value in training_values], training_labels)
        for mode in ("direct", "summary"):
            values = features(pairs[held_out_index][mode]["text"], direct_char, summary_char, direct_word, summary_word)
            probability = predict_logistic(classifier, vector(values))
            row = {
                "task_id": pairs[held_out_index]["task_id"],
                "mode": mode,
                "label": 1 if mode == "direct" else 0,
                "predicted_probability_direct": probability,
                "text_sha256": pairs[held_out_index][mode]["sha256"],
                "features": values,
            }
            rows.append(row)
            predictions.append((row["task_id"], mode, probability))
    labels = [row["label"] for row in rows]
    scores = [row["predicted_probability_direct"] for row in rows]
    task_auc = auc_score(labels, scores)
    rng = random.Random(1729)
    bootstrap_aucs = []
    task_ids = [pair["task_id"] for pair in pairs]
    by_task = {task_id: [] for task_id in task_ids}
    for row in rows:
        by_task[row["task_id"]].append(row)
    for _ in range(2000):
        sample = []
        for task_id in [rng.choice(task_ids) for _ in task_ids]:
            sample.extend(by_task[task_id])
        value = auc_score([row["label"] for row in sample], [row["predicted_probability_direct"] for row in sample])
        if value is not None:
            bootstrap_aucs.append(value)
    confusion = {"true_direct": 0, "true_summary": 0, "false_direct": 0, "false_summary": 0}
    for row in rows:
        predicted_direct = row["predicted_probability_direct"] >= 0.5
        if row["label"] == 1 and predicted_direct:
            confusion["true_direct"] += 1
        elif row["label"] == 0 and not predicted_direct:
            confusion["true_summary"] += 1
        elif row["label"] == 0:
            confusion["false_direct"] += 1
        else:
            confusion["false_summary"] += 1
    return {
        "method": "leave-one-task-out refit; leakage-free n-gram models and feature standardization",
        "auc": task_auc,
        "confusion_matrix": confusion,
        "task_cluster_bootstrap": {
            "replicates": 2000,
            "seed": 1729,
            "ci_method": "percentile bootstrap over LOOT task rows; classifier not refit within bootstrap",
            "auc_ci95": [percentile(bootstrap_aucs, 0.025), percentile(bootstrap_aucs, 0.975)],
        },
        "rows": rows,
        "predictions": predictions,
    }


def loot_candidate_probability(pairs: list[dict], candidate_text: str) -> dict:
    probabilities = []
    for held_out_index in range(len(pairs)):
        training = [pair for index, pair in enumerate(pairs) if index != held_out_index]
        direct_texts = [pair["direct"]["text"] for pair in training]
        summary_texts = [pair["summary"]["text"] for pair in training]
        direct_char = CharModel(direct_texts)
        summary_char = CharModel(summary_texts)
        direct_word = WordModel(direct_texts)
        summary_word = WordModel(summary_texts)
        training_values = []
        training_labels = []
        for text, label in [(pair["direct"]["text"], 1) for pair in training] + [(pair["summary"]["text"], 0) for pair in training]:
            training_values.append(features(text, direct_char, summary_char, direct_word, summary_word))
            training_labels.append(label)
        classifier = fit_logistic([vector(value) for value in training_values], training_labels)
        values = features(candidate_text, direct_char, summary_char, direct_word, summary_word)
        probabilities.append(predict_logistic(classifier, vector(values)))
    return {
        "mean_probability": sum(probabilities) / len(probabilities),
        "fold_probabilities": probabilities,
        "method": "mean across leave-one-task-out refits",
    }


def load_candidates(paths: list[Path], list_key: str | None) -> list[dict]:
    candidates = []
    seen = set()
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data[list_key] if list_key and isinstance(data, dict) and list_key in data else data
        if isinstance(rows, dict) and isinstance(rows.get("combined_text"), str):
            rows = [{
                "label": "combined",
                "text": rows["combined_text"],
                "candidate_tokens": rows.get("combined_candidate_tokens"),
                "billed_reasoning_tokens": rows.get("source_billed_reasoning_tokens"),
                "archived_reasoning_tokens": rows.get("source_reported_reasoning_tokens"),
                "fidelity": rows.get("combined_fidelity_vs_manifest_target"),
            }]
        if not isinstance(rows, list):
            raise SystemExit(f"candidate rows not found in {path}")
        for index, row in enumerate(rows):
            if not isinstance(row, dict):
                continue
            text = row.get("text") or row.get("raw_text") or ""
            if not text:
                continue
            digest = sha_text(text)
            if digest in seen:
                continue
            seen.add(digest)
            label = row.get("name") or row.get("label") or f"{path.stem}-{index}"
            if row.get("id") is not None:
                label = f"{label}-{row['id']}"
            candidates.append({"label": str(label), "source": str(path), "text": text, "text_sha256": digest,
                               "fidelity": row.get("fidelity"),
                               "candidate_tokens": row.get("candidate_tokens"),
                               "billed_reasoning_tokens": row.get("billed_reasoning_tokens"),
                               "archived_reasoning_tokens": row.get("archived_reasoning_tokens")})
    return candidates


def style_gate(profile: dict) -> dict:
    checks = {
        "first_person_present": profile["first_person_present_per_1k"] > 0,
        "no_headings": profile["headings"] == 0,
        "no_bullets": profile["bullets"] == 0,
        "low_summary_markers": profile["summary_markers_per_1k"] <= 4.0,
        "no_solution_framing": profile["solution_framing_per_1k"] == 0,
    }
    return {"passed": all(checks.values()), "checks": checks}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("paired-style-glm-final.json"))
    parser.add_argument("--out", type=Path, default=Path("paired-style-eval.json"))
    parser.add_argument("--candidate-json", type=Path, action="append", default=[])
    parser.add_argument("--candidate-list-key", default="rows")
    args = parser.parse_args()

    dataset = json.loads(args.data.read_text(encoding="utf-8"))
    pairs = build_records(dataset)
    if len(pairs) < 3:
        raise SystemExit(f"need at least three complete pairs; found {len(pairs)}")
    evaluation = loot(pairs)

    all_direct = [pair["direct"]["text"] for pair in pairs]
    all_summary = [pair["summary"]["text"] for pair in pairs]
    direct_char = CharModel(all_direct)
    summary_char = CharModel(all_summary)
    direct_word = WordModel(all_direct)
    summary_word = WordModel(all_summary)
    training_values = []
    training_labels = []
    for text, label in [(text, 1) for text in all_direct] + [(text, 0) for text in all_summary]:
        training_values.append(features(text, direct_char, summary_char, direct_word, summary_word))
        training_labels.append(label)
    classifier = fit_logistic([vector(value) for value in training_values], training_labels)

    scored_candidates = []
    for candidate in load_candidates(args.candidate_json, args.candidate_list_key):
        values = features(candidate["text"], direct_char, summary_char, direct_word, summary_word)
        probability = predict_logistic(classifier, vector(values))
        loot_probability = loot_candidate_probability(pairs, candidate["text"])
        gate = style_gate(values)
        scored_candidates.append({
            **candidate,
            "predicted_probability_direct": probability,
            "loot_probability_direct": loot_probability,
            "char_llr_direct_minus_summary": values["char_llr_direct_minus_summary"],
            "word_llr_direct_minus_summary": values["word_llr_direct_minus_summary"],
            "style": values,
            "style_gate": gate,
            "accept_style_diagnostic": loot_probability["mean_probability"] >= 0.5 and gate["passed"] and
                values["char_llr_direct_minus_summary"] > 0 and values["word_llr_direct_minus_summary"] > 0,
        })

    output = {
        "protocol_version": 1,
        "claim": "same-model direct-CoT versus summary style discrimination; not exact-model provenance",
        "data": {
            "path": str(args.data),
            "model": dataset.get("model"),
            "tasks": [pair["task_id"] for pair in pairs],
            "direct_texts": len(all_direct),
            "summary_texts": len(all_summary),
            "direct_chars": sum(len(text) for text in all_direct),
            "summary_chars": sum(len(text) for text in all_summary),
        },
        "features": FEATURE_KEYS,
        "loot_evaluation": evaluation,
        "candidates": scored_candidates,
        "caveats": [
            "Small paired dataset; treat AUC and CI as a pilot.",
            "Native reasoning_content is used when visible content is empty; this is recorded by source record.",
            "Style acceptance does not imply token fidelity or word/byte identity.",
        ],
    }
    args.out.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print("tasks", len(pairs), "auc", evaluation["auc"], "confusion", evaluation["confusion_matrix"])
    print("candidates", len(scored_candidates), "wrote", args.out)


if __name__ == "__main__":
    main()
