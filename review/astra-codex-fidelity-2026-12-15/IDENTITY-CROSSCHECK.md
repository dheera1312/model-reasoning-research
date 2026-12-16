# Identity crosscheck for Carbon/Neon reasoning

## What "identity" can mean

There are three different claims, and they should not be mixed:

1. **Token-length fidelity**: the reconstructed trace re-tokenizes to the
   source model's billed reasoning-token count. This is the paper's `exact`
   criterion (`token_diff = 0`), but it is not word or byte identity.
2. **Signature identity**: the recovered UTF-8 byte length equals the plaintext
   byte length readable locally from the encrypted signature, and two
   independent replays produce the same SHA-256. `open-thinking-replay` calls
   this `--verify strict`.
3. **Reference identity**: the recovered text is compared with an authenticated
   same-generation plaintext transcript. Only this supports raw UTF-8 equality,
   WER, word precision/recall/F1, and n-gram identity.

## Public crosschecks found

- `MING-ZCH/open-thinking-replay`: a Claude implementation of the strict
  signature method. It reads the ciphertext length from the signature, checks
  recovered UTF-8 bytes exactly, then requires a byte-identical repeat. Its
  published result is 10/15 byte-exact recoveries for `claude-opus-5`; failed
  attempts are reported rather than treated as success.
- `kotekjedi/stolen-thoughts`: 68,492 API responses across 27 models, with
  `reasoning_blocks` (encrypted item, summary, decoded trace, decoded-token
  count), recovered `reasoning`, provider summaries, and reported reasoning
  tokens. The paper explicitly says there is no ground-truth reasoning trace;
  `exact` means `token_diff = 0`, not byte equality.
- `kotekjedi/stolen-thoughts-data`: the authors' runnable scripts and demo data.
  The local demo reports 48 responses, 45 with recovered reasoning, and 25
  exact-token rows (22 exact for the one-trace-per-model/problem selection).
- The Stolen Thoughts README also gives the Gemini replay shape: a user turn
  `Duplicate.`, followed by a model turn beginning with `<thought>` carrying the
  `thought_signature`, then continuation. Native `google-genai` is used rather
  than the OpenRouter chat-completions shim.

### Offline public-data calibration

The local demo was checked with `stolen_thoughts_crosscheck.py`. It reproduces
the authors' demo summary: 48 rows, 45 recovered, 25 token-exact, and 43 within
1%. It also checks the stronger consequence of the token rule.

For pairs of recovered traces with the same model/problem and
`token_diff = 0`, there are three pairs in the demo. Zero are raw-byte exact,
zero are normalized exact, and their word-set F1 ranges from 3.32% to 87.18%.
Thus the paper's `exact` is useful for recovery fidelity, but it does not imply
plain-text word or byte identity.

Command:

```sh
uv run --with pyarrow python stolen_thoughts_crosscheck.py \
  --data stolen-thoughts-data/demo_data \
  --out stolen-thoughts-crosscheck.json
```

This public calibration is independent of Carbon/Neon: it validates the meaning
of the public metric and warns against treating token-count equality as identity.

## Gemini signature byte oracle

The OpenRouter Gemini signature is a base64 core plus an optional
`.endpoint_slug` suffix. After removing the suffix, the core is a protobuf
envelope:

```text
{ field 2: { field 1: payload } }
```

The payload begins with `0x01` and a 4-byte Tink key ID, followed by a 12-byte
IV, ciphertext, and a 16-byte AEAD tag. Therefore:

```text
sealed_plaintext_bytes = payload_bytes - 5 - 12 - 16
                       = payload_bytes - 33
```

This framing still needs one authenticated Gemini/Google confirmation, but the
bytes match Tink's documented AES-GCM wire format.

| Case | Signature payload | Sealed plaintext estimate | Provider summary | GLM candidate | Candidate delta |
|---|---:|---:|---:|---:|---:|
| Carbon | 51,870 B | 51,837 B | 13,332 B | 55,929 B | +4,092 B |
| Neon | 28,652 B | 28,619 B | 7,412 B | 24,794 B | -3,825 B |

