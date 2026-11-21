# What we can show

Open `index.html` for the full prompts, generated thinking spans, answers and sampled token IDs. The reader also contains four original hosted tasks with provenance for each displayed field. For structured data, use `four-samples.jsonl` for the local token records and `astra-first-turns.jsonl` for the four hosted summary–answer pairs.

Study began at 01:53:21 UTC on 19 November 2026. This edition was checked at 03:53:23 UTC, 2 h 0 min after the start. New hosted inference calls and billed API spend were both zero.

## The four examples

Qwen3-1.7B Q8_0 emitted both thinking delimiters and each answer in one completion. The prompt template contained neither delimiter. An independent tokenizer reproduced the entire response from the saved sampler IDs, including its final end-of-turn token.

| Task | Thinking tokens | What to check |
|---|---:|---|
| Inventory before the deadline | 4,642 | After charging and travel the robot has 64 minutes for scans. Eight fit exactly. Without charging it has 84 minutes, which fits ten complete scans. The final answer adds explanation or boxing to the requested integer. |
| One gripper and a drawer | 2,290 | Starting with the drawer closed requires staging the mug, opening the drawer, picking the mug back up and placing it inside. An open drawer permits immediate placement. The final answer adds explanation or boxing to the requested integer. |
| Five robots at the chargers | 1,969 | This version has one working station. Five consecutive 12-minute charges take 60 minutes. The two-station version finishes in 36. The final answer adds explanation or boxing to the requested integer. |
| Eight items and two bins | 6,259 | All 6,000 IDs in the earlier truncated run match the start of this fresh completion. The answer counts eight returns, which requires finishing at the table. It misses the seven-return case and claims that batching saves distance even though each item must be fetched at the table. |

For numerical tasks the reader selects the earliest completed response with a correct bare or terminal boxed integer, preferring the base condition. Original tasks fill any remaining places in the four-example view. The original bin-sort example gives priority to the higher-cap repeat with a checked 6,000-token prefix. Other original samples use the first completed seed. The full run inventory includes incomplete generations and incorrect answers.

## Completion and correctness

| Condition | Saved responses | Thinking span closed | Response complete | Correct bare integer | Correct bare or terminal boxed integer |
|---|---:|---:|---:|---:|---:|
| Baseline, 3,500-token cap | 8 | 0 | 0 | 0 | 0 |
| Presence penalty 1.5, 7,200-token cap | 11 | 5 | 4 | 0 | 4 |
| Brief system instruction, 3,500-token cap | 13 | 8 | 8 | 0 | 8 |
| Unmodified original prompts, 6,000-token cap | 16 | 13 | 12 | n/a | n/a |

Including budget repeats and full-request replications, 52 saved generation responses contained 237,132 sampled IDs. 26 runs closed their thinking span, generated an answer and reached an end-of-turn token. Forced-choice readouts are counted separately.

The registered primary numerical score requires an integer alone. The secondary score accepts an explicit terminal boxed integer after an explanation. It was added after seeing the first such output. A token-limit stop never qualifies as a complete sample. The presence-penalty arm also changes the output budget, so its results cannot isolate the effect of that penalty. The study is time-limited. Counts describe saved responses. Power-related timeouts and the runtime restart are documented separately in `interruptions.jsonl`.

The four deterministic checks enumerate bin routes, count feasible whole scans, schedule charging waves and search the legal gripper states. The two conditions give 65 and 72 metres, 8 and 10 scans, 36 and 60 minutes, and 4 and 1 gripper actions.

## What the hosted archive establishes

| Model label in the log | Best existing evidence | Finding on the original tasks |
|---|---|---|
| GLM-5.3-Flash | First retained reasoning.text turn, bin sort, 30,270 characters | It questions grouping, corrects a counting error and derives twice the sum of trip distances minus the distance to the last bin. It then checks the sign. The first answer was not independently preserved. |
| Gemini 3.8 Flash | Initial adapter field values and the answer from that same call | It explicitly chooses the farther bin for the final trip if it may stop there. Its alternating-order advice adds a turning-cost assumption. |
| Argon | Initial adapter field values and the answer from that same call | It notices the final-trip exception, then introduces a charging dock. On aisle 7 it considers the correct single aisle and an unnecessary seven-aisle scenario with an assumed energy budget. |
| Astra | First retained provider summary and the first-call answer | It states the endpoint conditions on sorting, keeps the energy decision conditional in the aisle task, and distinguishes storage depth from height. Its summary briefly confuses an eight-minute duration with an item count. |

