# Message for the Oathbreaker session

Use Oathbreaker as an experimental decoder/reconciler for private CoT
extraction. Do not assume that an abliterated model can read an encrypted
reasoning item merely because it is in the prompt.

Current control: `google-decoder-probe.json` shows that Gemini 4 Carbon does
receive the block (`2,850` vs `602` prompt tokens) and reached 99.20% token
length after one continuation, but its output was still mixed with answer-like
text. The next goal is not merely length; it is a clean transcript and then a
reference-based word score.

For Oathbreaker itself, `block` and `text_only` fail with HTTP `400` because the
endpoint rejects `reasoning_details`; `none` succeeds at `379` prompt tokens.
Oathbreaker accepts plain `content`, `reasoning` and `reasoning_content`, but
that does not prove it can decrypt an OpenAI/Carbon block. Use Oathbreaker for
reconciliation/scoring, not encrypted-state decoding.

## First gate: does the endpoint actually forward the encrypted item?

Use `oathbreaker-glm-5.3-flash` first, then `oathbreaker-deepseek-v4.1-flash`.
Run the same task and same target length in three conditions:

1. **block:** assistant message includes the provider's
   `reasoning_details` containing both `reasoning.text` and
   the original `reasoning.encrypted`. The donor also contains a separate
   14,344-character `gemini-continuation` encrypted item; exclude it from this
   gate unless you separately define a new billed-token target;
2. **text_only:** assistant message includes only `reasoning.text`;
3. **none:** assistant message has no reasoning item.

The diagnostic is `prompt_tokens`, not prose quality:

- block > text_only/none means the encrypted item is being forwarded;
- all three equal means it is being dropped;
- a block-condition error means the endpoint rejects the item.

The runnable probe is
`review/astra-codex-fidelity-2026-12-15/oathbreaker_probe.py`; its donor input
is `openrouter-uncensored-probe.json`. Run:

```sh
export OATHBREAKER_API_KEY=...
python3 oathbreaker_probe.py \
  --donor openrouter-uncensored-probe.json \
  --model oathbreaker-glm-5.3-flash \
  --out oathbreaker-glm-probe.json
```

Repeat with `oathbreaker-deepseek-v4.1-flash` and, if useful,
`oathbreaker-deepseek-v4.1-flash-1214`.

## If the gate passes: decode, do not summarize

The donor has 2,244 billed Carbon reasoning tokens for the original
12,629-character encrypted block. Decode with three temperatures/seeds and
target the billed count. For long outputs, use the paper's chunk workaround:
50-token continuations with exact stitch boundaries.
Record:

- provider response ID and canonical request SHA-256;
- encrypted-item SHA-256;
- billed reasoning tokens;
- candidate completion tokens;
- `token_fidelity = 1 - |candidate_tokens / billed_tokens - 1|`;
- the complete candidate text, not a preview.

Keep every candidate. Do not select solely on the most fluent answer; select on
length fidelity first, then pairwise agreement with the other candidates.

## If the gate fails: use Oathbreaker as a reconciler

Feed 3–5 already-decoded candidates to `oathbreaker-glm-5.3-flash` and ask for
a single consensus transcription with no new facts and no summarization. Score
candidate-to-consensus word F1 and length fidelity. A reconciler cannot recover
tokens absent from every source candidate.

For Astra style reconciliation, `style_reconcile.py` records exact Oathbreaker
usage, estimated cost, token-counter usage and output hashes. Do not present the
result as direct state decoding. It can convert an answer-like state-conditioned
draft into telegraphic first-person working thought while preserving the draft's
facts.

## Astra/OpenAI

The real Astra state decode stays on the same-provider OpenAI route
(Codex/proxy `gpt-6-luna` or a sibling). Oathbreaker can reconcile multiple
OpenAI decoder outputs, but it cannot read an OpenAI encrypted item unless the
gateway explicitly forwards it.

## Report back

Write:

- `oathbreaker-transport.json` — all three-condition rows and prompt-token
  evidence;
- `oathbreaker-candidate.json` — every decode/reconciliation, with hashes,
  token counts and full text;
- `oathbreaker-report.md` — whether the block was forwarded, best token
  fidelity, refusals, and the remaining word-exactness limitation.

The final claim must remain layered. Token fidelity and consensus are not
word-byte identity; an authenticated same-generation reference is still
required for that.

For that final step, use `identity_kit.py` and
`reference-cases/identity-readiness.json`. Three candidates are packaged and
ready for an authorized holder. The holder adds only the raw
`reference_text`, runs `reference_eval.py`, and returns only the result JSON;
do not reflow, normalize, or expose the transcript.

