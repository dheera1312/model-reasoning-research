# Statistical provenance methods for Ensoul

## Short version

There are two different questions:

1. **Is this text model-generated at all?** Supervised detectors and
   likelihood tests answer this.
2. **Did this exact model generate this exact private trace?** State binding,
   source attribution and an authorized reference transcript answer this.

No detector turns a stochastic decoding into a byte-exact private transcript.
The defensible package is a claim ladder, not one headline percentage.

## Claim ladder

| Layer | Evidence | What it establishes | What it does not establish |
|---|---|---|---|
| **State binding** | Response ID, request hash, encrypted-item SHA-256, turn/order | The saved state is exactly the state returned by the provider and replayed | That its plaintext has been recovered |
| **Length fidelity** | `1 - abs(1 - decoded_tokens / billed_reasoning_tokens)` | The decoded trace has plausible scale relative to the hidden reasoning budget | Word order or wording |
| **AI authorship** | Pangram/EditLens class probabilities | The candidate behaves like generated text | Which model or exact generation |
| **Lab attribution** | Cross-task classifier / held-out confusion matrix | The candidate is statistically consistent with a model family | Exact model identity |
| **CoT signature** | Paired trace-vs-answer tests | The text has deliberation-style structure relative to the answer | That the structure is unique to the teacher |
| **Causal state test** | State-bearing vs public-only continuations | The opaque state carries response-specific information | A transcript of every private token |
| **Reference exactness** | Byte equality, normalized equality, WER, word F1 | Word/byte agreement with an authenticated reference | Anything beyond the supplied reference |

The right wording is layered:

> The encrypted state is byte-identical to the saved provider item. The decoded
> candidate has measured token-length fidelity. Detector and paired-trace tests
> support a reasoning-style signature and lab-level provenance. Word-level
> identity is reported separately when an authenticated reference is available.

## If Ensoul asks for one percentage

Do not collapse the layers into one number without a calibration dataset. The
honest primitives are:

```text
token-length fidelity = 1 - |decoded_tokens / billed_tokens - 1|
raw byte exactness    = 1[UTF-8 bytes equal]
normalized exactness  = 1[NFC/LF/whitespace-normalized strings equal]
word accuracy         = max(0, 1 - WER)
word agreement        = word precision/recall/F1
sequence agreement    = token or word LCS / alignment ratio
ngram agreement       = n-gram precision/recall/F1
```

The current Astra result has a measured token-length fidelity, but no reference
value for the other rows. That is the correct place to write `pending`, not
`100%`, until the reference is run.

## Methods people use

### 1. Supervised text detectors

Pangram, GPTZero, Ghostbuster and similar systems learn a decision boundary
between human and generated text. Pangram's API returns a headline class,
segment labels, and (in 4.1) three-class posterior probabilities.

- **Statistic:** `P(AI)`, `fraction_ai`, or per-window class probabilities.
- **CoT-vs-answer use:** run the detector on the trace and on the same
  response's answer; analyze paired differences across tasks.
- **Strength:** good AI-vs-human sensitivity and a usable external baseline.
- **Limit:** the published benchmark is on ordinary visible answers, not
  hidden reasoning or a decoder candidate. It is not exact-model attribution.
  Pangram's benchmark also excludes short, math and coding prompts; a math-heavy
  private CoT is therefore out of the exact calibration population.

Pangram's own published results give calibration anchors:

- GPT-6 Astra: `982/986` fully-AI classifications, `99.59%` accuracy on the
  published set (`https://www.pangram.com/blog/can-pangram-detect-gpt-6-astra`).
- GPT-6.1 Sol: `2,188/2,215` classifications, `98.78%` accuracy; separate
  high/medium settings are `98.73%` / `98.83%`
  (`https://www.pangram.com/blog/can-pangram-detect-gpt-6-1-sol`).
- Pangram's public page reports a `1 in 10,000` human-text false-positive rate.