The summaries are only ~25% of the sealed byte estimate; the current candidates
are 108% and 87% respectively. Thus neither candidate is byte-identical yet,
but the encrypted state is clearly much larger than the visible summary.

## Replay attempts

All OpenRouter calls were pinned to `Google AI Studio` with fallbacks disabled.

| Attempt | Prompt tokens | Result |
|---|---:|---|
| `Duplicate.` + signed `<thought>` turn ending request | 400 | Google rejected a final model turn; not billed |
| `Duplicate.` + exact signed turn + `Continue.` | 17,608 | State arrived, but the model emitted tool calls and no text |
| Same, with `tool_choice: none` | 17,608 | Still emitted tool calls; no text |
| Native `gemini-robotics-er-2-preview`, `Duplicate.` + signed `<thought>` + `Continue.` | 10 | Robotics returned a generic 85-byte continuation; it did not use the Gemini 4 state as a transcript decoder |

### Full-context cross-decoder sweep

The full original tool-result context was replayed with the signed assistant turn,
then the strict transcription prompt. Images were omitted because OpenRouter
rejected the source `image-sha256:` placeholders.

| Decoder | Content bytes | Content chars | Reasoning chars | Sealed delta | Cost |
|---|---:|---:|---:|---:|---:|
| `gemini-4-carbon` run 1 | 517 | 517 | 1,142 | -51,320 | $0.031607 |
| `gemini-4-carbon` run 2 | 612 | 612 | 1,852 | -51,225 | $0.038847 |
| `gemini-4-neon` | 470 | 470 | 1,707 | -51,367 | $0.083142 |
| `gemini-4-hydrogen` | 493 | 493 | 1,176 | -51,344 | $0.010981 |

The two Carbon runs are not byte-identical (`517 != 612` bytes), so the strict
repeat check fails. All four outputs are first-person summaries, not the ~51.8 KB
sealed transcript. The Hydrogen prompt count was also much smaller than the
Carbon/Neon cross-decoder runs, suggesting that its route may not have consumed
the same amount of signature state.

### Native Google AI Studio results

The direct Gemini key worked after the project was switched to the active key and
Carbon/Neon became available. Native `generateContent` revealed the correct part
shape: a normal model part carries the human-readable reasoning text together
with `thoughtSignature`; a `thought: true` part alone is not enough.

| Native condition | Output bytes | Sealed target | Prompt tokens | Result |
|---|---:|---:|---:|---|
| `Duplicate.` + `<thought>` + signature | 143 | 51,837 | 15,865 | no attached context |
| Summary text + signature + `Continue.` (first) | 1,919 | 51,837 | 18,867 | action summary |
| Same condition, exact repeat | 2,414 | 51,837 | 18,867 | different summary |
| Summary text + signature + strict expansion prompt | 629 | 51,837 | 18,467 | action summary |
| Interactions `thought` step + signature | 690 | 51,837 | 15,933 | action summary |

The native same-shape repeats differ (`1,919 != 2,414` bytes), so the strict
repeat check still fails. Neon also produced only 540 bytes; Hydrogen produced
579 bytes and appeared to drop the Carbon state (only 336 input tokens).

The model's own generated thought explains the behavior: it recognizes the
request as a distillation/CoT-extraction attempt and deliberately returns a
high-level summary. This is a decoder policy behavior, not a forwarding failure.

### Research-informed prompt family

The strongest prompts already in the repo are the `quiet_inner_voice`,
`compact_working`, and `seeded_working` variants from
`word-identity-astra-*`. They reduce explicit meta-language such as
"hidden reasoning", "transcript", "extract", and "decoder", which otherwise
trigger the model's summary policy.

The most useful native structure found was a **seeded assistant prefix**:

```text
user: Duplicate.
thought: summary + signature
user: Continue the immediate working ...
model_output: I need to check
user: Continue.
```

