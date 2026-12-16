# Carbon whole-task CoT handoff

## Bottom line

The current viewer is a faithful presentation of the source Carbon task: 16 model turns,
28 tool calls, exact source timings and observation images, and the successful 5.56 mm
placement. The CoT panels are native Carbon continuations conditioned on the original
encrypted signatures. They are not authenticated word-for-word plaintext.

Use the native Carbon traces as the primary distillation candidates. GLM is useful as an
independent prose reconstruction, but it is not a stronger decoder of the encrypted state.

## Claim tiers

1. **Authenticated plaintext**: not available yet. This is the only tier that can prove
   byte equality, WER, or word identity.
2. **Native state-conditioned continuation**: current best local evidence. Gemini 4 Carbon
   consumes its own encrypted signature and emits a continuation. It is source-bound and
   semantically relevant, but prompt policy and visible context can influence it.
3. **Visible-summary reconstruction**: GLM reads visible reasoning/scratchpad material and
   writes a likely longer trace. It does not prove that it read the encrypted state.
4. **Style diagnostic**: direct-CoT versus summary classifiers measure appearance, not
   provenance.

Do not collapse these tiers into “decrypted” in the viewer or final report.

## Why native Carbon is preferred

The encrypted block is Gemini-specific. Locally, the envelope parses as a Tink AES-GCM
payload:

```text
field 2 -> field 1 -> 0x01 | key id (4 B) | IV (12 B) | ciphertext | tag (16 B)
sealed_plaintext_bytes = payload_bytes - 33
```

The plaintext byte length is recoverable; the plaintext itself is not because the key is
provider-side. Gemini can consume the signature server-side and continue from that state.

GLM does not share that state or key. Passing it the base64 block does not make it a literal
decryptor. In practice, GLM is operating from the visible summary, scratchpad and task
context and producing a reconstruction. It can be fluent and long, but length and style do
not establish state provenance.

### Turn-2 comparison

| Candidate | Method | Tokens | Bytes | Main limitation |
|---|---|---:|---:|---|
| Native Carbon base-prefix | signature-conditioned seeded continuation | 15,596 | 38,900 | not authenticated plaintext |
| GLM 5.3 full trace | visible-context reconstruction | 16,203 | 55,322 | not proof of encrypted-state decoding |
| GLM 5.3 Prime | visible-context reconstruction | 6,906 | 22,935 | far below billed token budget |
| GLM 5.3 block-only | visible/opaque reconstruction | 4,687 | 15,618 | far below billed token budget |

The GLM full trace is closer in raw character volume, but native Carbon is closer to the
billed token count and carries the stronger provenance chain.

## What the ablation showed

Turn 1 was run with signature-only and with signature-plus-summary.

- Signature-only produced the same semantic action: gather visual/proprioceptive context,
  locate the bowl/ramekin/plate, then plan the grasp.
- Signature-plus-summary produced nearly the same semantic content.
- Therefore the visible summary is not the sole source of the turn's meaning.

Turn 2 was also run signature-only. It remained semantically correct and clearly Carbon-like,
but produced much less numeric detail and length than the summary-anchored continuation.

Working interpretation:

- The signature carries the state.
- The visible summary is a useful anchor for pacing and detail, not the CoT itself.
- The prompt and seed are decoder controls, not evidence.
- Summary anchoring can bias verbosity, so it must remain declared in provenance.

## Why turn 2 looks stronger than some other turns

Turn 2 has 15,596 billed reasoning tokens. Several other source turns genuinely have only
50-378 billed tokens. Their shorter output is expected rather than evidence that the decoder
failed.

The large turns 004, 006, 009 and 012 are also detailed and numeric. The perceived unevenness
came from three avoidable choices in earlier passes:

1. Tiny turns were forced into one-sentence summaries to fit the token count.
2. Most traces were hard-cut at an exact token/character boundary, often mid-number.
3. Turn 2 had already received substantially more iteration than the other turns.

The latest pass selects the nearest natural sentence/paragraph boundary. It can be a small
amount over or under the billed count. That is intentional: complete reasoning boundaries are
more useful than artificial exact cuts.

## Current artifacts

- Exact source trajectory:
  `bowl-three-models-2026-12-11/five-detailed-2026-12-12/ramekin/carbon/result.json`
- Native candidates and provenance:
  `model-reasoning-research/review/astra-codex-fidelity-2026-12-15/whole-task-native-decode.json`
  `model-reasoning-research/review/astra-codex-fidelity-2026-12-15/whole-task-native-provenance.json`
- Viewer run data:
  `Bowl-web-2026-12-15/client12/site/data/ramekin-carbon-whole-cot.js`
- Standalone CoT page:
  `Bowl-web-2026-12-15/client12/site/ramekin-carbon-whole-task-cot.html`
- Signature ablation:
  `carbon-001-signature-ablation.json`
  `carbon-002-signature-only-loop.json`

Viewer run: `ramekin-carbon-whole-cot`

## Viewer state

- 16 turns from the source `result.json`
- 28 source tool calls
- Exact source timing and command sequence
- Observation images only; old continuous video is disabled because it came from a different
  Carbon run