These are detector-specific and benchmark-specific. Do not relabel `99.59%`
as "99.59% chance this is Astra" or as "99.59% of the private CoT recovered."

### 2. Continuous AI-edit scoring

EditLens (ICLR 2026, `pangram/editlens_roberta-large`) scores the extent of AI
intervention on a continuous `[0,1]` axis and returns a four-bucket
distribution: human, lightly edited, heavily edited, fully generated.

- **Statistic:** expected bucket score and full bucket distribution.
- **CoT-vs-answer use:** paired score differences can test whether the model's
  reasoning register is reliably distinguishable from its polished answer.
- **Strength:** retains mixed/assisted structure rather than forcing a binary.
- **Limit:** it is trained for AI-edit extent, not source-model identity.

The public Space was used for a single controlled pilot pair (`editlens-pilot.json`);
it produced `0.99` for a trace and `1.00` for its answer. That is anecdotal
until the service or a local model can score a stratified sample.

### 3. Likelihood curvature

DetectGPT and Fast-DetectGPT test whether the observed text has higher
likelihood under a model than perturbations of the same text. A common form is

```text
curvature(x) = log p_theta(x) - E_{x' ~ q(. | x)} log p_theta(x')
```

The original text being unusually high-likelihood relative to local
perturbations is evidence for model generation. Fast-DetectGPT replaces the
expensive perturbation expectation with a single conditional sample.

- **Data needed:** token log-probabilities from the candidate model.
- **CoT-vs-answer use:** compute the same statistic for the trace and answer;
  use the paired difference. This is more informative than a raw perplexity
  comparison because reasoning traces and answers have different lengths and
  registers.
- **Limit:** white-box or logprob access is required. The hidden reasoning item
  itself is not directly scorable; only the decoded candidate is.

### 4. Cross-model likelihood ratios

Binoculars-style methods compare the candidate under two related models, or
compare source-model and sibling-model log-likelihoods:

```text
LLR(x) = sum_t [ log p_source(x_t | x_<t) - log p_sibling(x_t | x_<t) ]
```

Report a paired bootstrap interval over tasks or blocks, not one document's
log-probability. A positive LLR is evidence for the source model only after
calibration on held-out known-source traces.

- **CoT-vs-answer use:** fit the ratio on reasoning traces and test whether it
  carries over to answers; a detector that works only on answers is not
  evidence for a private reasoning trace.
- **Limit:** exact-model likelihood may be close among sibling models; lab-level
  evidence is usually more stable.

### 5. Stylometric / fingerprint attribution

Train a classifier on known source traces and held-out sibling traces. Use
word n-grams, punctuation, function words, discourse markers and character
n-grams. Split by task, not by random document, so the classifier cannot
memorize prompt content.

Report:

- lab-level confusion matrix and macro-F1;
- exact-model confusion matrix and macro-F1;
- task-cluster bootstrap CI;
- majority-class and uniform-chance baselines.

This is the most direct local test of "does the trace look like model X rather
than its siblings?" It is not a substitute for a same-generation reference.

### 6. Paired CoT-vs-answer tests

For each response, compute a feature vector `f(trace) - f(answer)`. Pairing
controls the prompt, task, and generation. Use task-level aggregation,
two-sided sign or permutation tests, Holm correction across features, and a
task-cluster bootstrap CI.

Features worth testing:

- first-person deliberation (`I`, `we`, `let me`);
- metacognitive planning (`I need`, `I should`, `we can`);
- uncertainty/hedges (`maybe`, `perhaps`, `might`, `seems`);
- self-correction (`wait`, `actually`, `instead`, `recheck`);
- verification language (`check`, `verify`, `confirm`);
- logical/sequencing connectives;
- answer-relative 5-gram novelty;
- log trace/answer length ratio.

Interpretation is comparative, not forensic: a significant paired effect says
the reasoning channel has a distinct statistical register. It does not say the
register is unique to Astra or that every token is present.

