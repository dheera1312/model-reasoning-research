# Reproducing the Astra studies

The [source inventory](source-inventory.json) maps every file in the eight original study directories to its disposition. The [historical source directory](../../historical-source/review) contains byte-identical copies of all 21 Python study methods. The [original presentation scripts](../../historical-source/tmp) contain the three builders and the HTML reader's browser QA script. The study files under `review/astra-*` provide a second copy of each method for reproduction. Five match their originals byte-for-byte and 16 include portability or isolation changes. The three adapted builders read the exported visible fixtures. The studies share an OpenRouter Responses client pinned to `openai/gpt-6-astra`. Their matched follow-ups ask for purpose-created mathematical values or public mathematical investigations.

## Reading the verbatim originals

The [inventory](source-inventory.json) gives the path and SHA-256 for every original script. The two sets of paths serve different purposes. Files under `historical-source/` preserve the code used in the studies, including its original input assumptions, filesystem layout and retry behavior. Files under `review/astra-*/` provide the portable entry points described below.

The original paid drivers use an API key supplied through the environment and some call `load_dotenv` on project-local configuration filenames. The historical arithmetic graders use shipped public commitments or rely on the original local receipts, depending on the grading task. Checks that authenticate the donor state, compare raw arm inputs or recover the original blinded assignments need their original envelopes. Matrix setup checks also need the corresponding private decoder. The historical prime-gap control loads a separately supplied published proof.

The original HTML and two-page PDF builders consume provider-produced visible summaries and recorded answers from historical local streams or logs. The one-page PDF builder reads the original executed-step tool receipts. The HTML QA script uses a fresh headless browser to verify the existing local presentation. The original two-page builder and HTML QA script retain the source author's absolute filesystem paths. The two-page builder writes to its fixed output path. The portable builds below accept a new destination.

## Offline checks and sample generation

From the repository root:

```sh
python3 review/astra-sample/check_export.py
python3 review/astra-dense-49/rational_check.py --public review/astra-dense-49/cases/confirmation/public.json
python3 review/astra-sample/build_html.py --output /tmp/astra-reader.html
python3 review/astra-sample/build_pdf.py --output /tmp/astra-samples.pdf
python3 review/astra-executed-step/build_sample.py --output /tmp/astra-executed-step.pdf
```

Builders require a new output filename. The HTML reader uses the Python standard library. The two PDF builders use ReportLab and pypdf. The original PDF font set is Arial, Georgia and Courier New. The builders also support Liberation Sans, Serif and Mono. Output bytes depend on the fonts and library versions. All three builders produced byte-identical artifacts in the original font and library environment using the archive's visible fixtures.

The offline arithmetic checker verifies scores and mathematical predicates whose inputs travel in the export. The protected API items and original envelopes used in the historical equality audits are held locally. The response hashes recorded in original seals identify those historical receipts. They differ from the hashes of the visible exported views.

## Fresh experiments

The initializer creates a new, private directory outside Git worktrees. It bundles the study methods, plans and needed public inputs. It generates a new dense protocol hash manifest for the adapted methods. For the optional prime-gap control, supply your own text copy of the published proof with `--public-proof PATH`.

```sh
python3 review/astra-sample/run_workspace.py /absolute/new/astra-run
cd /absolute/new/astra-run/review
```

Use a Python environment with `cryptography` for the matrix and product pilots, `python-flint` for the factor baselines and uniqueness checks, and `z3-solver` for the matrix buyer. The factor orchestrators use the active Python interpreter or the explicitly configured `ASTRA_LADDER_FLINT_PYTHON`. The standalone dense buyer also accepts `ASTRA_FLINT_PYTHON` for its FLINT workers.

The donor and follow-up commands make paid API requests using the caller's `OPENROUTER_API_KEY` environment variable. Tool availability depends on the live route. Fresh private workspaces retain their own request envelopes and receipts for grading. In matched math trials the replay arm returns the original provider-issued reasoning items unchanged to the same provider. The public arm receives the same visible task, donor answer and follow-up without those items. The witness experiment includes donor-swap and visible-certificate controls. Results measure recovery of defined task values.