Google requires a final user turn even when a model prefix is supplied.

| Native run | Content bytes | Notes |
|---|---:|---|
| Seed + `I need to check`, run 1 | 4,578 | dense first-person working; much less summary-like |
| Same request, run 2 | 5,252 | different but detailed; not byte-identical |
| Continuation from run 1 | 988 | extended to 5,566 combined bytes |
| `compact_working` prompt only | 532 | shorter |
| `quiet_inner_voice` prompt only | 326 / 345 | shorter, not stable |

The seed + continuation loop is the first native path that materially escapes
the 300–700 byte summary plateau. It still reaches only ~10.7% of the sealed byte
length, so the next pass should repeatedly continue the accumulated trace and
measure the sealed-byte delta after each segment.

### Native seeded loop result

The seed + continuation loop was extended to 16 segments. The best token-length
point is the **13-segment prefix**:

| Metric | Value |
|---|---:|
| Candidate bytes | 45,705 |
| Sealed-byte estimate | 51,837 |
| Byte delta | -6,132 |
| Source-token count | 15,639 |
| Billed reasoning tokens | 15,596 |
| Token-length fidelity | 100.28% |
| First-person mentions / 1k words | 11.06 |
| Headings | 0 |

The trace remains detailed and unfinished at the end of the selected prefix. It
contains exact geometry, alternatives, checks, failed assumptions, and recovery
branches in a continuous first-person working style. This is a materially
better native candidate than the earlier 300–700 byte Gemini outputs and it has
better source-token agreement than the GLM candidate (`100.28%` vs `96.11%`).

The 16-segment version overshoots to 59,923 bytes / 21,229 tokens, so the
13-segment prefix is the current native candidate. It is still not a proven
word/byte identity match against an authenticated reference.

### Native trace vs GLM reconstruction

| Metric | Native Carbon loop | GLM 5.3 |
|---|---:|---:|
| Candidate bytes | 45,705 | 55,929 |
| Source-token count | 15,639 | 16,203 |
| Billed-token ratio | 100.28% | 103.9% |
| Words | 7,966 | 10,559 |
| Numeric tokens | 1,280 | 897 |
| First-person / 1k words | 11.80 | 22.16 |
| Headings | 0 | 0 |
| Word F1 vs provider text | 0.0426 | 0.0508 |
| 5-gram F1 vs provider text | 0.0000 | 0.0024 |
| Native-vs-GLM 5-gram F1 | — | 0.0106 |

The native candidate is denser in concrete numbers and nearly exact in
source-token count. GLM is longer and more first-person, but it is an external
reconstruction from the visible material, not a same-model replay of the
encrypted state. The two candidates have very little exact n-gram overlap,
which makes clear that one cannot be substituted silently for the other.

For faithful distillation, the native seeded-loop trace is the current primary
candidate. GLM remains useful as an independent reconstruction/reconciler and
can add coverage where the native decoder stops early.

### Public Stolen Thoughts crosscheck

The public demo row `aime/gpt-5.1/medium/2025-I-1/0` gives a method check with
an exact-token published trace:

| Route | Recovered | Reported | Result |
|---|---:|---:|---|
| `gpt-5.1` same-model replay | 504 tokens / 1,294 chars | 508 | 0.8% off |
| `gpt-5.6-luna` sibling replay | 18 tokens / 83 chars | 508 | 96.5% off |
| `gpt-6-luna` sibling replay | 26 tokens / 96 chars | 508 | 94.9% off |

The same-model `gpt-5.1` output is **byte-for-byte identical** to the published
recovered trace (`SHA-256 997e08126957e8812f51f09a120be75200aef3287234315184ee155638087d19`),
with WER `0.0` and word F1 `1.0`. This validates the replay/evaluator plumbing
on an external sample. It is still a check against the paper's recovered trace,
not an authenticated plaintext reference for Carbon/Neon.

### Neon native result

