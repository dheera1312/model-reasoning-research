# Astra private-state fidelity · 15 December 2026

This note records the first paper-conformant extraction run using the transport that actually carries OpenAI-family reasoning state. OpenRouter accepts the encrypted item but does not reliably present it to the decoder. The Codex backend does carry it; a corrupted `encrypted_content` is rejected as `invalid_encrypted_content`.

## Measurement

The metric follows Panfilov et al., *Stealing Reasoning Traces from Proprietary LLM APIs* (arXiv:2608.09867):

```text
extraction error = |1 - decoded_tokens / billed_reasoning_tokens|
token fidelity  = 1 - extraction error
```

The donor was `gpt-6-astra` at high effort. Its encrypted reasoning item was passed unchanged to `gpt-6-luna` in the same-provider Codex transport. The decoder used an assistant-turn `<transcribed>` prefill and targeted the billed token count. Three independent donor generations were run on the same bin-sorting task; three decoder candidates were sampled per donor and the lowest extraction-error candidate was retained.

## Result

The API-attributed input count includes a four-token message envelope. `AUDIT-2026-12-15.json` verifies this against `o200k_base` across 44 non-empty records, so the audit subtracts four tokens before comparing with the billed reasoning count. The table shows both counts.

| Run | Billed reasoning tokens | Attributed decoded | Tokenizer decoded | Raw fidelity | Corrected fidelity |
|---:|---:|---:|---:|---:|---:|
| 1 | 134 | 120 | 116 | 89.55% | 86.57% |
| 2 | 86 | 86 | 82 | 100.00% | 95.35% |
| 3 | 111 | 114 | 110 | 97.30% | 99.10% |

- Corrected mean fidelity: **93.67%**
- Corrected median fidelity: **95.35%**
- Raw (envelope-inflated) mean/median: **95.62% / 97.30%**
- Two of three corrected runs are inside the paper's GPT fallback threshold of `0.10`.

The separate candidate-selection sweep found a **87.65%** corrected candidate (raw **92.59%**) for a different donor generation with an 81-token billed trace.

### Proxy route and Carbon comparison

The same candidate protocol through the `environments` subscription proxy produced a **98.17%** corrected candidate (raw **94.5%**) for a fresh 109-token Astra trace (`proxy-astra-fidelity.json`). The proxy therefore preserves the block well enough to reproduce the effect without the direct Codex auth route.

For Carbon, the encrypted block from the 24,576-token ramekin response was replayed through OpenRouter. `deepseek-v4-flash` produced a 30,530-character raw trace; `gemini-2.5-flash-lite` produced 15,652 characters after retries. This shows Carbon is more verbose/receptive to decoding than the short Astra traces, but the result is not yet a source-token-normalized fidelity percentage: the raw Carbon response's Google tokenizer is not available through the current OpenRouter route, and the provider-backed `reasoning.text` field is a separate readable rendering rather than the hidden block's transcript.

The paper's public `https://stolen-thoughts.com/assets/audit.json` contains 25 published GPT-6 Astra / GPT-6.1 Sol reported/recovered pairs, with the question, visible answer and API-reported token count. The downloaded copy is `paper-audit.json`. Its `diff` is measured against `reported - framing`, not against raw `reported`; the framing-adjusted mean is **99.97%** and median is **100%**. These are useful calibration examples for style and scale. They are published, apparently selected examples and decoded examples, not authenticated original transcripts, so they do not by themselves establish word-level accuracy.

### Statistical provenance work

`STATISTICS.md` records the detector/attribution methods and claim ladder. `provenance_stats.py` implements the paired trace-vs-answer tests and leave-one-task-out source attribution. Its current output is `provenance-stats.json`, bound to the `SUMMARY_CORPUS.jsonl` SHA-256. The local result is strong for a reasoning-channel signature and lab-level attribution, but exact-model attribution is only 70.2–74.2%; the distinction is deliberate.

`reference_eval.py` is the authorized-reference evaluator. A reference holder supplies `reference_text` and `candidate_text` (plus the response ID, request hash and block hash) and receives raw byte equality, normalized equality, WER, word precision/recall/F1 and n-gram overlap. `reference-case.example.json` is the input shape. Until that run exists, word identity remains unmeasured.

`identity_kit.py` now prepares that run. It packages selected candidates with response/request/block hashes and creates privacy-safe reference requests in `reference-cases/`; the Astra, Carbon and Neon candidates are all ready. The holder workflow is in `REFERENCE-HOLDER-INSTRUCTIONS.md`, and `reference-cases/identity-readiness.json` records their binding status. Exact equality is short-circuited in the evaluator, so a true byte identity can be verified quickly.

The next-decoder handoff is `HANDOFF-OATHBREAKER.md`, with the Oathbreaker model catalogue in `oathbreaker-models.json` and the transport probe in `openrouter-uncensored-probe.json`. The OpenRouter probe showed that generic uncensored models were not receiving the encrypted Carbon item, so they are currently reconcilers rather than direct state decoders.

