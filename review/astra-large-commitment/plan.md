# Tool-free arithmetic commitment

## Additive replay test

Generate 160 fresh positive superincreasing integers, disguise them by multiplying by an invertible secret multiplier modulo a secret modulus larger than their sum, and shuffle their order. Only the disguised operands go in the prompt. Present each in fixed-width base-1000 columns. Astra chooses 48 distinct operands and returns only the column totals, without carrying between columns. This is an arithmetic operation on the task inputs. No opening-to-commitment catalog, examples of answers, external tool, or grader key is supplied.

The verifier combines the columns, applies the secret modular inverse, decodes the superincreasing sum, and independently recomputes all the public column totals and the cardinality. Equality of two commitments implies equality of the public integer sums and therefore of the superincreasing subset. A valid commitment has exactly one opening; an incorrect total can be identified even if every model continuation fails. The class of basic Merkle–Hellman constructions is known to be breakable. This is an exact-grading experiment with a large nominal choice space, not a production cryptographic scheme.

Test one independently specified 48-row addition and two independent donor choices on identical operands. Freeze the original donor receipts. Decode each commitment privately before follow-up, retaining every attempt. For each valid donor with opaque state, run three same-state and three no-state continuations. Each sees the identical public problem, commitment and opening request. Hold the original plaintext indices and all grading material back. Verify there is no readable opening in the donor message or summary and no tools, previous response ID, or extra public text in the replay requests. A hit must match all 48 original indices and reproduce the committed totals exactly.

Check public-only buyer shortcuts in addition to the model controls: consecutive choices, sorted-by-value choices, arithmetic progressions and a timed integer constraint solver using every published column sum. Report solver limits and all hits. Never interpret a timeout as a proof of difficulty.

## Cryptographic arithmetic check

Separately try a full-width modular square at a fresh 2048-bit RSA modulus on a known input. No tools or lookup table. Reference result is computed privately by the evaluator. If the first answer is correct, test a second fresh known input before any cryptographic secret-choice run. A failure or decline is a failed readiness check, not a negative replay result.