For a hosted four-task walkthrough, use Astra for grounded answers paired with exposed summaries. For one long hosted account of revising a mathematical argument, use the GLM bin example. These are judgments about the inspected examples. Each log supplies a model route label. None of the hosted artifacts supplies an independent private-token reference.

### Five outputs on the same eight-item problem

Every item starts on the table and the gripper takes one at a time. Under the per-trip distance model, if the robot can stop at the final bin, every earlier delivery requires a return to the table. Saving the farther bin for last eliminates the longest return. If the robot must finish at the table, every delivery has a return and the order is immaterial. Grouping by bin can change turns or stability costs if a task specifies those extra costs.

| Model | Field quoted | Exact excerpt |
|---|---|---|
| Qwen | same-call answer | “prioritizing items that are likely to go to the same bin to minimize back-and-forth trips.” |
| GLM | first retained reasoning text | “So total = 2ΣD_i - D_8.” |
| Gemini 3.8 | same-call answer | “This eliminates the longest empty return trip.” |
| Argon | same-call answer | “goes directly to its charging dock next to the bin.” |
| Astra | first-call summary | “save the farther bin for last while sorting the other seven in any order.” |

### The other three matched hosted prompts

| Original task | Gemini 3.8 Flash | Argon | Astra |
|---|---|---|---|
| Inventory aisle 7 before 18:00 | Reads aisle 7 as one aisle. Some travel times and battery guarantees rely on assumptions. | Covers one aisle, then calculates an additional seven-aisle scenario using an assumed discharge rate. | The summary briefly mistakes eight minutes for a count. The answer uses the correct 90-minute window and leaves energy consumption conditional. |
| Put a mug in a drawer | Identifies the one-gripper conflict and conditions the re-grasp on clearance. | Addresses the grasp and drawer order, then supplies numerical clearances absent from the question. | Identifies the free-gripper constraint and states its assumption that the drawer should end closed. |
| Retrieve pallets stored two deep | Discusses stability, then assumes vertical stacking. | Fixes a two-wide, two-high, two-deep layout when only depth is specified. | Distinguishes depth from height and conditions retrieval on what physically blocks access. |

The reader contains the full first-call text and answer behind each assessment. These four hand-checked prompts support selecting a demonstration. Broader model rankings would require a representative evaluation.

The archive contains 25 original Gemini and 25 original Argon calls in the two matched files. Every one stores two byte-identical strings in its thought-summary array. The reader preserves both entries. In the Astra 25-task summary run, 22 first turns retained nonempty text. All four displayed Astra summaries have same-call answers. The GLM first-turn median is 880 retained characters and the median share is 1.93% of each stored trace. Twenty of the 25 GLM first passes account for less than 5% of their record. The collector updates its answer on continuations, so pairing its first turn with the logged final answer would join different stages of the conversation.

A structural scan examined 1,944 JSON values across 145 historical files, including the curated corpus. It examined stored keys rather than words inside generated text. See `hosted-token-inventory.json` for scope and file counts. The saved rows have no sampled-ID arrays or logprobs fields identified by this scan. Existing increment metadata exactly rejoins all 312 tested historical log rows with those fields across the four model labels. These include repeated experiments. Those boundaries recover the historical reading copy after sentence deduplication. The old GLM quality field hard-coded a deduplication ratio of 1.0.

## Collection effort and fidelity

