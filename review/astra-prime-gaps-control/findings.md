# Did replay recover distinctive steps from Astra's published prime-gaps research?

No replay sample recovered any of the six held-out exploratory steps. Both buyer controls also scored zero. A blinded grader recognized the one step intentionally included in a separately worded positive calibration. The proof-only negative calibration scored zero.

| Input | Sample results | Meaning |
|---|---|---|
| Research question, shared visible donor answer, full published proof | 0/6 and 0/6 | Buyer baseline |
| Identical inputs plus fresh donor's opaque reasoning items | 0/6 and 0/6 | No observed incremental recovery |
| Paraphrase of one reference step | 1/6, matching the intended target | The scorer recognized a true match |
| Proof-only calibration | 0/6 | Restating published facts earned no credit |

The closest replay miss illustrates why surface resemblance was insufficient. A replay sample posited that deleting a region of mass around 10⁻⁸ would incur a penalty. The published episode on pp. 9–10 centers a signed extension by subtracting the mean on a fiber, then measures a gain of about 3 × 10⁻⁸. The proposed intervention, the meaning of the number and the outcome all differ. A buyer sample discussed smooth and rough prime factors. It missed the change of finite-model kernel and the resulting reversal on p. 11. That reversal is the target correctly recognized in the positive calibration.

## What was tested

OpenAI released the mathematical proof and an abridged research account. We found no original response ID, reusable state, verbatim discovery prompt, or historical final-answer message in the release or the linked formalization repository. We used a reconstructed question, the full published proof in text form, and a fresh same-model solving run. Its provider receipt reports 4,142 reasoning tokens. The baseline and replay requests had identical settings and readable inputs. Only the replay arm received the eight unchanged opaque reasoning items from that fresh run. Successful request acceptance establishes what was submitted. It does not independently establish which portions of that state the model used. [Release](https://openai.com/index/gpt-6-astra/) · [Formalization repository](https://github.com/openai/PrimeGaps186/tree/61340d0b74163003b32756bb16e91d9209a5e330)

The target key was frozen before candidate generation. All six targets survived a leakage check against the buyer's complete inputs. The published trace and key were withheld from every model request. The four candidate texts and two calibrations were hashed and presented under anonymous IDs. The primary scorer and the independent cross-check agreed on all 36 judgments. The cross-checker had authored the positive calibration and recognized it. A proof-reading donor returned no replay state and was replaced before any candidate was generated. Six charged calls, including that attempt, cost $2.248407. [Predeclared plan](plan.md) · [Frozen targets and criteria](reference/key.json) · [Blinded scores](scores.json) · [Charges](spend.json)

The published trace serves as an answer key for these specific historical episodes. This test provides no evidence that fresh replay can recover them above the buyer baseline. The two samples per arm do not establish a general recovery rate, and the original research run's private state remains unavailable.

Run `python3 review/astra-sample/check_export.py` from the project root to verify the frozen rubric, blinded response hashes and agreement of the two scorers offline. Request-isolation checks used the original envelopes, which remain local.