| Original method under `review/` | Export status and entry point |
|---|---|
| `astra-executed-step/experiment.py` | Adapted. Run `shell-python3`, `seal shell-python3`, `samples`, then `score`. Verifies the two tool executions, the winner, the checksum and matched inputs. The separate optional `both-receipts` calibration reconstructs the historical post-hoc request from the newly sealed tool outputs. |
| `astra-same-call-witness/experiment.py` | Adapted. Run `donors`, `samples`, then `score` to compare exact admissible-shift certificates and swap/calibration controls. |
| `astra-hash-only/test_commitment.py` | Adapted. Run `start`, `openings`, `freeze`, then `grade`. The explicit freeze command records the visible prediction hashes at the original manually recorded checkpoint. The analysis enumerates the admissible witness domain. |
| `astra-large-commitment/test_run.py` | Adapted. Run `setup`, `donors`, `replay`, then `grade`. Generates a fresh row-selection table, private decoding key, known-row calibration and modular-square check. Optional `prime-hardened` reconstructs the separately recorded 310-digit prime-product donor request. |
| `astra-large-commitment/buyer_solver.py` | Adapted to accept both exported visible receipts and the original provider response shape. Uses Z3 on public row totals. |
| `astra-large-commitment/product.py` | Adapted. Run `donors`, `replay`, then `score` for the 41-digit factor pilot. |
| `astra-large-commitment/product/buyer_product.py` | Exact. Uses independent, time-limited public factorization baselines. |
| `astra-factor-ladder/ladder.py` | Adapted. Implements the historical digit-size prompts, matched follow-ups and arithmetic score. Used by the streaming transport and sweep. |
| `astra-factor-ladder/stream_transport.py` | Adapted. `donor LABEL DIGITS`, `trials LABEL` and `repair LABEL [DIGITS]` retain each new stream and its terminal response in the private workspace. The terminal model is checked. |
| `astra-factor-ladder/recover_trials.py` | Adapted. `LABEL` retries missing trial responses. Streaming trials use the same streaming parser. |
| `astra-factor-ladder/sweep.py` | Adapted. Runs the 41-, 45- and 49-digit protocol, including conditional replacements and confirmations. Uses the export's isolation guard and handles unusable donors. |
| `astra-factor-ladder/retest.py` | Adapted. Repeats public 30-second misses in isolation with the same public priors. |
| `astra-factor-ladder/buyer.py` | Exact. Implements the timed public search used on the original ladder. |
| `astra-factor-ladder/verify_opening.py` | Exact. Checks submitted pairs and enumerates eligible pairs with FLINT-certified prime factors. |
| `astra-dense-49/experiment.py` | Adapted. `donor primary 12000` runs the dense 49-digit prompt. A qualifying primary triggers `donor confirmation 12000`. |
| `astra-dense-49/evaluate.py` | Adapted. `primary` runs the timed buyer before continuations and then grades. `confirmation primary` adds the primary commitment to the confirmation's public priors. Where a fresh ladder is absent, the four archived prior public products are available. |
| `astra-dense-49/buyer_dense.py` | Adapted only to use the caller's chosen FLINT interpreter. Preserves the timed phases, patterns and validation predicates. |
| `astra-dense-49/grade.py` | Exact. Verifies the dense rules, submitted product and tag, and the number of admissible openings. |
| `astra-dense-49/rational_check.py` | Exact. Implements the supplementary fraction search devised after primary grading and frozen before checking the fresh confirmation. |
| `astra-prime-gaps-control/run.py` | Adapted. `donor` runs the initial proof-reading calibration. `discovery` needs only the general research question. `samples` requires the separately supplied public proof and uses blinded labels. |
| `astra-prime-gaps-control/check.py` | Adapted. Validates raw input equality for a fresh cohort and unblinds its human-curated score files. The independent score files and calibration texts must be prepared for that cohort. |

The presentation builders are [build_html.py](build_html.py), [build_pdf.py](build_pdf.py) and [build_sample.py](../astra-executed-step/build_sample.py). They read the included [visible summary and scratchpad records](sample-records.json), dense public case files or visible executed-step receipts. The new [run_workspace.py](run_workspace.py) prepares private fresh runs. The new [check_export.py](check_export.py) verifies the historical visible export.

The transport checks used a local in-memory HTTP and SSE substitute with synthetic math values. These exercised hosted-tool receipt parsing, certificate and hash scoring, matrix decoding, product opening, factor workers, dense grading and blind candidate creation. Live inference was unnecessary for this export verification.
