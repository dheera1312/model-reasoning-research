# Can we verify the words behind the Carbon bowl run?

**Decision on 16 December 2026 — hold the viewer for a verbatim-reasoning claim.** We can verify the original command records and identify which explanations agree with them. We have no independent original Carbon reasoning text or ordered token IDs for the same generation. Carbon word accuracy is **unknown**.

## The strongest Carbon example

Turn 2 moved the gripper by **[15, 315, −70] mm**. The model also recorded **[15, 370, −70] mm** as the alternative in the prediction field of the very same tool call. The 7,012-byte candidate mentions both vectors. It combines two later replies linked to that turn. Those numbers are useful for verifying the decision, but neither was a secret held out from the original public record.

The 38,900-byte version of turn 2 is a length-selected excerpt. The reported 51,837-byte sealed size does not establish how many bytes of original text existed, what the state contains or whether it uses compression. Dividing the replay size by that number would give a size ratio, with no interpretation as word accuracy.

Across 16 source responses the audit verified the IDs and order of 28 tool calls, including nine moves. The original usage total was 45,259 reasoning tokens. The longer reconstruction went from 72,683 recorded tokens to 45,545 after length selection. Supplied opening text occurs in the original scratchpad on 11/16 turns and 8/9 movements. Excluding those characters from a score cannot undo their influence on the rest of the passage.

The separate short replay file has 1,713 stored tokens across 16 responses. The replay provider reported 23,967 completion tokens including 22,689 new reasoning tokens. These are different counters. None measures how much original text was recovered.

## Where exact comparisons are possible

| Evidence | Verified observation | Interpretation |
|---|---|---|
| Published Gemini 3 Flash text | 26/26 saved hashes match the corresponding published text. All 6 retained reply strings match directly, with 0 edits across 2,657 whitespace words. | Reproduces a published reconstruction. The other 20 output strings were not retained. |
| Local Qwen same-seed repeat | 635/635 reasoning IDs in order and identical UTF-8 bytes on the single repeated case | Positive control for the local capture and scoring process. |
| Local Qwen independent generations | 8/8 same choices, 7/8 same final numerical error pairs, 0/8 exact reasoning texts or ID sequences | The same decision can accompany materially different explanations. |
| Carbon tool-call run | No reference transcript for the same call | No defensible verbatim percentage. |

