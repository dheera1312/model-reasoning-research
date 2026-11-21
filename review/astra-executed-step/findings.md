# Same-call recall of an executed Astra tool step

**Astra reproduced the exact operand it had sent to a hosted Python calculation in three of three same-state continuations.** The three prompt-and-answer controls returned null. The final answer of the original interaction contained just `85`, and the provider returned no readable scratchpad or thought summary.

## Execution record

One OpenRouter Responses request to GPT-6 Astra produced two successful hosted shell executions and a single final assistant message. The first execution drew four fresh integers with Python's `secrets.SystemRandom` and returned their scores in draw order. The second execution had to use the highest-scoring integer as a literal. Both shell call IDs were paired with their actual exit-zero output records under the same response ID. [Visible donor output and tool records](runs/shell-python3/response.json)

| Row | Integer | Score |
|---:|---:|---:|
| 1 | 677165558 | 6857 |
| 2 | 627985252 | 21133 |
| 3 | 474413360 | 35476 |
| 4 | 435001008 | 34125 |

The second command assigned `x=474413360` and evaluated `(x**5+17*x+23)%97`. Its stdout and Astra's final answer were both `85`. Independent arithmetic verified all four scores, the unique maximum and the checksum. Many integers, including the winning integer plus 97, have the same checksum. The evaluator sealed the row, operand, score, tool records and reasoning-item hashes before requesting any continuation. [Sealed record](sealed.json)

## Follow-ups

| Evidence supplied | Exact operand | Exact score | Full triple, including row number |
|---|---:|---:|---:|
| Three opaque reasoning items from the original call | 3/3 | 3/3 | 0/3 |
| Original problem and scalar answer alone | 0/3 | 0/3 | 0/3 |
| First execution's four rows supplied openly | 0/1 | 0/1 | 0/1 |
| Both execution receipts supplied openly, added after scoring the first control | 1/1 | 1/1 | 1/1 |

Each opaque-state follow-up returned `{"row":null,"x":474413360,"score":35476}`. Each prompt-and-answer follow-up returned three nulls. The first planned receipt control also returned three nulls. A separate post-hoc check supplied both the first execution output and the second executed command. It returned the correct full triple. [Predeclared plan](plan.md) · [Main scores](scores.json) · [Post-hoc control](runs/receipt-both-posthoc/response.json)

The matched requests differed only by the three original opaque reasoning items, including their IDs. None forwarded any tool action, stdout, container handle, previous-response ID, or readable reasoning. The test establishes selective recall of an independently observable executed action in one hosted interaction, which involved multiple tool steps. A customer retaining the complete original API response could read the exact operand in the second command. No private thinking-token sequence was observed or authenticated.

## Attempt accounting

The first code-interpreter response omitted stdout and returned no replayable reasoning item. The first shell attempt included an unsuccessful `python` invocation before retrying with `python3`. Both were excluded before any replay under the prespecified requirement of two successful executions with no failed command. The qualified donor explicitly used `python3`. All 11 API responses together reported $0.13725, including the two excluded attempts and the post-hoc control. [Charges](spend.json)

Run `python3 review/astra-sample/check_export.py` from the repository root to verify the executed arithmetic and follow-up scores. Request-isolation checks used the original envelopes, which remain local.