### 7. State-ablation / hidden-witness tests

Run the decoder twice with the same prompt and answer, changing only the opaque
state item. For a categorical witness:

- use McNemar's test on paired success/failure;
- report `k/n` state-bearing successes and `k/n` public-only controls;
- keep the task and follow-up identical.

This is the strongest causal evidence that the state item carries a specific
response-level choice. It still does not reveal the whole private transcript.

### 8. Reference-transcript metrics

When an authorized same-generation transcript exists, report all of:

- raw UTF-8 byte equality;
- raw string equality;
- normalized string equality (NFC, line endings, whitespace, casefold);
- word error rate;
- word precision / recall / F1;
- aligned match ratio and n-gram precision/recall/F1;
- token-sequence equality if token IDs are available.

`reference_eval.py` implements these. A normalized match must never be reported
as a byte-exact match.

### 8a. Operational identity kit

`identity_kit.py` now packages a selected candidate into a
`reference-request.json` with the response ID, canonical request SHA-256,
encrypted-block SHA-256, billed reasoning-token target, candidate SHA-256 and
selection provenance. `REFERENCE-HOLDER-INSTRUCTIONS.md` tells the holder to add
only the raw `reference_text`, run `reference_eval.py`, and return the result
JSON rather than the transcript.

Three priority requests are ready in `reference-cases/`:

- `astra-telegraphic.reference-request.json`, fully bound to the Astra donor;
- `carbon-ramekin-002-glm.reference-request.json`, bound to Carbon `002`;
- `neon-between-002-glm.reference-request.json`, bound to Neon `002`.

`identity-readiness.json` records all three as `ready_for_reference_holder`
with complete response/request/block/token bindings. A temporary exact-text
round-trip verified the evaluator path; it is not reference evidence. The
evaluator also short-circuits exact equality so a true byte-identity result is
fast while retaining all metric fields.

### 9. Calibration, conformal p-values and held-out error rates

Detector and classifier scores are not probabilities of provenance until they
are calibrated on the source/sibling regime that will actually be claimed. Keep
a task-disjoint calibration split of known source traces and known sibling or
public-only controls. Choose the score and threshold before evaluating the
candidate, then report:

- true-positive rate at the chosen threshold;
- false-positive rate on each control;
- task-cluster confidence intervals;
- the actual number of calibration and evaluation tasks.