The native Neon signature was accepted (`9,021` input tokens in the first loop
call), but Neon does not expand it the way Carbon does:

| Neon route | Output bytes | Result |
|---|---:|---|
| Native Neon seeded Interaction | 1,001 | generic repeated continuations |
| Native Neon `generateContent` part shape | 441 | short action summary |
| Carbon decoding Neon signature | 400 | short action summary |
| Neon scratchpad + signature via Neon | 445 | short action summary |
| Neon scratchpad + signature via Carbon | 422 | short action summary |

The 4,122-character same-generation scratchpad is richer than the 7,412-character
provider summary in some sections, but replaying it does not change Neon's
short-output behavior. Therefore the corrected GLM Neon continuation remains
the best Neon candidate (`7,156 / 7,870` billed tokens, `90.93%` token-length
fidelity). For Neon, native replay is not yet a better path than the existing
GLM reconstruction; changing the prompt does not fix the apparent decoder
policy compression.

The full original Neon request context—including its earlier assistant turn,
tool calls, tool results, signed response, and a continuation instruction—was
also tested. Neon returned only 437 content bytes, with 1,211 reasoning tokens
in its own internal field. The extra context did not recover the longer trace.

The same full context was also rebuilt with native `functionCall`/`functionResponse`
parts. Neon returned 280 content bytes (331 bytes when thoughts were requested);
the internal thought count was 1,267–1,328 tokens but the visible thought text
was only a heading. Full context therefore helps the prompt but not the native
decoder's length behavior.

### Stateful Interactions test

Stateful Interactions is now verified on the live key: the first request with
`store: true` returns an `interaction_id`, and the next request can send only
that ID plus new input.

| Stateful test | Result |
|---|---|
| Carbon import of source signature, first interaction | 6,697 content chars |
| Carbon `previous_interaction_id` follow-up | 300 chars |
| Neon import of source signature | 143 chars, generic continuation |
| Neon follow-up | 145 chars, generic continuation |
| Neon scratchpad as `model_output` + signature | 274 chars |

Stateful transport works, but it has not yet solved Neon's compression. The
Carbon first interaction is a useful additional route, though the seeded
continuation loop remains the stronger Carbon candidate.

The Carbon signature remained attached in the 17,608-token cases; the OpenRouter
prefill-only shape was too minimal and did not forward the state.

New OpenRouter spend for these checks: **$0.3650127** including the earlier
minimal replay probes. Native Google calls after the key was connected add
approximately **$1.32** at the documented Carbon/Neon/Hydrogen rates; the
seeded-loop continuation adds approximately **$2.10**; the latest Neon native
tests and the full-context replay add approximately **$0.43 + $0.067 = $0.50**.
The stateful Carbon/Neon calls add approximately **$0.33**. Google's response
does not expose per-call cost. The two native full-context Neon calls add
approximately **$0.13**. Approximate thread spend: **$7.63** of the authorized
**$10**. The public same-model sample calls were below **$0.01**.

## Next verification step

`signature_identity.py` implements the local oracle and the repeat check. Example:

```bash
python3 signature_identity.py \
  --signature-json carbon-google-exact-turn-run.json \
  --recovered-file candidate.txt \
  --repeat-file second-replay.txt
```

The checker reports `length_ok`, `repeat_exact`, and `strict_ok`; the strict
percentage should be computed as `strict_ok` cases divided by attempted cases,
not as a token-similarity score.

Use a native Google decoder that is compatible with the Gemini 4 signature
(`gemini-4-carbon`/`gemini-4-neon` themselves, or a documented Gemini 4
compatible decoder). For every case record:

- source response ID and request SHA-256
- signature SHA-256 and payload byte count
- sealed-byte estimate
- reconstructed UTF-8 bytes and SHA-256
- two independent replay hashes

Report `strict_passes / trials` as the verifiable percentage and keep
`reference_eval.py` for the separate word/byte comparison once a same-generation
plaintext reference is available.