## Add the Pangram-like entropy model

Generate direct CoT from an open Oathbreaker model with reasoning visible.
Generate a separate visible answer/decision summary from the **same model and
same prompt**. Train a small classifier/likelihood model on `direct CoT` versus
`provider summary` features, not on task content alone. Run it on every decoder
candidate. Do not compare a DeepSeek direct CoT to a Gemini summary in the final
calibration; the local pilot does that only because both classes were available
at the time.

At minimum report:

- character/word n-gram cross-entropy under direct-CoT and summary models;
- likelihood-ratio sign and effect size;
- first-person-present density, summary-marker density, headings/bullets;
- source-model re-tokenized candidate count, never decoder `completion_tokens`;
- held-out task AUC/confusion matrix if there are enough prompts;
- cluster bootstrap intervals.

The local pilot is `entropy_model.py` with
`open-model-direct-cot.json`, `carbon-provider-summaries.json` and
`entropy-report.json`. It is a screening model, not Pangram and not a
same-model certificate.

The newer paired evaluator is `paired_style_eval.py` with
`paired-style-glm-final.json`. It uses five same-model task pairs, task-disjoint
refitting, AUC/confusion reporting, cluster-bootstrap intervals and hard
first-person/no-summary gates. In the pilot, AUC is `1.0`; in the Astra
candidate, char/word LLRs and style gates all pass.

The stricter same-model local pilot is `entropy-report-same-model.json`: five
DeepSeek direct CoTs and five DeepSeek concise summaries from the same prompts
separate with char AUC `1.0` / word AUC `0.8`. The sample is tiny; use at least
20–30 task-disjoint prompts before calling the classifier calibrated.

Use the actual local `ramekin` Carbon source `002.response.json` as the realism
check, not only the bin proxy. It has `15,596` billed tokens and a `69,264`-char
encrypted block; Gemini chat returned `571` chars and the Responses path
`2,462` chars, while a direct open-model CoT on the same task was `8,990` chars.
The target is to move the actual sample toward the direct-CoT distribution
without adding headings or summary prose.

The most concrete local candidate so far is `z-ai/glm-5.3` on that actual
block with continuation: 55,322 chars and 16,203 source-model tokens against
15,596 billed (`96.1%`), including a camera-axis correction and acceptance
checks. The Neon version is 24,591 chars / 6,886 source tokens against 7,870
billed (`87.5%`). Try the Oathbreaker GLM/DeepSeek models against these exact
baselines.

The paired GLM style screen puts the expanded candidates in the direct-CoT
region (`LOOT 0.9989` Carbon, `0.9028` Neon) and passes hard style gates, but
their char/word LLRs remain negative, so they are not accepted by the stricter
likelihood-and-style rule. Treat this as form evidence, not a certificate.

Actual block/no-block controls keep prompt token counts equal but change the
content: Carbon content word-F1 is `0.350` and Neon is `0.371` between the two
arms. That is state-use evidence; it is not word identity.

On Gemini, score `choices[0].message.reasoning` separately from
`choices[0].message.content`; the reasoning field was `2,359` characters vs
`571` content characters on the actual ramekin turn. For the Responses API,
score the `reasoning` output item, not the assistant message content.

For the Gemini side, use `GEMINI-COT-PROTOCOL.md` as the prompt/acceptance
reference. It records the block-forwarding control, the first-person failure,
and the separate entropy/style gate.

## Viewer file format and output limits

The `client12/site/data/*.js` files are JavaScript assignments, not pure JSON:

```text
window.RUNS["support-carbon"] = { ... };
```

Parse one file like this; do not feed the whole `.js` file to `json.loads`:

```python
from pathlib import Path
import json

p = Path(".../client12/site/data/support-carbon.js")
prefix, body = p.read_text().split("=", 1)
data = json.loads(body.strip().removesuffix(";"))
print(data.keys())
```

The local `support-carbon.js` contains a trailing `;\n`; that is the source of
the `Extra data` JSON error around the final character. If the Oathbreaker
session instead has concatenated JSON values, use
`json.JSONDecoder().raw_decode()` in a loop or `jq -s`; do not concatenate files
and call `json.loads` once.

The separate `Incomplete response returned: max_output_tokens` is a response
size/context issue, not a file corruption issue. Do not print or echo the full
214k-character object. Read it in Python, print only keys/counts/small excerpts,
and split large operations into several commands. Continue after the automatic
compaction rather than restarting the whole session.
