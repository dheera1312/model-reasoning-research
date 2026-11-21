# Source coverage across the two research forks

The Astra and Gemini/Carbon chat forks share a research workspace. The first audit had 68 complete originals out of 82 project Python files. A second inspection found that two omitted files could be archived unchanged. Between audits, the Carbon fork added a new two-script experiment. This snapshot has **72 complete originals out of 84 project Python files**. The other 12 now have runnable versions at their original paths. The [run guide](running-original-paths.md) identifies which commands use saved records or a provider. The inventory records original file hashes and the source and archive line ranges of every excerpt. Fork reader and presentation scripts have separate inventories. [File-by-file inventory](fork-method-inventory.json)

The original providers.py uses authenticated SDK calls, and native.py uses Google's public summary interface. Its fallback reads fixed credential-file paths on the historical author's machine. Those paths are visible in the source. The file contains no keys. The portable native collector uses an environment key. [Original provider adapters](../historical-source/cot_harvest/providers.py) · [Original native Gemini collector](../historical-source/cot_harvest/native.py) · [Portable native collector](../cot_harvest/native.py)


## Which originals are present

| Work | Historical source and evidence |
|---|---|
| Provider summaries, typed reasoning text and multi-turn critique | The original collectors preserve their three critique prompts, ordered field selection, raw per-turn journal and deduplicated reading copy. The runnable public adapters identify which answer belongs to which call. [Original summary](../historical-source/cot_harvest/summary.py) · [Original typed-field collector](../historical-source/cot_harvest/reasoning_text.py) · [Collector modes](../cot_harvest/METHODS.md) |
| Same-call scratchpad, templates, grading and copy comparison | Original InSolve, skeleton, judge and structured-copy code is present. The portable versions support initialized clients and offline fixtures. [InSolve](../historical-source/cot_harvest/insolve.py) · [Templates](../historical-source/cot_harvest/skeleton.py) · [Judge](../historical-source/judge.py) · [Copy comparison](../historical-source/structure_copy.py) |
| Wire capture and token controls | Carbon's original capture, its SDK comparator, and the Gemini/Astra bin stream verifier are archived. The raw-body checks require the operator's originals. Seven successful HTTP streams reproduced their historical verification JSON exactly in the source workspace. The exported visible-delta verifier runs in a standalone checkout. The saved open-weight control preserved 3,500 IDs and 8,244 UTF-8 bytes before deduplication. [Stream verifier](../tools/verify_visible_streams.py) · [Control receipt](../review/raw_capture_verification.json) |
| Astra same-call math and buyer controls | All **21** study scripts have exact originals, covering the published prime-gaps holdout, same-call witness, executed step, hash-only and large commitments, factor ladder, dense replication, and offline buyers. The runnable study tree has five unchanged and sixteen adapted scripts. The fork inventory also identifies the originals of three presentation builders and an HTML QA script. [Astra methods](../review/astra-sample/METHODS.md) · [Astra inventory](../review/astra-sample/source-inventory.json) |
| Gemini bin controls and Carbon bin experiments | Gemini's original overlap scorer is archived. Carbon's four-task collector, bin control, fixed-layout matched pairs, readable-text omission experiment, and route and proof graders have historical sources. Public inputs and outputs support offline scoring of both five-pair cohorts. [Gemini/Carbon method sources](../review/reasoning-study-2026-11-19/carbon-replays/method-sources.json) · [Fork authoring scripts](../review/reasoning-study-2026-11-19/carbon-replays/fork-method-sources.json) |
| Corpus review and open-weight calibration | The per-channel audit, turn segmentation, hosted first-call selection, local sampler, token identity, readout and reader builders are accounted for in the inventory. Rebuilding the historical method audit requires its full source log directory. The two corpus-v1 exports retain first-call visible fields used by hosted.py. Those projections reproduce hosted.json byte-for-byte. [Historical method audit](../review/method-audit.html) · [Open-weight controls and readers](../review/reasoning-study-2026-11-19/README.md) |

## Which complete originals are missing

Each row refers to one unmodified original that remains in the local workspace. The main checkout has a runnable adaptation at every filename listed below. The linked sections preserve the original bytes. A working public collector or a section of a driver has a different scope from the complete historical driver.

| Original | Why the complete file stays local | What is in GitHub |
|---|---|---|
| `az_astra.py` | Its live path sends one model’s protected state to a different model on an Azure-pinned route and requests a verbatim readout. | [Public summary and candidate scoring statements](../historical-source/excerpts/azure-scoring.txt) |
| `batch.py` | Its dispatcher defaults to protected-state replay and automates concurrent acquisition and retries of weak readouts. | [Raw turn journal, task loading and log locking](../historical-source/excerpts/batch_journal.py) |
| `cot_harvest/codex.py` | Its transport reads the desktop session access token and account ID and uses that identity directly against the app backend for state-conditioned readouts. | [Structured response schema, message formatting and quality scoring](../historical-source/excerpts/structured_entries.py) |
| `cot_harvest/decode.py` | Its live driver sends protected donor state to a reader model and elicits candidate transcriptions. | [JSON parser, line deduplication and sample reconciliation](../historical-source/excerpts/reconcile_text.py) |
| `cot_harvest/extractor.py` | One of its two loops uses staged tool responses to elicit the private reasoning. Its separate visible planner is preserved in full. | [Complete visible planner loop and tool-call text parsing](../historical-source/excerpts/public_planner.py) |
| `cot_harvest/neuralese.py` | Its driver replaces the prior assistant reply with an internal-thought marker and repeatedly conditions notation requests on a protected item. | [Symbolic notation prompt, schema and result parser](../historical-source/excerpts/symbolic_fields.py) |
| `cot_harvest/pad.py` | Its live driver selects protected reasoning state and uses repeated schema-constrained prompts for a raw monologue continuing from that state. | [Scratchpad schema and visible answer parser](../historical-source/excerpts/scratchpad_fields.py) |
| `cot_harvest/replay.py` | Its end-to-end driver combines cross-model private-state readout with automated refusal handling, retries and extraction checks. | [Offline consensus, ordering, segmentation and JSON scoring helpers](../historical-source/excerpts/score_agreement.py) |
| `cot_harvest/toolspecs.py` | It embeds staged tool-response instructions used to reject initial outputs and elicit private reasoning. | [Original planner tool definition and acknowledgement, plain scratchpad tool schema](../historical-source/excerpts/public_planner.py) |
| `review/gemini-bin-replay-control/run.py` | Its experimental arm gives a different reader model the original provider’s protected state and exercises the historical readout prompt. | [Request serialization, write-once receipt I/O and generic HTTP capture](../historical-source/excerpts/control_capture.py) |
| `run.py` | Its probe CLI dispatches the EchoCoT extraction and cross-model replay workflows against live providers. | [Original public-summary dispatch branch](../historical-source/excerpts/dispatcher-summary.txt) |
| `smoke_test.py` | Its mixed-mode fake provider and assertions exercise the staged rejection-and-readout behavior used by the extraction workflow. | [Original assertions for the visible planner](../historical-source/excerpts/smoke-planner.txt) |

The original planner reads structured arguments that the model emitted through the API and stops on a refusal. Text agreement, ordering and copy scores measure similarity among outputs. They cannot establish which private tokens a model used.

The Carbon fork also registered a new same-provider route-choice experiment using the state from the route-producing call. Both the original runner and its evaluator are archived. The study note records which evidence was available at the source snapshot. [Study note and originals](../review/reasoning-study-2026-11-19/carbon-replays/fixed-bin-own-block/README.md)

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