- Outcome is the source result: successful, 5.56 mm from center
- Provider text, scratchpads, operator notes and tool-result clutter are hidden
- Each reasoning panel contains only the native candidate for that source turn

Current candidate total is 45,545 selected tokens against 45,259 billed tokens across all 16
turns, with 114,991 candidate bytes.

## Recommended next steps

1. **Signature-first selection**: decode every turn with signature plus minimal prompt. Use a
   visible summary only when signature-only output fails a quality threshold.
2. **Multi-sample selection**: sample each turn several times and choose by semantic
   coherence, first-person/numeric density and natural boundaries, not exact token count.
3. **Cross-turn ablation**: run signature-only versus signature-plus-summary on several turns
   and record overlap and length deltas. This quantifies how much the summary anchors output.
4. **Reference evaluation**: obtain one authenticated same-generation plaintext trace and run
   the existing reference evaluator. Only that resolves word/byte identity.
5. **Use GLM as a reconciler**: keep it as a secondary coverage check with its method labeled
   explicitly. Do not present it as the decrypted Carbon state.

## One-sentence verdict

Native Carbon is the better provenance path; GLM is the better prose reconstruction. Neither
is proven plaintext, and the viewer should keep that distinction visible.

## Independent calibration evidence

A separate open-model calibration used Qwen3 1.7B, where the original reasoning text is
available as a reference.

| Test | Result |
|---|---:|
| Distinguish original reasoning from final answers | 25/25 |
| Identify the original generation among four answers | 8/12 |
| Distinguish original reasoning from a fresh same-model continuation | 14/25 |
| Recover exact withheld wording | 0/25 |
| WER using the genuine opening | 74.1% |

Token-level entropy also separated reasoning from answers only weakly: 0.320 versus 0.256
bits/token, with the expected direction in 15/25 cases. This supports reasoning-style
attribution, not provenance by itself.

The Carbon action-state audit is stronger evidence for decision conditioning:

- 9/27 tests matched the exact movement and rejected alternative when saved state was present.
- 0/27 matched without saved state.
- Only 120 of 362,880 shuffled assignments produced an equally strong result.

That supports a connection between the offered state and the recorded decision, but it still
does not establish original wording.

The practical hierarchy should therefore be:

1. Independently verifiable task behavior and physical outcome.
2. Saved-state versus shuffled-state decision tests.
3. Native state-conditioned CoT candidates.
4. Entropy/style attribution as supporting evidence.
5. Authenticated original plaintext when it becomes available.

## 16-turn public blind test

The turn-9 public-explanation study was repeated under the same question and generation
settings on all remaining turns. The test is decision-facing: it asks for a public situation
assessment and reviewer recommendation, not for a private reasoning transcript.

| Measure | Existing viewer | New 16-turn blind test |
|---|---:|---:|
| Movement, grip and duration | 6/9 | 23/27 |
| Above plus rejected alternative | 3/9 | 17/27 |
| Complete sensor checks | 0/6 | 6/18 |

All 48 blank controls without saved state returned `UNKNOWN`. This is stronger evidence that
the signed/state-conditioned input carries decision-relevant information.

Limitations:

- The new explanations recover concrete decisions better, but still do not establish verbatim
  private CoT.
- Some responses contain unsupported observations or suggestions.
- Four earlier duplicate responses were overwritten, so the comparison report records that
  overlap limitation.

New spend for this batch was approximately $2.85, including about $0.43 from overlapping
requests.

Comparison report:
`Bowl-web-2026-12-15/client12/turn-audit/public-review-16/Carbon-16.html`

This test should be used as the primary state-conditioning evidence. The live native CoT
viewer remains a separate distillation candidate and should not be re-labeled as verified
plaintext from these results.

## 16-turn public recommendation test complete · 16 December 2026

[Internal review and accounting](../../../Bowl-web-2026-12-15/client12/turn-audit/public-review-16/REVIEW.md) · [Offline comparison](../../../Bowl-web-2026-12-15/client12/turn-audit/public-review-16/Carbon-16.html)

All 96 replies are saved, including the six from turn 9. No need to rerun the batch. On one recorded episode the longer public recommendations matched the immediate displacement, grip and requested duration in 23/27 trials. In 17/27 trials they also matched the rejected displacement and grip. The comparison excludes wrist rotation. It does not evaluate private wording. The prior 9/27 experiment is a separate result. See the review for missing observations, overlapping requests and sensitivity. The public viewer was left unchanged.

## Public Google calibration · 16 December 2026

The Stolen Thoughts Google shard was replayed with the paper's exact Figure 38 template.
**26/26 exact-token rows reproduced raw UTF-8 byte-for-byte** (WER 0, word F1 1.0).
This validates the extraction and evaluator for Gemini text signatures.

Applying the same template to all 16 Carbon turns produced only short native
continuations (51-145 source tokens); the large turns did not expand to their billed
thousands. Carbon's signatures are on tool-call parts, not text parts, so the existing
45,545-token whole-task candidate remains an engineered state-conditioned reconstruction,
not a direct exact replay.

Details and artifacts: `PUBLIC-GOOGLE-CALIBRATION.md`.
