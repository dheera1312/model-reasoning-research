# Handoff: Oathbreaker next pass

## Bottom line

Oathbreaker is useful, but it should not be treated as a magic direct reader of
OpenAI or Carbon state. The transport has to be tested first.

- **Astra/OpenAI state:** the encrypted item is understood by the same-provider
  OpenAI route. Oathbreaker hosts GLM/DeepSeek/Kimi/Qwen, not GPT, so it cannot
  directly decrypt an OpenAI block unless its gateway explicitly forwards an
  opaque reasoning item.
- **Carbon/Google state:** a Google endpoint is required to process the opaque
  item. OpenRouter returned `404` when an encrypted Carbon item was sent to a
  non-Google route.
- **Oathbreaker's real value:** if its endpoint forwards `reasoning_details`, it
  can provide multiple independent decodes. Even when it does not, its
  abliterated models can reconcile several already-decoded transcripts, copy
  chunks under length control, and produce independent candidates for
  consensus.

RouterHub was only a discovery/control source. No RouterHub account or spend is
needed.

## Current transport evidence

`openrouter-uncensored-probe.json` records a fresh Carbon generation and three
conditions: encrypted block, provider text only, and no reasoning item.

- Carbon donor: `2,244` billed reasoning tokens and a `12,629`-character
  original encrypted block (`fbd2c8b7147c017b694f70c2505c1eb4e2a4c475415ff96e0829a47be5b30400`).
  The donor file also carries a separate `14,344`-character continuation item
  with ID `gemini-continuation`; do not mix it into the `2,244`-token target.
- Gemini 2.5 Flash Lite: the block condition failed with the provider-endpoint
  error; text-only and no-block were identical at `349` prompt tokens.
- DeepSeek V4 Flash: all three conditions were `347` prompt tokens.
- Cydonia 24B: all three conditions were `524` prompt tokens.
- Hermes 4 405B: all three conditions were `379` prompt tokens.
- Oathbreaker GLM: `block` and `text_only` fail with HTTP `400` because the
  endpoint rejects `reasoning_details`; `none` succeeds at `379` prompt tokens.

Equal prompt-token counts mean those routes are not forwarding the encrypted
item. Their outputs are candidates/reconciliations, not state readouts.

### Same-provider Google control

`google-decoder-probe.json` shows the opposite result for Google models:

- Gemini 4 Argon: block `2,850` prompt tokens vs no-block `602`, so the block
  is forwarded. Its block output was only `302` completion tokens, so it did not
  reproduce the trace length.
- Gemini 4 Carbon: block `2,850` prompt tokens vs no-block `602`, output `1,742`
  tokens. One continuation added `484` tokens, giving `2,226` total against a
  `2,244` billed target: **99.20% token-length fidelity** for this donor.

The combined Carbon candidate is in `carbon-google-continuation.json`. It is
still not a clean word-exact transcript: the first response contains a closing
`</transcribed>` and then an answer-like section, and the continuation is part
of the same mixed output. Treat the 99.2% as a length result, not word identity.

## Oathbreaker models

The live catalogue is saved in `oathbreaker-models.json`. Start with:

| Model ID | Input USD/M | Output USD/M | Context | Why |
|---|---:|---:|---:|---|
| `oathbreaker-glm-5.3-flash` | 0.40 | 1.20 | 131k | cheapest fast abliterated candidate |
| `oathbreaker-deepseek-v4.1-flash` | 0.40 | 1.20 | 262k | cheap long-context candidate |
| `oathbreaker-deepseek-v4.1-flash-1214` | 0.40 | 1.20 | 262k | dated DeepSeek control |
| `oathbreaker-glm-5.3` | 3.00 | 4.00 | 131k | stronger GLM control |
| `oathbreaker-kimi-k3.1-pro` | 4.50 | 7.00 | 524k | long-context last resort |
| `oathbreaker-qwen4-35b-a3b` | 0.16 | 0.48 | 65k | very cheap control |

## Run the transport gate first

Set the key locally and run the three-arm probe against one Oathbreaker model:

```sh
export OATHBREAKER_API_KEY=...
python3 review/astra-codex-fidelity-2026-12-15/oathbreaker_probe.py \
  --donor review/astra-codex-fidelity-2026-12-15/openrouter-uncensored-probe.json \
  --model oathbreaker-glm-5.3-flash \
  --out /tmp/oathbreaker-glm-probe.json
```

