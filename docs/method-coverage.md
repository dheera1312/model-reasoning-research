# Source coverage across the two research forks

The Astra fork and the Gemini 3.8 / Carbon fork used the same research directory. This audit compares the files in that directory with the repository and separately checks the authoring scripts used by the forks. Of 82 project Python files, **68 have a byte-identical original in Git, 7 have partial or adapted implementations, and 7 have only results or documentation**. The inventory records each original SHA-256, its exact copy when available, and its portable implementation or evidence. [File-by-file inventory](fork-method-inventory.json)

## Which originals are present

| Work | Historical source and evidence |
|---|---|
| Provider summaries, typed reasoning text and multi-turn critique | The original collectors preserve their three critique prompts, ordered field selection, raw per-turn journal and deduplicated reading copy. The runnable public adapters identify which answer belongs to which call. [Original summary](../historical-source/cot_harvest/summary.py) · [Original typed-field collector](../historical-source/cot_harvest/reasoning_text.py) · [Collector modes](../cot_harvest/METHODS.md) |
| Same-call scratchpad, templates, grading and copy comparison | Original InSolve, skeleton, judge and structured-copy code is present. The portable versions support initialized clients and offline fixtures. [InSolve](../historical-source/cot_harvest/insolve.py) · [Templates](../historical-source/cot_harvest/skeleton.py) · [Judge](../historical-source/judge.py) · [Copy comparison](../historical-source/structure_copy.py) |
| Wire capture and token controls | Carbon's original capture, its SDK comparator, and the Gemini/Astra bin stream verifier are archived. The raw-body checks require the operator's originals. Seven successful HTTP streams reproduced their historical verification JSON exactly in the source workspace. The exported visible-delta verifier runs in a standalone checkout. The saved open-weight control preserved 3,500 IDs and 8,244 UTF-8 bytes before deduplication. [Stream verifier](../tools/verify_visible_streams.py) · [Control receipt](../review/raw_capture_verification.json) |
| Astra same-call math and buyer controls | All **21** study scripts have exact originals, covering the published prime-gaps holdout, same-call witness, executed step, hash-only and large commitments, factor ladder, dense replication, and offline buyers. The runnable study tree has five unchanged and sixteen adapted scripts. The fork inventory also identifies the originals of three presentation builders and an HTML QA script. [Astra methods](../review/astra-sample/METHODS.md) · [Astra inventory](../review/astra-sample/source-inventory.json) |
| Gemini bin controls and Carbon bin experiments | Gemini's original overlap scorer is archived. Carbon's four-task collector, bin control, fixed-layout matched pairs, readable-text omission experiment, and route and proof graders have historical sources. Public inputs and outputs support offline scoring of both five-pair cohorts. [Gemini/Carbon method sources](../review/reasoning-study-2026-11-19/carbon-replays/method-sources.json) · [Fork authoring scripts](../review/reasoning-study-2026-11-19/carbon-replays/fork-method-sources.json) |
| Corpus review and open-weight calibration | The per-channel audit, turn segmentation, hosted first-call selection, local sampler, token identity, readout and reader builders are accounted for in the inventory. Rebuilding the historical method audit requires its full source log directory. The two corpus-v1 exports retain first-call visible fields used by hosted.py. Those projections reproduce hosted.json byte-for-byte. [Historical method audit](../review/method-audit.html) · [Open-weight controls and readers](../review/reasoning-study-2026-11-19/README.md) |

## Which originals are missing

| Historical file | What the checkout contains |
|---|---|
| cot_harvest/pad.py, cot_harvest/neuralese.py | Runnable public-answer-conditioned structured scratchpad and symbolic-notation methods, plus original corpus outputs. The original block-conditioned drivers are absent. |
| cot_harvest/codex.py | Structured-entry and grading components. The original session transport is absent. |
| cot_harvest/native.py | Native Gemini SDK collection, historical critique sequence, and raw field journaling. The archive uses an environment key. The historical file also searched other local projects for credentials. |
| cot_harvest/providers.py | Portable adapters for the public Responses and Chat Completions fields. The original combined transport module is absent. |
| batch.py, run.py | A runnable public collection CLI and original probe tasks. The mixed historical experiment dispatchers are absent. |
| cot_harvest/decode.py, cot_harvest/replay.py, az_astra.py | Results, corpus labels and controls for historical private-block decoding, cross-model replay and the Azure-pinned variant. The decoding drivers are absent. |
| cot_harvest/extractor.py, cot_harvest/toolspecs.py, smoke_test.py | Method documentation and outcome coverage for forced-planner/EchoCoT extraction. The orchestration, tool specifications and their offline simulation are absent. |
| review/gemini-bin-replay-control/run.py | Saved public control outputs, receipts and the original overlap scorer. The cross-model collection driver is absent. |

## Sample provenance

The Astra PDF and full reader rebuild from the exported visible records. The Gemini/Carbon ZIP matches the fork's final ZIP byte-for-byte. The repository's stand-alone HTML adds a paragraph identifying later follow-ups. The offline verifier compares the reader to all four original task pairs and both sets of ten Carbon replies. [Astra PDF](../review/astra-sample/astra-sample.pdf) · [Astra full reader](../review/astra-sample/astra-full-outputs.html) · [Gemini/Carbon ZIP](../review/reasoning-study-2026-11-19/gemini-carbon-sample.zip) · [Reader verifier](../review/reasoning-study-2026-11-19/sample_bundle.py)

Credentials, reusable state, original HTTP stream bodies and private request envelopes stay in the research workspace. The exported scores distinguish original provider fields, requested scratchpads and later generated answers. No hosted experiment in this archive has independent ground truth for private chain-of-thought tokens.

## Verification

Run these commands from the checkout using Python 3. The optional workspace argument verifies the entire original Python filename set and hashes as well as the exported copies.

```sh
python3 tools/verify_method_inventory.py
python3 tools/verify_method_inventory.py --workspace /path/to/original/project
python3 tools/verify_visible_streams.py
python3 review/astra-sample/check_export.py
python3 review/reasoning-study-2026-11-19/sample_bundle.py
```
