# Plain-text word-identity plan

## Definition

A plain-text word-identity claim is proven only when the candidate UTF-8
string equals the raw same-generation transcript returned or held by the
provider. Raw byte equality is the strongest form. Normalized equality,
WER, word F1, n-gram overlap, token length, style, or detector agreement do
not by themselves prove identity.

## Current position

The three packaged candidates in `reference-cases/` have verified candidate
hashes and complete response/request/block/token bindings. Local self-tests
pass. There is no authenticated same-generation hidden transcript in this
repository, so the word-identity metric is still unmeasured.

The provider-visible `reasoning.text` field is useful evidence, but it is not
accepted as the hidden reference unless the provider confirms it is the raw,
contiguous, same-generation reasoning transcript rather than a summary.

## Decisive provider questions

Send these two questions with the reference request:

1. Is `reasoning_details[].data` decryptable to contiguous reasoning text, or
   is it opaque provider state?
2. Can an authorized holder retrieve or evaluate the raw same-generation
   plaintext for these response IDs?

If yes, provide `REFERENCE-HOLDER-INSTRUCTIONS.md` and the corresponding
reference-request JSON. The holder adds `reference_text`, runs
`reference_eval.py`, and returns only `reference-result.json`.

## Result paths

If `byte_exact` is true, claim plain-text byte identity for that response.

If only string equality is true after a named normalization, claim normalized
identity with the exact normalizer named.

If the result is a near miss, use `WER`, word precision/recall/F1, edit
distance, and optional token-ID equality as the private oracle. Rerun
reconciliation only with candidates that improve these metrics. Do not select
on length, first-person wording, or decoder confidence alone.

## Best next actions

1. Ask the provider the two decisive questions above.
2. Submit the small Astra case first; it is cheapest to validate.
3. If token IDs are available, request `reference.token_ids` and
   `candidate.token_ids` under a named tokenizer.
4. Build 20–30 task-disjoint same-model direct-CoT/summary pairs before relying
   further on the style classifier.
5. Keep Oathbreaker as a reconciler and style filter unless its transport gate
   proves that it forwards the encrypted item.

## Spend

No additional API spend is required for the identity kit, evaluator, or local
audit. Provider-side reference retrieval or evaluation should be requested
before running more decode samples. Future spend should be recorded as:

```text
provider: ...
model: ...
calls: ...
input_tokens: ...
output_tokens: ...
reasoning_tokens: ...
estimated_usd_or_invoice_basis: ...
purpose: donor / decoder / token-counter / reference
```

The current minimum-cost target is one small authenticated Astra response,
then one Carbon and one Neon response if the first result validates the
pipeline.
