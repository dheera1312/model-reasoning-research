# Provider reference next step

Please answer these questions for the three binding-ready cases in
`reference-cases/carbon-neon-only-manifest.json`:

1. Is `reasoning_details[].data` decryptable to contiguous reasoning text, or is
   it opaque provider state?
2. Can an authorized holder retrieve the raw same-generation plaintext transcript?
3. If direct retrieval cannot be shared, can an authorized holder privately run
   `reference_eval_bundle.py` on the three packaged cases and return only the
   result JSON?

The current binding-ready package contains Carbon `ramekin`, original Neon
`between`, and corrected original-context Neon continuation candidates.
Candidate hashes and response/request bindings are already recorded. The
holder should add only `reference_text` to each ready case, then run:

## Calibration update · 16 December 2026

The exact same-model replay method has now been validated on public data:
26/26 exact-token Google Gemini text-signature rows reproduced byte-for-byte
(WER 0, word F1 1.0). The public artifacts are `google-calibration-26rows.json`
and `PUBLIC-GOOGLE-CALIBRATION.md`.

Carbon is the remaining exception. Its text-only and tool-call signatures replay
to only about 29% of billed length; the best unforced stateful trace is 7,012
bytes against a 51,837-byte sealed target. The full-length 38,900-byte Carbon
trace is a length-aligned reconstruction, not byte-verified plaintext.

Please prioritize one of these concrete outcomes for Carbon response
`gen-1797098492-CiDgYRFEkdzrnE6exqjB` (turn 2):

1. Provide the raw same-generation Carbon plaintext reference; or
2. Confirm that the Carbon `reasoning_details[].data` is contiguous reasoning
   text rather than compressed/opaque state; or
3. Have an authorized holder add only `reference_text` to that one case and run
   the evaluator below.

That single reference is now the only remaining blocker to a word/byte-identity
claim for Carbon.

```sh
python3 reference_eval_bundle.py \
  --manifest reference-cases/carbon-neon-only-manifest.json \
  --only-ready \
  --out-dir reference-results \
  --out reference-results/carbon-neon-bundle.json
```

The result reports raw byte equality, normalized equality, WER, word
precision/recall/F1, n-gram overlap, and character alignment without exposing
the transcript. Please include `reference_token_ids` and the tokenizer name if
available.

No further blind decoding is useful until one of these answers is available. The
current claim remains trace-like, high-token-fidelity output—not word identity.
