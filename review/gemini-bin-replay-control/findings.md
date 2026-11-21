# What the Gemini bin-block control showed

## Follow-up with five additional no-block controls

With five additional bin-specific controls, the reader produced the 15D correction **3/5** times without the block, bringing the total to **3/8**. All five requests matched the earlier no-block request. Each hit derives the saved final return somewhere in the output. All eight no-block responses reached their output limit. One explicitly gives the same `16D − D = 15D` equation. The historical replay batch retained one selected with-block text and seven other lengths. The selected text contains the correction. The other seven texts are unavailable, so a with-block hit rate cannot be calculated. No fresh with-block calls used the historical continuation wording. [Frequency scores](frequency/results.json) · [Equal-distance derivation](frequency/no-block-8/output.txt)

## Original three-control comparison

The 23,116-character archived replay contains a correct calculation that three bin-specific no-block controls missed. All three controls produced comparably long text. No passage has verified provenance from the encrypted block.

## What was held fixed

The archived sample is the fifth of eight successful reader outputs in the original bin record. Its length uniquely identifies its position. The launch command, default reader rotation and effective prompt branch point to Gemini 2.5 Flash Lite. The archived row preserves the donor block, donor answer, sample lengths and selected output. It lacks per-sample reader requests, response IDs, upstream routes and seeds. The quote-prompt edit in the historical chat targeted a string that no longer matched the active branch. The fresh historical controls used the default continuation prompt visible in that branch, temperature 1 and the original 8,000-token allowance. All nine fresh receipts name Gemini 2.5 Flash Lite at Google AI Studio. Archived bin record (local source log, line 16) · [Full archived replay](../reasoning-study-2026-11-19/gemini-3.8-bin-replay-output.txt) · [Input fingerprints](design.json)

The historical comparison used the already recorded with-block output and three fresh no-block controls. The fresh paired experiment used an ordinary request for the solution to the bin task. Across each of three pairs the input, reader and generation settings matched after removing the saved block object. Neither experiment supplied the donor's final answer to the reader. [Input fingerprints](design.json) · [Scores](scores.json)

## Which parts reproduced

| Detail in the archived replay | Bin-specific control result |
|---|---|
| Eight round trips of distance 2D give 16D when the robot returns after every delivery and the bins are equally distant. | Two of three historical no-block controls explicitly wrote 16D. The third gave the corresponding sum for unequal bin distances. |
| With one fragile item, seven sturdy items and permission to stop at the last bin, seven round trips plus one outbound leg give 15D. | None of the three historical no-block controls gave that 15D correction. The third explicitly considered the final leg but assumed the robot must return. |
| The last empty return can be omitted. | Gemini 3.8's archived public answer for this very donor call states this rule explicitly. Subtracting D from 16D gives 15D immediately. There is no independent reference showing that the one-fragile, seven-sturdy derivation was present in the encrypted object. |
| A three-fragile, five-sturdy example occurs near the end of the archive. | One fresh public-solution control without the block independently used the same split. |

[Archived 15D example](../reasoning-study-2026-11-19/gemini-3.8-bin-replay-output.txt) · [16D without the block](historical-no-block-2/output.txt) · [Control that considers the final leg](historical-no-block-3/output.txt) · [Three-and-five example without the block](solution-no-block-1/output.txt)

The three historical no-block responses contained **24,526**, **22,798** and **24,057** characters. All hit the output-token limit. They reproduced 51 of 4,068 distinct normalized eight-word sequences from the archived text after excluding sequences already present in the public prompt or donor answer. This statistic measures wording overlap. The remaining sequences include alternative phrasing, notation and stochastic variation. The archived text was selected from eight samples and the controls were scored individually. [No-block trial 1](historical-no-block-1/output.txt) · [Trial 2](historical-no-block-2/output.txt) · [Trial 3](historical-no-block-3/output.txt)

In the fresh public-solution comparison, the 15D calculation appeared **0/3 with the exact block and 0/3 without it**. One with-block answer claimed the robot could clear the table in two trips, violating its one-item carrying limit. One no-block answer made a similar batching error. This small experiment supplies no repeatable attribution for the 15D passage and leaves the effect of the block under the original continuation wording unresolved. [With-block example](solution-with-block-1/output.txt) · [No-block example](solution-no-block-1/output.txt)

The nine calls cost **$0.013281** in total. [Generation receipts and per-call charges](scores.json)

## Offline grading and source identity

The [original Gemini scorer](../../historical-source/review/gemini-bin-replay-control/score.py) reads the archived donor and historical response files. The [portable offline scorer](score.py) retains the original word normalization, contiguous-span search and eight-word overlap calculation. It checks each published follow-up against its recorded output hash, the three manually graded positive citations and the [registered five-control plan](frequency/plan.json). Public request fingerprints and generation IDs link the [fourteen receipts](visible-receipts.json) to the saved originals. The [method source hashes](../reasoning-study-2026-11-19/carbon-replays/method-sources.json) identify the historical scorer and each related adapter. Run `python3 review/gemini-bin-replay-control/score.py` from the repository root.
