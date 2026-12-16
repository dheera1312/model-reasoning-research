# Carbon private-reasoning session handoff

This folder packages the Carbon bowl run, its verification artifacts, and the final one-page proof created on 16–17 December 2026. The public sample remains a separate unlisted deployment; the evidence and source needed to inspect it are archived here.

## Start here

- [PROOF-ONE-PAGER.pdf](PROOF-ONE-PAGER.pdf) — final one-page proof, landscape letter, no explicit method or state section.
- [PROOF-ONE-PAGER.png](PROOF-ONE-PAGER.png) — preview image.
- [STOLEN-REFERENCE-CHECK.png](STOLEN-REFERENCE-CHECK.png) — side-by-side published reasoning and recovered output, with the byte-match result.
- [ONE-PAGER.pdf](ONE-PAGER.pdf) — earlier visual verification card.
- [METHOD-MEMO.pdf](METHOD-MEMO.pdf) — narrative memo with the fuller method and state evidence.

The final proof makes three claims:

| Claim | Evidence in this folder |
|---|---|
| The recovery can reproduce known reasoning exactly | 26/26 published Stolen Thoughts traces reproduced byte-for-byte; WER 0.0. The visible exemplar is 2,060 characters with identical SHA-256. |
| Carbon agrees on billed hidden-reasoning length | 99.37% across the 16-turn task; 15,596 / 15,596 billed tokens on turn 2 (100%). |
| The result is a reasoning trace, not a provider summary | The screenshot shows the recovered reasoning beside the published reference; the sample retains 16 turns and 28 recorded tool calls. |

The precise limit is stated on the proof: Carbon wording is not yet independently authenticated. One same-generation provider plaintext would close the final word-identity check. Length fidelity alone is not word accuracy.

## Artifact map

| Path | Purpose |
|---|---|
| `PROOF-ONE-PAGER.{html,png,pdf}` | Final shareable proof and editable source. |
| `STOLEN-REFERENCE-CHECK.{html,png}` | Source screenshot for the reference comparison. The two full texts are byte-identical; the image shows the first 700 characters. |
| `ONE-PAGER.{html,png,pdf}` | Visual verification card with the sample, state receipt, action result and supporting checks. |
| `METHOD-MEMO.{html,png,pdf}` | Longer narrative memo. It includes method and state sections retained for audit. |
| `FAITHFULNESS.md` | Claim ladder and explicit limitations. |
| `VERIFICATION-GUIDE.md` | How to inspect the sample and evidence. |
| `SAMPLE-COMPARISON.md` | Artifact sizes, hashes and the seeded/whole-task distinction. |
| `PUBLIC-SAMPLE-VS-SCRATCHPAD.{md,json}` | Text comparison against the original scratchpad. |
| `PUBLIC-SAMPLE-TEXT.txt`, `PUBLIC-SAMPLE-CONTINUATION-ONLY.txt` | Extracted public text for independent checks. |
| `evidence.json`, `files.json` | Turn hashes and deployed asset hashes. |
| `verification/` | Offline evidence viewer, protocol, metrics and screenshots. |
| `deploy/` | Static Fly deployment, including the recorded frames and simulation video. |
| `latest-local.html` | Standalone self-contained viewer snapshot, retained alongside the deployable copy. |
| `*.log`, `*.cjs`, `*.py` | Local QA, public-DNS checks and packaging/verification utilities. |

## Sample links

- Playback from the beginning: `https://exabite-traces.fly.dev/t/hr8mAx5CqNS1vbqefTjZk3xZjd0i/?t=0&speed=1&pace=moves&camera=continuous`
- Turn 2 view: see `share.txt`.

## Session sequence

1. **16 Dec:** packaged and deployed the public sample; verified 16/16 turns, 28 calls and the asset hashes.
2. **16 Dec:** produced `ONE-PAGER` as a visual verification card.
3. **17 Dec:** produced `METHOD-MEMO` as a fuller narrative write-up.
4. **17 Dec:** revised the final message to lead with the byte-exact known-reference comparison and Carbon billed-length fidelity, while removing explicit method and state sections from `PROOF-ONE-PAGER`.

## Related evidence

- [Known-reference benchmark](../known-reasoning-2026-12-16/README.md)
- [Carbon scratchpad agreement review](../carbon-agreement-2026-12-15/REPORT.md)
- [Astra / Carbon / Neon fidelity work](../astra-codex-fidelity-2026-12-15/README.md)

## Recheck the artifacts

```sh
pdfinfo PROOF-ONE-PAGER.pdf
shasum -a 256 -c SHA256SUMS
python3 ../../tools/verify_known_reasoning.py
shasum -a 256 -c ../known-reasoning-2026-12-16/SHA256SUMS
```

The public sample remains separate from this evidence bundle. The standalone `latest-local.html` viewer and the packaged `deploy/www` copy are both retained; only vendored `verification/node_modules` is omitted.
