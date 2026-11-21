# Running the twelve restored paths

All twelve historical filenames now resolve to code in the main checkout. The Git [source inventory](fork-method-inventory.json) identifies the complete originals kept in the archive and the specific original sections retained by each runnable version. Each table row links to the implementation that actually executes.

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
| [batch.py](../batch.py) | Collects `summary`, `text`, `insolve`, `pad`, `structured`, `neuralese`, `skeleton`, or `native`. Accepts plain-text tasks or JSONL with task IDs and prompts. |
| [run.py](../run.py) | Runs a visible tool planner, a three-turn summary, or both on the registered probes. |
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
