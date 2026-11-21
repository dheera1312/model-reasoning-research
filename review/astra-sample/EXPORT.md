# GPT-6 Astra research archive

The [two-page sample](astra-sample.pdf) contains the complete API summary and answer from a robot sorting task, followed by the results of two factor-recovery experiments. The [full outputs](astra-full-outputs.html) distinguish the provider's summary field from three visible scratchpads explicitly requested in a structured solving task. Each record includes the corresponding user prompt and final answer.

| Study | Evidence in this archive |
|---|---|
| [Dense 49-digit factors](../astra-dense-49/findings.md) | Two original commitments, eight scored follow-ups, unique factor pairs, timed public buyers, and a supplementary fraction search |
| [Factor-size ladder](../astra-factor-ladder/findings.md) | Four completed arithmetic certificates, an unusable attempt, model scores and public solver results |
| [Executed Python step](../astra-executed-step/findings.md) | Two recorded commands with their stdout and exit status, follow-up answers and calibrations. [Forwardable sample](../astra-executed-step/astra-replay-sample.pdf) |
| [Held-out prime-gap investigations](../astra-prime-gaps-control/findings.md) | Frozen rubric, six blinded answers, scoring evidence and control assignments |
| [Same-call mathematical witnesses](../astra-same-call-witness/findings.md) | Two mathematical certificates and nine scored continuations |
| [Hash commitments](../astra-hash-only/findings.md) | Assisted and unaided attempts, public nonce and digest, and a searchable finite witness domain |
| [Large commitments](../astra-large-commitment/findings.md) | Row-selection, modular arithmetic and factor-product pilots, including declines and public solver baselines |

## Recheck the records

From the repository root, Python 3 can recompute the executed arithmetic, validate the shift certificates, enumerate the hash domain, check six factor products against their openings and verify blinded prime-gap hashes and scorer agreement.

```sh
python3 review/astra-sample/check_export.py
```

Run the frozen supplementary fraction search on either included public factor commitment. It uses the Python standard library.

```sh
python3 review/astra-dense-49/rational_check.py --public review/astra-dense-49/cases/confirmation/public.json
```

The 30-second buyer is [buyer_dense.py](../astra-dense-49/buyer_dense.py). Install `python-flint` in the interpreter used for the FLINT phases, or set `ASTRA_FLINT_PYTHON` to a trusted interpreter with that dependency. The [dense grader](../astra-dense-49/grade.py) checks submitted openings and certifies uniqueness with FLINT. The separate [row-selection buyer](../astra-large-commitment/buyer_solver.py) uses `z3-solver`.

## Methods and provenance

The [method guide](METHODS.md) links to byte-identical archival copies of the 21 historical Python study methods, three presentation builders and one browser QA script. It also documents the portable versions and their dependencies and entry points. The [file-by-file inventory](source-inventory.json) lists exact copies, adaptations and local-only originals. The archived results and presentation artifacts can be studied offline. For a fresh paid reproduction, initialize a separate private run directory and supply your own key through the environment as described in the guide.

## Evidence retained locally

The original request envelopes, API streams, opaque continuation items and identifiers remain with the local experimental records. Exported files named `runs/.../response.json` contain the visible assistant text, requested model and completion status. The qualified executed-step donor also includes the two checked Python commands and their outputs. Historical SHA-256 values refer to the original local bytes wherever the exported record is a redacted view. The original request-isolation audit cannot be rerun from this archive.

The prime-gap rubric names local copies of the full published proof and the retrospective research account. Its [source URLs](../astra-prime-gaps-control/reference/key.json) identify the publisher-hosted originals. The archive contains our paraphrased research targets and the blinded outputs. The row-selection pilot's private setup also remains local.

The original dense buyer's archival checksum is retained alongside the fraction-search checksum. The exported buyer uses the caller's Python or the explicitly configured FLINT interpreter in place of the original machine's temporary executable. Its verification predicates and search algorithm are unchanged. The exported buyer SHA-256 is `f52dd5c658d5546e041d97eacd03d87b901e608e413c3d6ce265374be1a72092`. The fraction search retains its original file hash. The row-selection buyer accepts the exported visible-output format as well as the historical response shape.
