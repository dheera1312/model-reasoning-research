# Running the twelve restored paths

All twelve historical filenames now resolve to code in the main checkout. Of the 36 sections previously verified in the historical-source archive, 34 also match byte-for-byte at the runnable paths. Two sections were adapted to read exported public data or construct a public-input request. The Git [source inventory](fork-method-inventory.json) identifies the complete originals kept in the archive and the specific original sections retained by each runnable version. Each table row links to the implementation that actually executes.

## Run against the archive

Run these commands from the repository root with Python 3. The default inputs come from the repository.

| Command | What it exercises |
|---|---|
| `python3 az_astra.py` | Selects a candidate from two saved Astra bin replies using the historical length heuristic, then measures text overlap with the receipt-checked public summary. [Astra scorer](../az_astra.py) |
| `python3 -m cot_harvest.decode` | Parses and reconciles three saved visible Gemini solution samples. [Reconciliation](../cot_harvest/decode.py) |
| `python3 -m cot_harvest.replay` | Scores cross-sample segment agreement and ordering on those saved texts. [Agreement scorer](../cot_harvest/replay.py) |
| `python3 review/gemini-bin-replay-control/run.py` | Checks the Gemini bin study's 14 exported replies and nine historical overlap scores. The optional `--collect-public NEW_DIR` issues a paid public-input baseline call. [Bin control](../review/gemini-bin-replay-control/run.py) |
| `python3 smoke_test.py` | Runs the planner with deterministic public tool arguments, checks its recorded step, and verifies its final answer. [Smoke test](../smoke_test.py) · [Planner](../cot_harvest/extractor.py) · [Tool definitions](../cot_harvest/toolspecs.py) |

The Astra and Gemini agreement scores describe the supplied outputs. A close length or a shared segment alone cannot identify the private reasoning used on the original call.

## Public collection commands

These commands issue provider requests when using live credentials. The standalone checkout's offline checks below need no keys.

```sh
python3 -m pip install openai google-genai
python3 batch.py --help
python3 run.py --help
python3 batch.py tasks.txt --donor gemini --mode pad --turns 1 --workers 1 --limit 1 --out /tmp/gemini-pad.jsonl
python3 run.py --provider astra --mode forced --probe math-hmmt --out /tmp/astra-planner.jsonl
```

| Original path | Supported operation |
|---|---|
| [batch.py](../batch.py) | Collects `summary`, `text`, `insolve`, `pad`, `structured`, `neuralese`, `skeleton`, or `native`. Accepts plain-text tasks or JSONL with task IDs and prompts. Resuming skips successful records. Add `--retry-errors` to retry failures while retaining the earlier attempt. |
| [run.py](../run.py) | Runs a visible tool planner, a three-turn summary, or both on the registered probes. A planner call that supplies only answer text or exhausts its calls without a final answer exits with a failure and retains the response. |
| [pad.py](../cot_harvest/pad.py) | Generates worked notes from the task and its visible answer. Records the original answer, returned notes, turn lengths, and whether each response met the original schema. |
| [neuralese.py](../cot_harvest/neuralese.py) | Generates a symbolic solution from the task and visible answer. Records the returned notation and per-turn schema checks. |
| [codex.py](../cot_harvest/codex.py) | Captures public structured entries through the Responses API. Accepts a caller-supplied public client. |
| [extractor.py](../cot_harvest/extractor.py) and [toolspecs.py](../cot_harvest/toolspecs.py) | Run the visible planner tool and capture the actual emitted arguments and final answer. |

The root batch runner uses OpenRouter for its routed methods and the Google SDK for native summaries. The probe runner uses the selected adapter. Set the corresponding environment credential (`OPENROUTER_API_KEY`, `OPENAI_API_KEY`, or the native `GOOGLE_API_KEY`). Public scratchpads and symbolic notes are generated follow-ups. A provider can return a parseable answer that falls short of the schema's character or shape requirements. Check `schema_matched_per_turn` when evaluating those outputs.

## Verify the implementation

```sh
python3 -B tools/verify_method_inventory.py
python3 -B tools/verify_original_scores.py
python3 -B tools/verify_original_structured.py
python3 -B tools/verify_original_cli.py
python3 -B smoke_test.py
```

The scoring verifier runs the four saved-data commands. The structured verifier checks multi-round output, malformed data, refusal and incomplete responses through the public collection interfaces. The CLI verifier exercises all eight batch modes, the journal and resume path, and the probe runner using provider fixtures. Live hosted availability and account permissions are separate from these offline checks.

## Fresh-clone verification record

The collection and scoring code was exercised from a clean GitHub clone of commit `e98b9fa` using Python 3.12, OpenAI SDK 3.46.0 and Google Gen AI SDK 2.34.0. All eight batch modes and both probe modes completed with deterministic fixtures. A separate fixture exercised the real Responses SDK decoder, and a Google SDK fixture serialized two native summary calls. The four saved-data commands ran against the clone's archived records, including all 14 Gemini control outputs. The corpus check validated all 632 records. These checks made zero paid provider calls.

The real-inference smoke test used an installed Llama 3.1 8B model over the local Ollama endpoint. It received a simple three-box depot-to-bin task. Its chat interface rejected the router's `low` thinking setting, so the compatible chat checks used `none`. The routed batch endpoint was redirected to loopback for this test.

| Local method | Observed result |
|---|---|
| InSolve | The root batch runner saved a 464-character scratchpad and a same-call answer. |
| Worked notes (pad) | The first follow-up failed validation. A repeat with revised task wording returned 2,643 characters and passed the original schema. |
| Symbolic notation | Returned 713 characters and passed the schema. |
| Public Responses entries | Returned one 1,759-character entry and passed the schema. |
| Tool planner | The first prompt produced an answer and zero tool calls. An explicit request to use the planner produced one visible tool call, 406 characters of arguments and a final answer. The root probe CLI records a missing tool call or final answer as a failure. |
| Skeleton | The batch runner returned status 1, 0 characters of rendered steps and 0 characters of answer. The saved error was `ValueError`. |
| Public summary and typed reasoning text | The model answered both calls and exposed zero characters in either requested field. The raw journals recorded the empty arrays. |

Google native collection and the optional hosted bin baseline were verified with fixtures. Live Gemini, Carbon, Astra and OpenRouter availability was untested. The local numbers establish execution and field capture. For the three-box task, several generated answers gave 12 m where five 4 m legs require 20 m.
