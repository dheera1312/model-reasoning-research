# Statistical provenance handoff

## What is running

Two parallel evidence tracks are now in this directory.

1. `provenance_stats.py` measures whether reasoning-channel text has a paired
   signature relative to the final answer from the same response. It also runs
   leave-one-task-out source-model and lab attribution on the saved corpus.
2. `reference_eval.py` is the offline evaluator for an authorized
   same-generation reference. It reports raw byte equality, normalized
   equality, WER, word precision/recall/F1, character alignment and n-gram
   overlap.

`provenance-stats.json` is the generated result for the current corpus and is
bound to the corpus SHA-256 recorded in the file.

## Current result

- Transport and state binding are deterministic for the separate replay-byte
  audit (`213/213` files and `39/39` state matches), but the three local repeat
  runs predate the runner fix and record only block length, not response ID,
  request hash and block hash.
- The paper metric is token-length fidelity, not word equality. The corrected
  Astra repeat result is `93.67%` mean and `95.35%` median across three fresh
  runs; one proxy run measured `98.17%`. This removes the verified four-token
  API message-envelope bias.
- The paired local corpus test supports a reasoning-channel signature in
  provider text: first-person and metacognitive markers, uncertainty and
  answer-relative novelty are all positive in `25/25` task aggregates.
- Leave-one-task-out attribution is `100%` at lab level on all three tested
  channels, but only `70.2%–74.2%` at exact-model level. The exact-model result
  is the honest ceiling for the current classifier.
- This does not establish word-identical private CoT. A same-generation
  authenticated reference is still required for that claim.

## Commands

```sh
python3 review/astra-codex-fidelity-2026-12-15/reference_eval.py --self-test
python3 review/astra-codex-fidelity-2026-12-15/provenance_stats.py \
  --corpus corpus/SUMMARY_CORPUS.jsonl \
  --out review/astra-codex-fidelity-2026-12-15/provenance-stats.json \
  --bootstrap 4000 \
  --attribution-channel structured_scratchpad \
  --attribution-channel summary \
  --attribution-channel reasoning_text
```

## Reference case schema

The evaluator accepts a JSON case with `reference_text` and `candidate_text`,
plus optional binding fields:

```json
{
  "case_id": "astra-task-15-run-1",
  "response_id": "...",
  "request_sha256": "...",
  "block_sha256": "...",
  "billed_reasoning_tokens": 109,
  "decoder_model": "gpt-6-luna",
  "reference_text": "exact authorized transcript",
  "candidate_text": "decoded candidate"
}
```

Run `reference_eval.py --case case.json --out result.json`. Record both the raw
and normalized equality fields; report WER and word F1 as alignment measures,
not as a substitute for byte equality.

## Next

1. Obtain one authenticated same-generation Astra reference and run the
   evaluator.
2. Run the same reference on a small stratified set of tasks and blocks.
3. Add Pangram/EditLens scores as detector evidence, with the detector version
   and text window recorded. Pangram's published benchmark is AI-vs-human; it
   is not an exact-model certificate.
4. Pre-register the final claim thresholds before looking at the reference
   results.

See `STATISTICS.md` for the method selection and claim wording.

For the next Oathbreaker-powered pass, use
[HANDOFF-OATHBREAKER.md](HANDOFF-OATHBREAKER.md). The key result there is that
generic OpenRouter abliterated models did not receive the Carbon encrypted
item; Oathbreaker must be tested for actual reasoning-item forwarding before it
is used as a state decoder.
