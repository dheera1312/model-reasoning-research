# Carbon sample verification guide

## Share links

Main playback, turn 1:

`https://exabite-traces.fly.dev/t/hr8mAx5CqNS1vbqefTjZk3xZjd0i/?t=0&speed=1&pace=moves&camera=continuous`

Verification viewer (offline, not linked from the sample):

`carbon-share-20261216/verification/Carbon-evidence.html`

## Claim ladder

| Claim | Evidence | Do not overstate |
|---|---|---|
| Replay method is exact on known Gemini text signatures | 26/26 public exact-token rows replayed byte-for-byte, WER 0 | This validates the method, not Carbon's hidden text |
| Encrypted Carbon state carries decision information | 23/27 state-conditioned action matches; 0/27 blank controls | State dependency is not wording identity |
| A concrete next action can often be recovered | 12/16 first-trial exact action matches; 14/16 best-of-three | Best-of-three is retrospective |
| Viewer contains same-call wording | 26 exact 10-word matches remain after seed removal; longest post-seed sequence 17 words | The 31–41-word matches include the declared seed |
| Structured output exposes reasoning-like content | 10/10 movement turns valid JSON; turn 10 has a 44-word exact sequence | Structured output is a bridge, not the hidden transcript |
| Pangram recognizes the text as AI-generated | 32/32 viewer and same-call passages flagged AI Generated | Pangram does not separate viewer from source or prove provenance |

## What to say

> This is a state-conditioned, scratchpad-seeded Carbon reconstruction. It is not an authenticated verbatim private CoT transcript. The main sample shows the recorded task, playback and reconstructed passages; the verification viewer shows the saved-state decision test and file integrity.

## If they ask for verification

1. Open the local verification viewer and confirm:
   - 16/16 turns saved
   - 28 tool calls
   - 23/27 state-conditioned matches
   - 0/27 blank controls
2. Open the main sample at turn 2 and compare the passage with the recorded call.
3. Use `PUBLIC-SAMPLE-VS-SCRATCHPAD.md` for the seed-aware text comparison.
4. Use `../carbon16-grounded-20261216/WORD-LEVEL-EVIDENCE.md` for exact phrase evidence.
5. Use `../carbon16-grounded-20261216/PANGRAM.md` for the Pangram result.
6. For word-for-word identity, request one same-generation Carbon plaintext from the provider/reference holder.

## Honest bottom line

The sample is ready to share as a state-conditioned reconstruction with strong decision and same-call phrase evidence. It is not ready to be called verbatim private CoT until the provider reference arrives.