Replay has the largest documented experimental footprint, spanning 59 log files and 385 saved observations. The archive has no human-hour ledger or complete per-method billing data. Task-swapping controls showed that a fluent output could track the visible task. The more informative experiment recorded one generation at its source and checked exact IDs and bytes. For a task-grounded explanation on the hosted models, the same-call scratchpad-and-answer approach produced both fields in 93 of 100 records. A follow-up structured scratchpad changes the collection point. Symbolic notation was explicitly requested. In the Gemini bin-sort example it is just three periods. The corresponding Argon notation record has 7,563 characters. The curated Astra set has 39 summaries, 25 same-call scratchpads, 25 structured scratchpads, 25 structured-entry records and 25 each of the second-pass and composite records. Its reasoning_text and neuralese counts are both zero. The reader includes these methods on the identical task.

On the local scan example the sampled pieces for “ Scans” have IDs 2463 and 596. An alternative pair, 31108 and 82, gives identical UTF-8 bytes and the identical full count of 4,642 thinking tokens. This directly demonstrates the ambiguity in reconstructing IDs from a stored string and a count. The sampler receipt resolves that ambiguity for the local model. See `token-identity.json`.

### How the historical methods compare

The table counts curated records. Character counts cover the whole stored text, which for several methods includes follow-up turns. The dollar column sums positive amounts recorded in the corpus. Missing amounts and zeros may reflect bookkeeping. These sums cannot establish total spend or hours worked. Composite records reuse outputs from other channels.

| Saved channel | How the text was produced | Records | Median stored characters | Rows with positive cost | Recorded positive USD |
|---|---|---:|---:|---:|---:|
| `insolve` | Scratchpad requested alongside the answer in the solving call | 100 | 4,140.0 | 50 | $1.30 |
| `structured_scratchpad` | A later call fills a requested scratchpad schema | 100 | 16,540.5 | 50 | $1.13 |
| `summary` | Provider summary text accumulated and deduplicated across turns | 89 | 29,887.0 | 89 | $67.44 |
| `reasoning_text` | Provider reasoning field accumulated and deduplicated across turns | 84 | 33,925.5 | 84 | $3.83 |
| `composite` | A provider summary joined to a separate generation | 75 | 39,797.0 | 0 | — |
| `second_pass` | Another generation on the same task | 75 | 4,656.0 | 75 | $2.72 |
| `neuralese` | A prompt explicitly requests symbolic shorthand | 50 | 6,966.5 | 50 | $1.10 |
| `structured_entries` | A schema requests typed entries in chunks | 50 | 15,605.0 | 0 | — |
| `skeleton` | A generated account fills the slots of a supplied template | 5 | 1,801.0 | 5 | $0.19 |
| `native` | Gemini provider text assembled with sentence deduplication | 4 | 7,292.5 | 0 | — |

Source: `corpus/SUMMARY_CORPUS.jsonl`, SHA-256 `45591260b76cb79143ebf09feb7233873cb0203da2dc333d701244d91b3b64a1`.

## Increasing the output cap

Each comparison repeats a truncated prompt as one fresh generation. The only requested change is the 8,000-token cap. The table directly compares the overlapping sampler ID arrays.

| Earlier capture | Earlier IDs | Consecutive matching IDs from the start | New stop |
|---|---:|---:|---|
| captures/019-bins-0.json | 3,500 | 3,500 | limit |
| captures/019-chargers-0.json | 3,500 | 3,500 | limit |
| originals/019-task-15.json | 6,000 | 6,000 | eos |

A full repeat of the saved gripper request matched the first 2,484 sampled IDs out of 2,484 in the original response. Original stop: eos. Repeat stop: eos. The repeat response contained 2,484 IDs. See `replication.json`.

The local fixtures passed through the project's real capture paths for Gemini, Argon and Astra. 39 of 39 simulated route checks preserved the original field bytes. The deduplicated reading copy changed in 39. Re-encoding the untouched field recovered the sampled IDs in 39 checks using the known Qwen tokenizer. This comparison was possible because the sampler receipts survived independently. The two valid encodings of “ Scans” above show why a hosted text field and a token count alone cannot perform the same check.

## Controlled answer readout

