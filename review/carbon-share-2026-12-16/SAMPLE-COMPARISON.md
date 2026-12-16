# Carbon sample comparison

## Three different artifacts

| Artifact | Bytes | Chars | Tokens | Opening |
|---|---:|---:|---:|---|
| Old seeded loop, turn 2 | 45,705 | 45,397 | 15,639 / 15,596 billed | `I need to check the exact character counts...` |
| Current whole-task candidate, turn 2 | 38,900 | 38,419 | 15,596 / 15,596 billed | `Base position is...` |
| Current deployed public/playback turn 2 | 36,944 | 36,473 | excerpt of current candidate | `Base position is...` |

The local whole-task candidate and the deployed excerpt share the natural opening and
content direction, but the deployed sample is shorter at the selected sentence boundary.

## Previous public snapshot vs current deployment

The previous public snapshot (`current-live.html`) and the current deployment share the
same turn-2 passage:

- turn 2: `36,473` chars, SHA-256 `64b1d15e76c86e84...`

What changed in the public deployment:

- Turn 1 restored from `680` to `1,377` chars.
- Turn 13 restored from `1,006` to `1,916` chars.
- Labels/footer/layout changed.

The turn-2 model content did not change between those two public snapshots. The current
public update is a packaging/restoration pass, not a new generation or a new proof.

## What is genuinely better

- The current whole-task candidate opens naturally at `Base position is...` instead of
  starting mid-turn at character counting.
- It hits the billed token count exactly: `15,596 / 15,596`.
- The deployed sample is shorter than the local candidate but retains the natural opening.

What is not better/proven:

- The current trace is still a source-seeded, state-conditioned reconstruction.
- Its opening seed is from the same-call scratchpad/recorded state.
- It is not an unseeded verbatim private CoT transcript.
- The old and current samples both have engineered length; the difference is naturalness
  and packaging, not a newly proven decryption percentage.

## Public links

- Current sample: `https://exabite-traces.fly.dev/t/hr8mAx5CqNS1vbqefTjZk3xZjd0i/?t=0&speed=1&pace=moves&camera=continuous`
- Verification viewer: offline at `verification/Carbon-evidence.html`

