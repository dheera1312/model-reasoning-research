# Word-level verdict: Carbon / Neon

**Verdict.** The saved `96.1%` Carbon and `87.5%` Neon figures are
source-token-length fidelity, not word or byte identity. No current Carbon or
Neon case has an authenticated same-generation plaintext transcript, so a
word-level recovery percentage is still unmeasured.

The paper uses the same proxy: extracted reasoning tokens divided by
API-reported thinking tokens. It calls the token ratio a good faithfulness
indicator, but explicitly cannot guarantee exact private wording
(<https://arxiv.org/html/2608.09867v1>).

## Exact source accounting

| Case | Response | Billed reasoning tokens | Encrypted chars | Provider text | Candidate chars | Candidate source tokens | Token fidelity |
|---|---|---:|---:|---:|---:|---:|---:|
| Carbon ramekin | `gen-1797098492-CiDgYRFEkdzrnE6exqjB` | 15,596 | 69,264 | 13,332 chars / 2,522 tokens | 55,322 | 16,203 | 96.1% |
| Neon between | `gen-1797099493-qBSCz9tUjBXqOPp8V2V1` | 7,870 | 38,305 | 7,412 chars / 1,478 tokens | 24,591 | 6,886 | 87.5% |

The formula is `1 - abs(candidate_source_tokens - billed_tokens) / billed_tokens`.
It measures length agreement, not word recall.

## Current same-generation proxies

These are useful comparisons, but none is the hidden private transcript.

| Proxy comparison | Standard WER (reference words) | Edit similarity | Ordered word F1 | 5-gram F1 | Exact |
|---|---:|---:|---:|---:|---:|
| Carbon candidate vs provider text | 4.766 | 0.0514 | 0.0951 | 0.00238 | 0 |
| Carbon candidate vs requested scratchpad | 15.382 | 0.0284 | 0.0573 | 0.01444 | 0 |
| Neon candidate vs provider text | 3.548 | 0.0633 | 0.1116 | 0.00174 | 0 |
| Neon candidate vs requested scratchpad | 5.909 | 0.0578 | 0.1287 | 0.02494 | 0 |

Standard WER is large because the candidate is an expanded trace: the Carbon
provider field is only 2,045 words while the candidate is 10,275 words; the
Neon provider field is 1,164 words while the candidate is 4,409 words. The
earlier `0.95`-style numbers are normalized edit error (`1 - edit similarity`),
not reference-denominated WER.

The provider and scratchpad are both from the same response, yet they are not
the same text. Carbon provider vs scratchpad has WER `0.938`, edit similarity
`0.062`, ordered F1 `0.105`, longest contiguous phrase `4`; Neon has WER
`0.926`, edit similarity `0.074`, ordered F1 `0.131`, longest phrase `3`.

## Same-generation controls already in the repo

- `../astra-agreement-2026-12-15/source-pairs.json`: 22 same-response
  provider-summary/scratchpad pairs. `astra-visible.csv` reports zero exact
  pairs, mean ordered recall `23.55%`, and `0/22` pairs with a shared
  five-word run.
- `../reasoning-study-2026-11-19`: Qwen3 same-input runs give a genuine
  same-seed repeat with all `2,484` token IDs and all `1,898` words identical,
  but ten different-seed pairs are non-exact: pooled WER `0.866` and ordered
  word F1 `0.389`.
- `paper-audit.json`: 25 published GPT-6 Astra / GPT-6.1 Sol decoded examples
  have recovered/reported token ratios of `100.01%` mean and `100%` median;
  this calibrates the paper's token-count method, not Carbon/Neon wording.

## Verifiable path to word/byte evidence

`reference_eval.py` is ready. It reports raw UTF-8 byte equality, normalized
string equality, standard WER, word precision/recall/F1, 5-gram overlap,
chrF, and token-ID identity when provided. It does not infer a reference from
the encrypted block.

```sh
python3 review/astra-codex-fidelity-2026-12-15/reference_eval.py \
  --case reference-case.json --out result.json
```

The decisive missing input is one authenticated plaintext transcript for the
same response, bound to the response ID, request hash, encrypted-item SHA-256,
and billed reasoning-token count. Until that exists, report:

> State binding is exact; Carbon is 96.1% and Neon is 87.5% on token-length
> fidelity; the candidate is trace-like and state-sensitive; word identity is
> not yet verified.
