# Running the public collection methods

Run the local fixtures first. They exercise the batch entry point, preserve duplicate visible parts before formatting, and compare the quality metrics with an archived Gemini bin record.

```sh
python3 -B tools/verify_collector.py
python3 -B tools/verify_public_collectors.py
python3 -B tools/verify_legacy_collectors.py
```

For new data, install the SDK for the selected provider (`openai` for OpenAI/OpenRouter or `google-genai` for Google). Configure the SDK using your API key. The batch command makes API calls and creates a new JSONL file. Each input line can be a task in plain text, or a JSONL object with an `id` and `prompt`. Omitting `--tasks` runs the six historical probes. Use a supported model ID for the chosen provider.

```sh
python3 -m cot_harvest.batch --provider openrouter --model "$MODEL" \
  --mode reasoning_text --turns 4 --tasks tasks.jsonl --out critique.jsonl
```

| Mode | Output and calls |
| --- | --- |
| `summary` | Responses API summaries. One solution plus optional public critiques. |
| `reasoning_text` | Typed Chat Completions `reasoning.text` parts. The run stops if the first response does not expose this field. |
| `chat_visible_fields` | The chat message's `reasoning` and `reasoning_content` strings and labeled reasoning text/summary parts, with the source field path for each part. |
| `native_summary` | Google Gen AI SDK text parts marked as thought summaries and the corresponding public answer parts. Use `--provider google`. |
| `insolve` | One schema-constrained answer with visible `scratchpad` and `answer` strings. |
| `structured_scratchpad`, `structured_entries` | An ordinary initial answer followed by one or more requested task-facing analyses. Each follow-up returns a `scratchpad` field. |
| `neuralese` | An ordinary initial answer followed by requested symbolic task notation in a `t` field. |
| `skeleton` | An initial answer and typed template steps. A repair call is made only if a template has missing required slots. |
| `grade`, `copy` | A seven-field rubric or a schema-constrained copy of supplied text. Provide both `prompt` and `summary_trace` in the input JSONL. |

For field collection, each `field` event retains the ordered strings, including duplicates and empty typed text parts, and a SHA-256 digest per string. Each `result` event contains the reading copy and corresponding answers. The critique implementation reconstructs history from user and assistant message text. A new critique or structured follow-up can form a different solution. The scratchpad and symbolic modes ask the model to write visible text. The grade is a stylistic and task-content assessment.

## Historical source mapping

The table describes the runnable adaptations. Original SDK transports for OpenRouter and native Google are archived separately. The [file-by-file inventory](../docs/fork-method-inventory.json) also identifies byte-identical archival copies, including the original summary, reasoning text, InSolve and skeleton collectors.

| Original source | Archive implementation | Parity |
| --- | --- | --- |
| `cot_harvest/fields.py`, `copyaudit.py`, `fidelity.py` | Files of the same names | Original model aliases and scoring math. |
| `cot_harvest/summary.py`, `reasoning_text.py` | `collector.py`, `public_fields.py`, `methods.collect_review`, `metrics.py` | Original ordered-part hashes, sentence deduplication and quality formulas. Adapted follow-up prompts review the public answer. |
| `cot_harvest/native.py`, `providers.py` | `methods.collect_review` for Google and `public_fields.collect_public` for OpenAI-compatible providers | Authenticated public SDK clients. Google history consists of explicit text messages. |
| `cot_harvest/insolve.py` | `public_fields.collect_public`, mode `scratchpad`; batch mode `insolve` | Historical task prefix and same-call field names. Schema accepts shorter strings. Malformed JSON retains the public message text and parse status. |
| `cot_harvest/pad.py`, `codex.py`, `neuralese.py` | `methods.collect_structured` | Public-answer-conditioned counterparts for repeated schema entries and symbolic notation. Historical corpus rows retain their original conditioning labels. |
| `cot_harvest/skeleton.py` | `templates.py`, `methods.collect_skeleton` | Original eight templates, prompt and rendering. Schema permits unused slots to be empty, and repair uses fixed step indices. |
| `judge.py`, `structure_copy.py` | `methods.grade_trace`, `methods.copy_visible_text` | Original seven rubric fields and excerpt limits. Copy scoring keeps the original 4,500-character chunk default and 0.99 similarity threshold, checks every chunk, and reports exact rejoin separately. |
| `probes.py`, `batch.py`, `run.py` | `probes.py`, `batch.py` in this package | The original six task records, an explicit provider/model choice, an ordered per-turn journal, and a sequential batch runner for the listed modes. |
| `cot_harvest/decode.py`, `replay.py`, `extractor.py`, `toolspecs.py`; historic private-session transports | Archived corpus channels, findings and control results | The [source audit](../docs/method-coverage.md) links the full public planner, original tool schemas and offline agreement metrics. The private-state collection loops remain local. |
