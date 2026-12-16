# Carbon / Neon only audit

## Focus

This narrows the active work to the actual Carbon `ramekin` and Neon
`between` source responses. The Astra proxy case remains packaged but is not
part of this focused pass.

## Current strongest candidates

| Source | Candidate | Billed tokens | Candidate tokens | Token fidelity | Style gate | Direct probability |
|---|---|---:|---:|---:|---|---:|
| Carbon `ramekin` | `glm-carbon-full-trace` | 15,596 | 16,203 | 96.1% | pass | 0.9989 |
| Neon `between` | `glm-neon-full-trace` | 7,870 | 6,886 | 87.5% | pass | 0.9028 |
| Neon `between` | `glm-neon-full-trace-continued` | 7,870 | 7,156 | 90.9% | pass | 0.9444 |

The continued Neon candidate is a strict prefix extension of the original
candidate. Its corrected combined SHA-256 is
`3f1e3514c1b76d42038a1bc00ed63248c4b08a739473aeba9625660a7271db82`.
Its measured token length is 7,156 tokens against the 7,870-token billed and
archived reasoning target, for 90.93% length fidelity. The earlier 7,702-token
value came from the stale archived response metadata and is no longer used for
the corrected candidate.

The first continuation had mismatched provenance: it was generated from
`between2/neon/002.response.json` (`gen-1797107489-nvcRHl0hBq4nZV3aL2gK`),
whereas the manifest binds to the original `between/neon/002.response.json`
(`gen-1797099493-qBSCz9tUjBXqOPp8V2V1`). The bad-provenance artifacts remain as
`glm-neon-continuation.between2-provenance.json` and
`glm-neon-continuation-candidate.between2-provenance.json`.

The continuation was regenerated from the original manifest-bound context at a
cost of $0.0153116 through OpenRouter. Its response ID is
`gen-1797378130-U0DZsgP7VDMq8y0B6ggN`; its canonical continuation request
SHA-256 is
`9ba001026456dc8b1334bbf41c90c39acc418850fa802535622d0b703636bf8a`.
`repackage_neon_reference.py` now writes the corrected text/hash into the
reference request and the focused manifest. The provenance audit reports 3/3
binding passes, 3 ready cases, and 0 generation mismatches.

The `96.1%`, `87.5%`, and `90.9%` values remain token-length fidelity only.
They do not mean word or byte identity.

## Candidate sweep

The saved Carbon/Neon artifacts were flattened into 34 unique text candidates
and scored by `paired_style_eval.py`. The result is
`carbon-neon-style-eval.json`. The style model still has the known
domain-mismatch limitation: several candidates have high direct-CoT
probability but negative character/word likelihood ratios.

The three current best candidates pass the hard style gates and have the
highest saved token-length fidelity. No candidate should be accepted as
word-identical without the authorized same-generation reference.

For the corrected continued Neon candidate, the hard style gate passes and the
LOOT direct-CoT probability is 0.9330. The diagnostic style score still fails:
character direct-minus-summary LLR is `-0.175774`, and word LLR is
`-1.165057`, so `accept_style_diagnostic = false`. This is stronger reason not
to claim exact provenance from style alone.

## Proxy word overlap

`carbon_neon_proxy_eval.py` scored both Neon candidates against the raw
`reasoning.text` from the source response and the final tool-call scratchpad.
These are exploratory proxies, not an authorized same-generation reference.

`audit_carbon_neon_provenance.py` now verifies manifest hashes, candidate
hashes, archived request IDs, canonical request hashes, encrypted-block
hashes, block lengths, billed-token counts, and generation binding. Its
current output is `carbon-neon-provenance-audit.json`: all three reference
bindings pass, but one generation binding remains mismatched.

| Candidate | Provider-text F1 | Provider-text WER | Scratchpad F1 | Scratchpad WER |
|---|---:|---:|---:|---:|
| `glm-neon-full-trace` | 5.43% | 3.679 | 12.60% | 5.913 |
| `glm-neon-full-trace-continued` | 4.92% | 4.209 | 11.25% | 6.779 |

Thus, adding continuation text improved length fidelity and slightly improved
the style model's likelihood ratios, but worsened offline overlap with the
provider text and scratchpad. It is still a trace-like candidate, not an
exactness candidate.

## Holder path

Use the focused three-case package at
`reference-cases/carbon-neon-only-manifest.json`. The holder should add only
the raw `reference_text`, run `reference_eval.py`, and return the result JSON.
The candidate hashes are already verified in the manifest.
After adding references, the holder can preflight the package without
evaluating or exposing its contents:

```sh
python3 reference_eval_bundle.py \
  --manifest reference-cases/carbon-neon-only-manifest.json \
  --only-ready \
  --dry-run
```

The new `neon-between-002-glm-full-trace-continued` case evaluates the
strict-prefix continuation candidate against the original manifest response.

To score all three cases in one pass without returning the transcript, add
`reference_text` to each case, then run:

```sh
python3 reference_eval_bundle.py \
  --manifest reference-cases/carbon-neon-only-manifest.json \
  --only-ready \
  --out-dir reference-results \
  --out reference-results/carbon-neon-bundle.json
```

The next useful spend is provider-side retrieval or evaluation, not another
blind decode sweep.