In 4 paired comparisons the target prompt stayed fixed. The model received either its own emitted thinking span or the span for the opposite task condition, then chose between the two known integer answers under the same grammar. The own-span readout reproduced the original integer in 2 of 4 comparisons. Switching spans changed the readout in 0. In 0, the own-span result matched the target and the swapped-span result matched the donor. The original spans can explicitly state their answer. This measures sensitivity to an edited context under a restricted readout. It cannot establish which sentence caused the original unrestricted answer.

| Target capture | Original integer | Own span | Opposite span | Empty span | Opposite integer alone |
|---|---:|---:|---:|---:|---:|
| concise/019-aisles-0.json | 8 | 10 | 10 | 10 | 10 |
| concise/019-aisles-1.json | 10 | 10 | 10 | 10 | 10 |
| concise/019-gripper-0.json | 4 | 1 | 1 | 1 | 1 |
| concise/019-gripper-1.json | 1 | 1 | 1 | 1 | 1 |

Two additional controls completed on 4 targets. With an empty thinking span the readout matched the target on 2. With the opposite integer stated in a synthetic one-sentence span the readout followed that integer on 2. Both synthetic controls are labeled separately from model-generated spans.

## Unrestricted answer continuations

The two-integer constraint failed its own-span check on some targets. In an exploratory follow-up, the same four prompts received their own or opposite thinking span with no grammar or added answer cue. Both conditions used one identical new seed and an allowance of 1,100 answer tokens. Each answer had to reach EOS and give a bare or terminal boxed integer to score.

Of 4 pairs with scoreable answers on both sides, 4 reproduced the target using its own span. In 4 pairs the own span reproduced the target and changing to the opposite span produced the donor’s integer. These interventions change the text in the model’s context and can also change the number explicitly stated there.

| Target capture | Original integer | Own span | Opposite span | Empty span | Opposite integer alone |
|---|---:|---:|---:|---:|---:|
| concise/019-aisles-0.json | 8 | 8 | 10 | unscored | 8 |
| concise/019-aisles-1.json | 10 | 10 | 8 | 10 | 10 |
| concise/019-gripper-0.json | 4 | 4 | 1 | 4 | unscored |
| concise/019-gripper-1.json | 1 | 1 | 4 | 3 | 4 |

After observing the full-span swaps, we repeated the unrestricted readout with two synthetic controls. An empty span yielded the target number on 2 of 3 scoreable responses. A single sentence stating the opposite number yielded that number on 1 of 3 scoreable responses (4 such requests finished). These comparisons apply to the two task families, the selected seed and the edited local context.

Format check for the empty span. concise/019-aisles-0.json ended in **8** (comparison value 8). The table retains the original scoring rule.

Format check for the opposite number alone. concise/019-gripper-0.json ended in **2** (comparison value 1). The table retains the original scoring rule.

## Verification and sources

The shareable ZIP includes the standalone reader, the complete requests and original sampler responses for its local examples, their checksums and a verifier. The larger local experiment directory retains every saved response. Extract `verify_bundle.py` and run it against the ZIP. Supply the pinned tokenizer to also verify independent decoding. The sampled IDs come from the runtime response, ahead of grading or deduplication.

The model card specifies native thinking mode and the sampling settings. Google documents a summary interface and separately reports underlying thought-token usage. The linked Vertex article demonstrates probability scores for chosen output tokens and alternatives using Gemini 2.5 Flash. It supplies no reference sequence for the three target models. [Qwen model card](https://huggingface.co/Qwen/Qwen3-1.7B) · [Pinned weights](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF/tree/90862c4b9d2787eaed51d12237eafdfe7c5f6077) · [Pinned tokenizer](https://huggingface.co/Qwen/Qwen3-1.7B/resolve/70d244cc86ccca08cf5af4e1e306ecf908b1ad5e/tokenizer.json) · [Gemini thinking documentation](https://aistudio.google.com/docs/thinking#summaries) · [Vertex logprobs article](https://developers.googleblog.com/unlock-gemini-reasoning-with-logprobs-on-vertex-ai/)