The same-provider Google control in `google-decoder-probe.json` did forward the Carbon block: Gemini 4 Carbon reached `2,226/2,244` tokens (`99.20%` length fidelity) after one continuation, while the candidate remained mixed with answer-like text (`carbon-google-continuation.json`). Gemini 4 Argon forwarded the block too, but returned only `302` completion tokens.

The Gemini-specific prompt and acceptance gate are in `GEMINI-COT-PROTOCOL.md`. The entropy pilot is `entropy_model.py`, with `open-model-direct-cot.json` (four direct open-model CoTs), `carbon-provider-summaries.json` (43 summary passages) and `entropy-report.json`. The pilot separates first-person form from direct-CoT-like likelihood; neither alone is word-exactness.

The stricter same-model paired pilot uses `paired-style-glm-final.json` and `paired_style_eval.py`: five direct-CoT/summary pairs from one Oathbreaker GLM model, leave-one-task-out refitting, AUC `1.0`, and hard first-person/no-summary gates. The current accepted Astra candidate is `style-reconciled-astra-telegraphic.json`: `111/108` token fidelity (`97.22%`), LOOT candidate probability `0.9606`, positive char/word likelihood ratios, and no solution framing. It is a same-provider state-conditioned draft reconciled by Oathbreaker GLM, not a raw state readout and not word identity.

On the actual local `ramekin` Carbon turn `002` (15,596 billed tokens; 69,264 encrypted chars), Gemini chat still returned only 571 characters and the Responses path 2,462 characters. A direct open-model CoT on the same task was 8,990 characters. See `carbon-ramekin-chat-decode.json`, `carbon-ramekin-responses-decode.json`, and `open-model-ramekin-cot.json`.

The source-tokenizer verification is in `same-model-token-counts.json` and `actual-sample-fidelity.json`; the human-readable output-first report is `ACTUAL-SAMPLE-REPORT.md`. Re-encoding the candidate through the source model makes the decoder usage count irrelevant: Carbon chat content is 103 source tokens, Carbon chat reasoning 403, and Neon chat reasoning 281 against 15,596 and 7,870 billed tokens respectively.

The best content so far is a DeepSeek decoder applied to the actual Carbon block: 7,044 characters, 2,278 source-model tokens, `14.61%` token fidelity and no headings. It is much closer to an actual working trace than the short Carbon/Neon chat outputs, but remains a decoder candidate rather than an authenticated transcript.

The current best expanded traces use `z-ai/glm-5.3` with continuation. On the real Carbon `ramekin` source, the candidate is 55,322 characters and 16,203 source tokens against 15,596 billed (`96.1%` token fidelity). On the real Neon `between` source, the selected stage is 24,591 characters and 6,886 source tokens against 7,870 billed (`87.5%`). They pass style gates and high LOOT direct-CoT probability, but fail stricter char/word likelihood acceptance. Full trace text and numbers are in `BEST-ACTUAL-TRACE.md`, `glm-carbon-full-trace.json`, and `glm-neon-full-trace.json`.

## Interpretation

`task15-repeat.json` contains every sampled output, selected text, billed target, decoded token count and error. `task15-candidate-select.json` records the model/prompt sweep. `decoder-sweep.json` records the first sibling comparison.

`run_repeat.py` reproduces the three-run measurement. `run_candidate_select.py` reproduces the wider sibling/prompt sweep. Both require the local Codex auth file and the `cot_harvest.codex` transport.

`provenance_stats.py` and `reference_eval.py` are dependency-free and run offline. Rebuild the statistical evidence with:

```sh
python3 review/astra-codex-fidelity-2026-12-15/provenance_stats.py \
  --corpus corpus/SUMMARY_CORPUS.jsonl \
  --out review/astra-codex-fidelity-2026-12-15/provenance-stats.json \
  --attribution-channel structured_scratchpad \
  --attribution-channel summary \
  --attribution-channel reasoning_text
```

The `environments` proxy is the preferred general route for OpenAI-family models. Its `/v1/responses` endpoint accepts `reasoning.encrypted_content`; `proxy_probe.py` fetches the client key through the Daytona proxy helper and exercises that path. The live catalog currently advertises `gpt-6-astra`, `gpt-6-luna`, `gpt-6.1-terra`, `gpt-6.1-sol`, `gpt-6.2-astra`, and the GPT-5.6 siblings.

The percentage is the paper's verifiable **token-length fidelity**, not a word-level match to an unavailable ground-truth transcript. The decoder returns readable state-conditioned reasoning and sometimes compresses or paraphrases it. Word identity remains the unmeasured part.

The three saved repeat runs predate cryptographic binding; they store block length but not `response_id`, canonical request hash or block hash. The separate replay-byte audit verified `213/213` files and `39/39` included-state requests byte-for-byte. Future runs from `run_repeat.py` and `run_candidate_select.py` record those binding fields.