The Google sample was the **26 shortest** of 63 rows with an adjusted token-count difference of zero in a 70-row shard. The 37 longer eligible rows were untested in that batch. The published column contains recovered text. Equality against this column cannot authenticate private model tokens. See the [dataset's local definition](../astra-codex-fidelity-2026-12-15/stolen-thoughts-data/README.md).

## Fresh test with a known reference

All eight new alignment tasks ran first without any reference available. We then recorded a different-seed response to each identical prompt from the same pinned open model. The original model emits its readable working and ordered token IDs directly. These references serve as the answer key for **wording**, while independent arithmetic determines the correct choice and distances. This experiment measures how reliably re-solving or continuing reproduces a known explanation. It does not simulate Carbon's opaque state.

On case 6, the gripper starts at 313 mm with a 269 mm target. A moves −63 mm to 250 mm, leaving 19 mm. B moves −38 mm to 275 mm, leaving 6 mm. Both runs chose B. The reference's final answer reported 38 mm for A, while the independent run reported 19 mm. The independently generated answer was more accurate and still failed to reproduce that particular error.

| Comparison | Exact sequences | Word edits / reference words | Token edits / sampled reference IDs |
|---|---:|---:|---:|
| New independent generation, complete working | 0/8 | 4,083 / 4,842 (84.3%) | 5,522 / 7,183 (76.9%) |
| New independent generation, suffix only | 0/8 | 3,615 / 3,946 (91.6%) | 4,967 / 5,911 (84.0%) |
| New continuation, suffix only | 0/8 | 3,337 / 3,946 (84.6%) | 4,474 / 5,911 (75.7%) |
| Archived independent, fixed window | 0/25 | 3,352 / 3,708 (90.4%) | 4,222 / 4,800 (88.0%) |
| Archived continuation, fixed window | 0/25 | 2,856 / 3,708 (77.0%) | 3,555 / 4,800 (74.1%) |

Two masked AI reviewers identified an explicit correctly directed comparison of both errors in all 24 generated passages (eight references, eight independent, eight continuations). A comparison can occur even if the final answer later changes. The task itself asks for both distances. These are straightforward comparisons, with no evidence of recovering a spontaneous private wrong turn. See [graded spans](decisions.json). Both reviewers used the same rubric and model family.

## What changed in the evaluation pipeline

- [First attempt](../../cot_harvest/decode.py) preserves the first requested file as UTF-8, including whitespace. Missing or empty attempts stay in place. The old length-based demo remains available explicitly and for the historical no-argument regression fixture.
- [Scoring](../../cot_harvest/known.py) compares raw bytes, whitespace words including case and punctuation, and sampled token IDs separately. Error rates are pooled unit-cost Levenshtein edits divided by reference length. Insertions can put these rates above 100%. No length or style score is treated as recovery.
- [Local collection](collect.py) records requests before inference and raw responses before parsing. The generation plan, eight prompts, seeds and model were fixed before inference. All 25 requests finished with a closing delimiter and no retry. Blind outputs were saved before any reference request. All 25 token streams and prompts were checked independently with the upstream tokenizer.
- The prefix diagnostic supplies 160 IDs including the opening marker. The 159 supplied reasoning IDs are excluded from the score. The matching independent suffix uses exactly the same start position. No supplied prefix included either numerical error as a standalone magnitude. No output hit the generation ceiling.
- The older study scored only 192 IDs per window. It used 25 complete references from 51 non-repeat source records and 12 different prompts. The two arms used different seeds. Its original word rule lowercases text and retains only runs of ASCII letters and digits. That gives 2,795/3,773 (74.1%) for the continuation and 3,292/3,773 (87.3%) for the independent arm. The continuation token edit rate coincidentally also rounds to 74.1%. The table uses the stricter case-sensitive whitespace rule throughout.
- The old viewer, original generation scripts, hosted runs and public links are unchanged. No new API spend. The two earlier primary batches total $0.775163 in saved usage. Including the identified diagnostics gives approximately $0.886, excluding other sessions or charges without usage records.

## Evidence needed before a verbatim claim

Have a reference holder independently retain the original text or original token sequence from the very same call, tied to a response ID and model version. Commit to one output before the holder reveals any reference. The holder can compare SHA-256 hashes of a precisely specified byte representation without disclosing the text. A matching digest establishes equality to that reference given trusted provenance. A mismatch alone cannot give word accuracy. For partial scores the holder needs to compute the edit distances, or share the paired reference. A token-ID comparison requires the original ordered IDs and encoding. If no one can provide that check, present only the provenance of visible fields.

## Reproduce locally

The [results](results.json), [ID checks](ids.json), [reviewer spans](decisions.json) and [frozen design](protocol.json) contain the compact evidence. The raw open-model captures are included in `raw-captures/` so the hashes and tokenizer checks can be rerun from this checkout. The earlier private archives and licensed dataset stay in their existing locations. This folder is for internal review.

From this directory with Python 3.12, `pyarrow` for the old Parquet file and `tokenizers` for the independent ID check, run the following commands.

```sh
python3.12 evaluate.py --fresh-only
python3.12 evaluate.py
python3.12 verify_ids.py
python3.12 check_decisions.py
python3.12 ../../tools/verify_known_reasoning.py
shasum -a 256 -c SHA256SUMS
```

The full audit accepts `--shard` and `--study` to locate the previous source files. The pre-existing provider run paths in `saved_audit.py` assume this workspace. For a new local experiment use a new copy of the scripts and the protocol in an empty study directory, with the [pinned Qwen3-1.7B Q8 weights](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF/blob/90862c4b9d2787eaed51d12237eafdfe7c5f6077/Qwen3-1.7B-Q8_0.gguf) and the same llama-server build. Run `python3.12 collect.py PATH_TO_LLAMA_SERVER PATH_TO_GGUF`. Never replace completed attempts. Independent runs may differ across hardware and runtimes. The evidence here is tied to the archived outputs.
