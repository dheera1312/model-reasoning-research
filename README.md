# Model reasoning research

Experiments on which reasoning-related outputs a buyer can obtain, how accurately the collector preserves them, and whether saved model state adds information beyond the original prompt and answer.

## Latest handoff

- [Carbon private-reasoning proof and session artifacts](review/carbon-share-2026-12-16/README.md) — final one-page PDF, reference screenshot, public sample evidence and deployment source.
- [Known-reference benchmark](review/known-reasoning-2026-12-16/README.md) — 26/26 byte-exact published control, fresh alignment tests and the current claim boundary.
- [Carbon scratchpad agreement review](review/carbon-agreement-2026-12-15/REPORT.md) — same-decision semantic comparison and reviewer records.
- [Astra / Carbon / Neon fidelity work](review/astra-codex-fidelity-2026-12-15/README.md) — paper metric, actual decodes, statistics and reference-evaluation kit.

[Run the twelve restored paths](docs/running-original-paths.md) · [Two-fork method and source audit](docs/method-coverage.md) · [File-by-file source inventory](docs/fork-method-inventory.json) · [All 11 public collection modes](cot_harvest/METHODS.md)

## Start with a sample

[Compare replay and scratchpad styles on three tasks](review/gemini-carbon-three-tasks/README.md). The bin, drawer and ledge examples show Carbon follow-ups, reader outputs from Gemini 3.8 source calls, and both models’ requested scratchpads with their same-call answers.

[Read the bin and drawer sample](review/bin-and-drawer/README.md) for both original prompts and the full saved reasoning fields and same-call answers from Carbon, Gemini 3.8 and Astra.

[Read the completed eight-item bin comparison](review/bin-three-models-carbon-complete-2026-11-21/README.md) for the original bin capture and verification records.

| Model | Reader | What to look for |
|---|---|---|
| GPT-6 Astra | [Two-page PDF](review/astra-sample/astra-sample.pdf) · [Full outputs](review/astra-sample/astra-full-outputs.html) | A provider summary and its same-call bin answer, three requested scratchpads, and two controlled factor-replay experiments. |
| Gemini 3.8 Flash | [Four full scratchpads](review/reasoning-study-2026-11-19/gemini-3.8-four-scratchpads.html) · [Bin provider output](review/gemini38-astra-bin-audit/gemini-3.8-bin-provider-sample.txt) | The bin scratchpad accounts for the missing eighth return. The provider-text example comes from a separate call. |
| Gemini 4 Carbon | [Four full scratchpads](review/reasoning-study-2026-11-19/gemini-4-carbon-four-scratchpads.html) · [Original bin fields](review/reasoning-study-2026-11-19/original-carbon-fields.txt) | The structured scratchpad, provider text and answer are distinct fields. |
| Local Qwen3 | [Sampled token records](review/reasoning-study-2026-11-19/four-samples.jsonl) | A locally instrumented run provides reference token IDs against which to test the capture. |

Download the HTML readers and open them locally. The Astra reader includes a JSON export of the displayed records.

## Results

- **Capture fidelity.** On the saved Qwen control, the collector retained all 8,244 original UTF-8 bytes before deduplication. The reading copy contains 2,650 bytes. The hosted bin audits compare streams and final fields from the same generation. [Positive control](review/raw_capture_verification.json) · [Gemini and Astra](review/gemini38-astra-bin-audit/findings.md) · [Carbon](review/carbon-stream-audit/findings.md)
- **Astra replay.** On two independent dense 49-digit commitments, all four same-state follow-ups recovered the unique pair and all four public-only model controls returned null. Public arithmetic also recovered both pairs. [Results, exact pairs and controls](review/astra-dense-49/findings.md)
- **Gemini replay.** Bin-specific controls tested whether a distinctive calculation also occurs from public inputs. The task itself explains the distance correction. [Matched controls and frequencies](review/gemini-bin-replay-control/findings.md)
- **Corpus audit.** 632 curated records span 25 tasks, five model families and ten collection channels. A separate lossless segmentation covers 177 provider-text records. Historical channel labels, grades and appearance-based scores need to be interpreted alongside the calibration results. [Corpus](corpus/SUMMARY_CORPUS.jsonl) · [Method audit](review/method-audit.html)

A hosted provider summary documents what the API returned. A requested scratchpad documents what the model wrote in its structured answer. A successful continuation can demonstrate recovery of a specific committed value when there is an independent verifier. The hosted experiments have no independent record of the private token sequence.

The [final Gemini/Carbon reader ZIP](review/reasoning-study-2026-11-19/gemini-carbon-sample.zip) contains four original task comparisons and both five-pair Carbon bin experiments. The [source audit](docs/method-coverage.md) identifies original code, portable adaptations and each missing original.

## Experiment index

| Question | Evidence |
|---|---|
| Which public outputs did the first-call collectors retain? | [Collection code and field definitions](cot_harvest/README.md) · [Hosted and open-weight study](review/reasoning-study-2026-11-19/README.md) |
| Did a continuation reproduce a held-out step from published research? | [Astra prime-gaps control](review/astra-prime-gaps-control/findings.md) |
| Could it identify the witness from the same original call? | [Certificate comparison](review/astra-same-call-witness/findings.md) · [Executed tool operand](review/astra-executed-step/findings.md) |
| Could it open a commitment that was absent from the visible answer? | [Hash-only trial](review/astra-hash-only/findings.md) · [Large-space commitments](review/astra-large-commitment/findings.md) |
| Could an offline buyer do the same arithmetic? | [41-, 45- and 49-digit ladder](review/astra-factor-ladder/findings.md) · [Dense 49-digit replication](review/astra-dense-49/findings.md) |

## Recheck the archive

Run from the checkout with Python 3.

```sh
python3 tools/verify_method_inventory.py
python3 tools/verify_original_scores.py
python3 tools/verify_original_structured.py
python3 tools/verify_original_cli.py
python3 tools/verify_collector.py
python3 tools/verify_visible_streams.py
python3 tools/verify_public_collectors.py
python3 tools/verify_legacy_collectors.py
python3 review/reasoning-study-2026-11-19/sample_bundle.py
python3 review/astra-sample/check_export.py
python3 validate_corpus.py
```

These checks run offline. The hosted stream command joins the exported visible text deltas and compares them to the original verification receipts. Original wire bodies have separate recorded hashes and remain in the local research workspace.

## Scope

This private repository is a research snapshot. It contains model outputs, selected source logs, experiment decisions, counterexamples, offline graders, verification receipts and shareable readers. The working collection directory remains available for ongoing experiments. Credentials, execution environments, reusable opaque provider state, and unfinished captures stay there. Historical extraction attempts are represented by their findings and control results. Third-party research is attributed to its publisher. No new model calls are needed to read or check the archive.
