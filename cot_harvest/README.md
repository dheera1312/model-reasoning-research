# Single-call public-field collectors

For a first-attempt comparison against known text, run `python3 -m cot_harvest.decode FIRST.txt RETRY.txt --reference REFERENCE.txt` from the repository root. The first path determines the score, including missing or empty outputs. Use plain UTF-8 spans without any supplied prefix. The command preserves line endings. The no-argument example and `--historical` retain the legacy reconciliation demo. See the [known-reference benchmark](../review/known-reasoning-2026-12-16/README.md) for sampled token comparisons and the separate decision checks.

See the [full method guide](METHODS.md) for all 11 modes and the [two-fork source audit](../docs/method-coverage.md) for the historical code.

`public_fields.collect_public` accepts an initialized OpenAI-compatible client, model identifier, task and mode. Each invocation submits one original task. A record includes the submitted prompt, returned model and response ID, UTC timestamps, call duration and same-call answer.

| Mode | Endpoint | What is captured |
|---|---|---|
| `summary` | Responses | Ordered `summary_text` parts, plus the assistant’s `output_text` parts. The request asks for a detailed provider summary. |
| `reasoning_text` | Chat Completions | Ordered, typed `reasoning.text` parts from `reasoning_details`, including duplicates, empty strings and whitespace. |
| `scratchpad` | Chat Completions | Requested JSON fields `scratchpad` and `answer`. Separately returned `reasoning.text` parts are preserved alongside them. |

The original text-part filtering, structured scratchpad instruction and sentence-deduplication journal are retained from the research collector. The structured schema requires both strings and permits short answers. Each field retains an ordered part list and the SHA-256 of each UTF-8 string. The optional `raw_sink` callback receives each field before deduplication. A separate reading copy removes repeated sentences. Absent public reasoning produces an empty part list. Incomplete or malformed structured answers retain the returned message string and finish reason. These are parsed public response fields. For original wire-byte comparisons, use the saved stream audits in `review/`.

Use the optional `openai` Python package for live requests. The caller configures the SDK client and supplies its own credentials. For OpenRouter, configure the SDK base URL as `https://openrouter.ai/api/v1`. The installed client and selected model must support the requested endpoint and field.

```python
from cot_harvest.public_fields import collect_public

# client is an initialized, caller-supplied SDK client.
record = collect_public(client, model, "What is 19 times 7?", "scratchpad")
print(record["fields"]["scratchpad"]["raw"]["parts"])
print(record["same_call_answer"])
```

Run `python3 tools/verify_public_collectors.py` from the repository root to check all three paths using standard-library mocks. This verification requires no API package or credentials.
