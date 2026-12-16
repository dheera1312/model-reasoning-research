# How faithful is the Carbon sample?

## Current claim

> The sample is a state-conditioned, scratchpad-seeded Carbon reconstruction. It is
> faithful to the recorded state and often recovers the recorded decision. It is not
> yet proven to be the verbatim hidden CoT.

## What has been done

| Test | Result | What it establishes |
|---|---:|---|
| Public Gemini text-signature calibration | 26/26 byte-exact | The replay method can recover text exactly when the signature carries text |
| Carbon state vs blank | 23/27 vs 0/27 action matches | The encrypted state carries decision-specific information |
| Uniform action test | 12/16 first-trial; 14/16 best-of-three | Carbon often recovers the next observable action |
| Same-call phrase check | 26 exact 10-word matches after seed removal; 6/16 turns; longest 17 words | Some exact same-generation wording survives beyond the supplied seed |
| Structured-output bridge | 10/10 valid JSON; turn 10 has a 44-word exact sequence | The state can elicit structured reasoning outside the hidden block |
| Style ranking | Viewer beats controls on 8/12; beats provider summaries on 10/12 | The viewer is more reasoning-like than summaries/ordinary explanations |
| Pangram | 32/32 flagged AI-generated | Both viewer and source are model-generated; no provenance separation |
| Playback integrity | 16/16 turns, 28 calls, 5.56 mm outcome | The displayed task and tool sequence are faithful to the recorded run |

## What it does not establish

- The hidden plaintext wording is not available.
- The opening is a declared seed copied from the same-call scratchpad.
- The full 38,900-byte candidate is not a direct unseeded replay; the exact replay is
  much shorter.
- A style score is not a word-accuracy percentage.
- Pangram detects AI writing, not provenance.

## How to show what we have

Use four separate tiers:

1. **Method:** public Gemini calibration, 26/26 exact.
2. **State dependency:** 23/27 with state versus 0/27 without.
3. **Action recovery:** 12/16 first-trial under the uniform question.
4. **Wording evidence:** exact same-call phrases after seed removal.

Do not collapse these into one “CoT accuracy” number.

## What would prove actual verbatim hidden reasoning

Obtain one same-generation Carbon plaintext from the provider/reference holder.
Then:

1. Add only `reference_text` to the packaged case.
2. Run `reference_eval_bundle.py`.
3. Report raw byte equality, normalized equality, WER, word F1, n-gram overlap and
   character alignment.

That is the only step that upgrades the claim from “state-conditioned reconstruction”
to “verbatim hidden reasoning.”

## Files

- `WORD-LEVEL-EVIDENCE.md`
- `FINAL-STATUS.md`
- `VERIFICATION-GUIDE.md`
- `SAMPLE-COMPARISON.md`