For a one-sided conformal check, define `s(x)` as a nonconformity score (for
example, the negative source-vs-sibling likelihood ratio, or `1 -` the
classifier's source score). With `n` calibration scores from the source class,
the candidate's conformal p-value is

```text
p = (1 + #{i: s_calibration_i >= s_candidate}) / (n + 1)
```

This is a finite-sample, distribution-free consistency test under
exchangeability. It is stronger and more honest than reporting an uncalibrated
softmax as a "probability the model generated this."

### 10. CoT fingerprint embeddings (CoTSRF-style)

CoTSRF treats the reasoning path itself as the fingerprint. It collects
multiple responses from the source model, uses two source responses as a
positive pair and a benign-model response as a negative, trains a contrastive
feature extractor, and compares source/suspect distance distributions with a
calibrated KL-divergence threshold. The published results report high TPR and
low FPR on small open models, but the method requires a training set of known
source and negative-model CoTs.

- **Statistic:** contrastive CoT-feature distances, `KL(D_source || D_suspect)`,
  threshold and held-out TPR/FPR.
- **Use here:** the local 25-task corpus can support a small pilot, but the
  model labels and channels must be held fixed and split by task.
- **Limit:** sibling models can have very similar reasoning paths; exact-model
  separation should be evaluated, not assumed from lab-level separation.

## What counts as proof

- **Byte identity to the provider item:** deterministic, given the saved bytes,
  hash and replay transcript.
- **Word identity to the private transcript:** only measurable against an
  authenticated same-generation reference.
- **Same-model provenance:** a calibrated, task-disjoint discrimination result,
  not a stylistic impression or an AI-vs-human detector.
- **End-to-end claim:** the conjunction of state binding, reconstruction
  fidelity and source evidence. Each layer should carry its own number and
  limitation.

## Current local results

The generated `provenance-stats.json` uses
`corpus/SUMMARY_CORPUS.jsonl`, corpus SHA-256
`45591260b76cb79143ebf09feb7233873cb0203da2dc333d701244d91b3b64a1`.
The primary stratum is provider-visible text (`summary`, `reasoning_text`,
`native`), `177` records across `25` task IDs.

Paired trace-minus-answer effects, with task-level Holm correction:

| Feature | Task-level mean | 95% cluster bootstrap CI | Positive tasks | Holm p |
|---|---:|---:|---:|---:|
| first-person per 1k words | `+38.35` | `[+36.55, +39.92]` | `25/25` | `5.4e-7` |
| metacognition per 1k words | `+22.87` | `[+22.28, +23.45]` | `25/25` | `5.4e-7` |
| uncertainty per 1k words | `+5.60` | `[+4.92, +6.38]` | `25/25` | `5.4e-7` |
| self-correction per 1k words | `+0.56` | `[+0.32, +0.79]` | `21/25` | `0.0036` |
| answer-relative 5-gram novelty | `+0.999` | `[+0.998, +0.999]` | `25/25` | `5.4e-7` |
| log length ratio | `+1.36` | `[+1.25, +1.49]` | `25/25` | `5.4e-7` |

The broader all-channel stratum (`625` records) shows the same direction for
first-person, metacognition, uncertainty, self-correction and length. The
verification and discourse features are not stable across strata; they should
not be used as headline evidence without further calibration.

For external scale calibration, the paper's public `paper-audit.json` contains
25 reported/recovered pairs (20 Astra, 5 Sol): mean framing-adjusted
token-length fidelity `99.97%`, median `100%`. The file's `diff` uses
`reported - framing`, not raw `reported`. These are published, apparently
selected examples, not a random sample and still not word references.

The same-provider Google control in `google-decoder-probe.json` shows that the
Carbon block is actually forwarded: Gemini 4 Carbon's block prompt has `2,850`
tokens versus `602` without it. One continuation produced `2,226` completion
tokens against a `2,244` billed target (`99.20%` length fidelity) for this
donor. The output in `carbon-google-continuation.json` is still mixed with an
answer-like section, so this is not yet a clean transcript.

On the actual local `ramekin` Carbon source `002.response.json`, the donor has
`15,596` billed reasoning tokens, `13,332` provider-text characters and a
`69,264`-character encrypted block. Gemini chat returned `571` characters
(`1,764` completion tokens) and the Responses reasoning-item path returned
`2,462` characters (`1,999` tokens). A direct open-model CoT on the same task
was `8,990` characters. The Gemini paths are still compressed summaries.

The best expanded trace now uses `z-ai/glm-5.3` with staged continuations on
the actual Carbon block: `55,322` characters and `16,203` source-model tokens
against `15,596` billed (`96.1%` token fidelity). The Neon version is `24,591`
characters / `6,886` source tokens against `7,870` billed (`87.5%`). The full
texts are in `BEST-ACTUAL-TRACE.md` and the two `glm-*-full-trace.json` files.
These are the first genuinely trace-like candidates; word identity is still a
separate reference-based measurement.

A local screen against the five-pair GLM style evaluator found that both
expanded candidates pass the hard style gates and have high cross-fitted
direct-CoT probabilities (`0.9989` Carbon and `0.9028` Neon), but their
character/word LLRs are negative (`-0.170/-1.268` Carbon and
`-0.169/-1.158` Neon). They therefore pass a form screen but do not pass the
stricter likelihood-and-style acceptance rule.

### Entropy/modelling pilot

`open-model-direct-cot.json` contains four direct CoTs from
`deepseek/deepseek-v4.1-flash` on open prompts. `carbon-provider-summaries.json`
contains 43 Carbon provider-summary passages. `entropy_model.py` trains
character and word n-gram likelihood models on the direct-CoT and summary
classes, then scores candidates.

The pilot character-model AUC for direct CoT versus summary is `1.0` on this
small sample (different models). The best first-person/no-heading Gemini candidate
had a small direct-like likelihood ratio (`+0.052`); its style was
`17.70` first-person-present markers per 1k words with `0` headings. A mixed
answer-like continuation was more direct-like in entropy (`+0.247`) but had
`0` first-person-present markers and `4` headings. The provider summary was
summary-like (`-0.248`), as expected.

This is a screening result, not Pangram and not an exact-model certificate. It
does show that “first-person” and “direct-CoT-like entropy” are separate
measurements and both should be reported.

The stricter same-model pilot (`entropy-report-same-model.json`) uses five
DeepSeek direct CoTs and five DeepSeek concise summaries from the same prompts.
Character n-gram separation has pilot AUC `1.0`; word n-gram separation has
`0.8`; this is a 5/5 training set, not a calibrated detector. The direct CoT
reference is the highest-LLR text; the Gemini style-length candidate is between
the direct and summary classes. A larger task-disjoint calibration set is still
required.

The Gemini prompt, block-forwarding control and acceptance gate are in
[GEMINI-COT-PROTOCOL.md](GEMINI-COT-PROTOCOL.md).

### Paired same-model style gate

`generate_paired_style_data.py` created five complete task pairs from
`oathbreaker-glm-5.3-flash`: one visible direct-CoT request and one concise
summary request for each task. The merged file is
`paired-style-glm-final.json`. `paired_style_eval.py` refits character/word
models and a logistic classifier with leave-one-task-out, then applies hard
style gates.

The five-pair pilot gives AUC `1.0`, confusion `5/5 direct` versus `5/5
summary`, and task-cluster bootstrap CI `[1.0, 1.0]`. This is a screening
result: the classifier is not yet calibrated, and the confidence interval is
too narrow to advertise.

The first Astra candidate accepted by both likelihood and style gates is in
`style-reconciled-astra-telegraphic.json`. Its token fidelity is `97.22%`
(`111` counted tokens against a `108`-token donor target). Its full-model
paired classification probability is `0.9622`; the candidate score is instead
the mean of five leave-one-task-out refits, `0.9606`. Character and word LLRs
are positive (`+0.384` and `+0.318`); it passes first-person, no-markdown,
low-summary and no-solution gates. The workflow was: same-provider Astra
decoded the encrypted state, a disclosed first-person style seed controlled the
opening, and Oathbreaker GLM reconciled style from that draft. Therefore the
final text is a state-conditioned, style-reconciled candidate, not a direct raw
state readout and not authenticated word identity.

### Existing causal controls

The repository already contains state-ablation evidence that is stronger than
a style score:

- `review/astra-dense-49/findings.md`: all four same-state continuations
  recovered the withheld factor pair; all four public-only controls returned
  `null`.
- `review/astra-same-call-witness/findings.md`: with A's state, 3/3
  continuations returned A's certificate; with B's state, 3/3 returned B's.
  The prompt-plus-`YES` controls split 1/1/1 across A, B and another valid
  certificate.

These controls show that the opaque state carries response-specific
information. They still do not measure word identity to the private trace.

These tests support a **reasoning-channel signature**, not exact source
identity. The same prompt suite has only `25` task clusters, which is why the
intervals and external replication matter.

## Attribution result

The current classifier is a multinomial Naive Bayes model over word unigrams,
word bigrams, punctuation and character 4-grams (sliding window over the
lowercased text, prefixed `c4:`), trained with
leave-one-task-out splits. It never sees a task in both train and test.

| Channel | Records | Lab accuracy | Exact-model accuracy | Exact-model macro-F1 |
|---|---:|---:|---:|---:|
| structured scratchpad | 100 | `100%` | `73.0%` | `0.724` |
| provider summary | 89 | `100%` | `74.2%` | `0.611` |
| provider reasoning text | 84 | `100%` | `70.2%` | `0.577` |

The majority-class baselines are `25%` (four balanced donors) for the
structured scratchpad, `43.8%` (Astra has 39 records) for the provider
summary, and `40.5%` (Gemini has 34 records) for the provider reasoning text.
The uniform-chance baselines are `25%`, `33.3%` and `33.3%` respectively.

Uniform chance is `50%` for the two-lab task and `25%` (or `33.3%` for the
three-model channels) for exact-model tasks. These are task-held-out results,
not random-document splits.

The exact-model classifier mostly confuses sibling OpenAI models (`Astra` vs
`Sol`) and sibling Google models (`Argon` vs `Gemini`). This is consistent with
the published finding that lab-level attribution is easier than exact-model
attribution. It is also a warning: do not turn a lab-level score into a
same-model certificate.

The external zero-shot attribution study (Desai et al., arXiv:2611.26216) is a
useful reality check: GPT-6.1 Sol named the correct lab for `58.8%` of
big-three texts but the exact model for `0.1%`; the best exact-model result in
that study was only `10.7%`. Our `100%`/`72%` figures are on a small, curated,
channel-matched corpus, not a replacement for that broader benchmark.

## What to send Ensoul

Send a certificate with these fields, not a single opaque percentage:

```text
state_sha256: ...
request_sha256: ...
response_id: ...
billed_reasoning_tokens: ...
decoded_tokens: ...
token_length_fidelity: ...
pangram_or_editlens: version / text window / score / CI
lab_attribution: held-out accuracy / confusion matrix / task split
cot_vs_answer: paired effect / test / correction / CI
state_vs_no_state_witness: k/n vs k/n control
reference_exactness: byte / normalized / WER / word F1 / n-gram F1
claim: ...
```

If the provider cannot release a reference, ask two specific questions:

1. Is `reasoning_details[].data` raw ciphertext decryptable to contiguous
   reasoning text, or an opaque provider-state object?
2. Can an authorized holder retrieve or evaluate the same-generation plaintext
   for the packaged response IDs?

If the reference is unavailable, say so explicitly:

> We preserve the encrypted state exactly and reconstruct readable reasoning
> at high token-length fidelity. Our detector evidence supports AI authorship
> and lab-level source consistency. We do not yet claim word-identical private
> CoT; that requires an authenticated same-generation reference transcript.

## References and anchors

- Panfilov et al., *Stealing Reasoning Traces from Proprietary LLM APIs*:
  `https://arxiv.org/abs/2608.09867`.
- Pangram, *Can Pangram Detect GPT-6 Astra?*:
  `https://www.pangram.com/blog/can-pangram-detect-gpt-6-astra`.
- Pangram, *Can Pangram detect GPT-6.1 Sol?*:
  `https://www.pangram.com/blog/can-pangram-detect-gpt-6-1-sol`.
- Pangram 4.1 model card:
  `https://www.pangram.com/research/model-card/pangram-4-1`.
- Pangram 4 technical report: `https://arxiv.org/abs/2607.27183`.
- EditLens, ICLR 2026: `https://arxiv.org/abs/2510.03154`.
- DetectGPT: `https://arxiv.org/abs/2301.11305`.
- Fast-DetectGPT: `https://arxiv.org/abs/2310.05130`.
- Binoculars: `https://arxiv.org/abs/2401.12070`.
- Ghostbuster: `https://arxiv.org/abs/2305.15047`.
- CoTSRF: `https://arxiv.org/abs/2505.16785`.
- Desai et al., *Frontier models need only one text to unmask its human or AI
  author*: `https://arxiv.org/abs/2611.26216`.
