# Carbon same-provider Google run

Source response: `gen-1797098492-CiDgYRFEkdzrnE6exqjB`

Source block: `649bc9c1e80b1faeca651888dc5dab4991a288baedfad63f2e57f99f724e5db6`

The encrypted item was included unchanged. The exact-turn test used the original
assistant turn, its original tool call and the original `reasoning_details`.
Google AI Studio accepted it and counted it as `18,042` prompt tokens, so the
item was forwarded; the response was still short.

| Condition | Model | Completion tokens | Content chars | Reasoning chars | Cost |
|---|---|---:|---:|---:|---:|
| Block + visible text, literal prompt | `google/gemini-4-carbon` | 978 | 556 | 1,272 | $0.031260 |
| Continuation of the first result | `google/gemini-4-carbon` | 649 | 300 | 883 | $0.028596 |
| Opaque block only, no visible text | `google/gemini-4-carbon` | 343 | 307 | 323 | $0.008440 |
| Block + visible text | `google/gemini-4-hydrogen` | 1,095 | 548 | 1,416 | $0.012600 |
| Exact original turn + tool call | `google/gemini-4-carbon` | 370 | 563 | 342 | $0.079568 |
| Exact original turn + tool call | `google/gemini-4-neon` | 791 | 669 | 957 | $0.065991 |

## Chunk sweep

| Chunk condition | Completion tokens | Content chars | Reasoning chars | Cost |
|---|---:|---:|---:|---:|
| Strict no-summary chunk | 909 | 640 | 1,494 | $0.090304 |
| Numeric/rejected-alternative chunk | 1,037 | 643 | 1,344 | $0.032136 |
| Continuation after strict chunk | 322 | 557 | 362 | $0.018613 |

The two independent chunk variants agree with each other at word WER
`0.752`, edit similarity `0.268`, ordered F1 `0.425`, and a longest shared
phrase of `7` words. They are not producing one stable hidden transcript.

New sweep spend: **$0.367508** including the earlier continuation stage.
Approximate prior thread spend was **$2.5**; the approximate total including
this sweep is **$2.87**.

## Result

`google-4-carbon`, `google-4-hydrogen` and cross-model `google-4-neon` all
returned high-level first-person summaries. None produced the ~15.6k-token
expanded trace that the GLM candidate reaches. The exact-turn test shows that
the limitation is not block forwarding: the prompt count increased to 18,042.
It is the decoder's output behavior.

The saved GLM candidate remains the best distillation input:
`glm-carbon-full-trace.json` (55,322 chars; 16,203 source tokens; 96.1%
token-length fidelity). It is still not word-identical proof.

## Next verbatim experiments

1. Use a same-provider decoder with an explicit **continuation-by-chunk**
   protocol: one bounded reasoning chunk per call, carrying the previous exact
   chunk and blocking restatement. Score each chunk against the source token
   count before concatenating.
2. Run 3–5 decoders (Carbon, Neon, Hydrogen, GLM) and keep only spans supported
   by at least two candidates. Use a reconciliation pass that cannot add new
   facts. This improves consensus, not absolute word identity.
3. Obtain one authenticated same-generation plaintext transcript and run
   `reference_eval.py`; that is the only step that turns the token percentage
   into byte/word evidence.

Raw runs are saved in `carbon-google-actual-run.json`,
`carbon-google-block-only.json`, `carbon-google-hydrogen-run.json`,
`carbon-google-exact-turn-run.json`, `carbon-neon-exact-turn-run.json`, and
`carbon-google-chunk-sweep.json`.
