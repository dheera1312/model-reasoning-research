# Provenance protocol

The operational method selection, statistics, calibration caveats and Ensoul
certificate template are in [STATISTICS.md](STATISTICS.md). The reproducible
outputs are in [provenance-stats.json](provenance-stats.json); the authorized
reference evaluator is [reference_eval.py](reference_eval.py).

## Claim layers

1. **Transport provenance.** Bind the encrypted item to its response ID, turn, call, request hash and block SHA-256. This is deterministic evidence, not a detector score.
2. **AI provenance.** Measure whether the readable candidate is AI-generated rather than human-written. Pangram 4.1 is an external supervised detector with a reported 0.009% English false-positive rate and 0.3652% overall false-negative rate. Its GPT-6 Astra benchmark reports 99.59% detection on 986 prompts.
3. **Model/lab attribution.** Treat exact model attribution as a separate problem. The 2026 frontier-attribution study reports that exact model identification is much harder than lab identification; GPT-6.1 Sol named the correct lab for 58.8% of the big-three texts but only 0.1% of exact models. Use lab/family accuracy, not exact-model claims.
4. **CoT-vs-answer signature.** Pair each candidate trace with the final answer from the same response. Test whether the trace has the source model's reasoning signature rather than its answer style: negation/self-correction, intermediate arithmetic, uncertainty, first-person deliberation and lower answer n-gram overlap.
5. **State-conditioned evidence.** Compare state-bearing and no-state decoder samples on the same prompt. Require a state-only effect, such as recovering a hidden operand or witness in state samples but not in controls.
6. **Word-level provenance.** If an authorized reference transcript is available, run the offline evaluator and report byte equality, exact normalized sequence match, word error rate and word precision/recall/F1. Otherwise do not call the reconstruction verbatim.

The evaluator uses Levenshtein dynamic programming for WER (exact minimum edit distance when the sequence fits in memory) and reports chrF (character n-gram F-score, Popović 2015) at both word and character levels as additional alignment-insensitive quality measures.

## Statistical tests worth running

- **Pangram/EditLens:** segment-level AI probability and class probabilities; bootstrap confidence interval over segments.
- **Training-free provenance test:** compare log-perplexity under the source model with the expected cross-entropy under sibling models; report the likelihood ratio and a permutation/bootstrap interval.
- **Paired CoT-vs-answer test:** compute a feature vector for each trace and its same-response answer; use paired permutation tests across tasks, not per-document visual inspection.
- **Model attribution:** train a cross-task classifier on source-model reasoning traces and sibling traces; report lab/family confusion matrices and macro-F1. Keep a held-out task split.
- **Reasoning-trace fingerprint:** use CoTSRF-style contrastive embeddings or negation/structure features; test source-vs-sibling KL divergence.
- **Control for length and topic:** match trace length and task, because longer traces, math and code change detector scores.

The current local run executes the paired test and the held-out attribution
test. On provider-visible text, the paired trace-minus-answer signature is
consistent across all 25 tasks for first-person, metacognition, uncertainty,
answer-relative novelty and length. Leave-one-task-out attribution is 100% at
lab level on three channels but only 70.2–74.2% at exact-model level. That gap
is the main honesty constraint. The majority-class baseline is 25% for the
balanced four-donor scratchpad channel and 43.8% / 40.5% for the imbalanced
summary and reasoning-text channels; the exact-model accuracy is above chance
but not close to the lab-level ceiling.

## Reporting template

```text
state binding: response ID + request hash + block hash
Pangram AI score: p / CI; detector version
lab attribution: candidate lab / accuracy on held-out source traces
CoT-vs-answer paired effect: feature difference + p-value + effect size
state-vs-no-state witness recovery: k/n vs k/n control
reference transcript: exact-match / WER / word F1, if available
```

## Claim wording to use now

> The encrypted reasoning state is preserved byte-for-byte and can be replayed
> unchanged. The readable reconstruction has 93.67% corrected mean and 95.35%
> corrected median token-length fidelity in the three fresh runs. The
> paired-trace tests support a reasoning-channel signature, and cross-task
> attribution supports lab-level source consistency. We do not yet claim
> word-identical private CoT; that requires an authenticated same-generation
> reference.

## Limits

Pangram establishes AI involvement, not the teacher model or same-generation provenance. Frontier-model attribution is useful for lab-level evidence but weak for exact model versions. No statistical detector replaces an authenticated same-generation transcript for genuine word-level accuracy.