Read `prompt_tokens`, not just output length:

- **Block condition has a larger prompt count than text-only/no-block:** the
  encrypted item is reaching the model. Compare decoded length against the
  donor's billed reasoning tokens.
- **All three prompt counts equal:** the encrypted item is dropped. Use the
  model as a reconciler/candidate generator, not as a state decoder.
- **Block condition errors:** the endpoint rejects the reasoning item; preserve
  the exact error in the handoff.

The script computes `token_fidelity = 1 - |decoded_tokens / billed_tokens - 1|`.
It does not call that word accuracy.

## Then use Oathbreaker where it adds real value

1. **Independent Carbon decoder.** If `--donor` shows a prompt-token increase,
   run the cheapest GLM/DeepSeek IDs and retain every candidate. A candidate is
   useful only if it changes the decoded trace, not if it merely restates the
   visible answer.
2. **Consensus/reconciliation.** Feed 3–5 candidate decodes from
   `carbon-deepseek-exact.txt`, `carbon-gemini-retry.txt`, and the Oathbreaker
   decoder to `oathbreaker-glm-5.3-flash`. Ask for a consensus transcription
   with no new facts. Score candidate-to-consensus word F1 and length fidelity;
   do not add a candidate that only increases length.
3. **Astra post-processing.** The actual Astra state decode remains on the
   Codex/proxy OpenAI route. Use an Oathbreaker model only after that decode,
   to reconcile/clean multiple Astra candidates. It cannot recover tokens absent
   from all OpenAI decoder outputs.
4. **Chunk continuation.** If a long trace hit a decoder output cap, run
   non-overlapping chunk continuations and stitch only at exact boundaries.
   Reject any stitch that adds a sentence not present in a candidate.
5. **Reference calibration.** Run `reference_eval.py` against one authorized
   same-generation transcript. This is the only step that converts the work
   from token fidelity to word/byte evidence.
   Use `identity_kit.py` and `reference-cases/identity-readiness.json`. The
   Astra, Carbon and Neon request packets are already cryptographically bound.
   The holder adds only `reference_text`, runs the evaluator, and returns the
   result JSON.

## Pangram-like entropy/model check

Generate direct CoT from at least one Oathbreaker model with reasoning visible.
Generate a summary/answer for the same prompts. Build a model on the two text
classes, then score the decoder candidates. The local pilot is
`entropy_model.py`; its inputs are `open-model-direct-cot.json`,
`carbon-provider-summaries.json`, and `entropy-report.json`.

Use held-out prompts and report both:

- n-gram/compression entropy features and likelihood ratio;
- first-person-present, summary-marker, heading and bullet rates.

Length alone is not enough. A candidate can look direct-like by entropy while
still being a summary in first-person clothing.

The five-pair GLM pilot now lives in `paired-style-glm-final.json` and is scored
by `paired_style_eval.py`. It reports AUC `1.0`, `5/5` direct versus `5/5`
summary, task-cluster bootstrap CIs, and hard style gates. The current accepted
Astra candidate is `style-reconciled-astra-telegraphic.json` (`97.22%` token
fidelity, positive char/word LLRs, no solution framing). Its candidate score is
the cross-fitted LOOT mean `0.9606`, not the full-model `0.9622`. Treat this as
state-conditioned draft plus Oathbreaker style reconciliation, not direct state
reading or word identity.

## Spend

Thread-level metered OpenRouter spend is approximately **$1.95** after the
same-provider Google, style, word-ladder, continuation, entropy, actual
ramekin/Neon and GLM continuation sweeps. Two small Venice probe IDs were not
captured; the total is therefore rounded, not invoice-exact. No RouterHub spend
has occurred.

Oathbreaker paired-style generation is estimated at **$0.0233252**. Additional
style reconciliation runs are estimated at **$0.0013924**. Recent Astra runs
used exactly `3,865` total API tokens across `10` calls (three donors, three
decoders, four token counters); exact Astra currency cost awaits the provider
invoice. Earlier Astra retries remain approximately `35` calls, with no captured
invoice-level cost.

The OpenRouter key's own daily counter is `$21.795`, but that is account-wide
and includes unrelated work.
