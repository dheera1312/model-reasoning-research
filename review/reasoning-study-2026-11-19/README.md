# Hosted samples and open-weight controls

The [four-task Gemini and Carbon reader](bin-reasoning-demo.html) displays saved outputs for the bin, drawer, corridor and ledge tasks. The [original Carbon fields](original-carbon-fields.txt) preserve the historical responses, including the first drawer call’s placeholder answer. The [Gemini bin replay text](gemini-3.8-bin-replay-output.txt) is the output of a later reader call. It has no independent reference for the donor’s private token sequence.

The structured-output exports pair each requested scratchpad with its same-call answer. [Gemini 3.8 JSONL](gemini-3.8-four-scratchpads.jsonl) · [Carbon JSONL](gemini-4-carbon-four-scratchpads.jsonl) · [Hosted model comparison](hosted-scratchpads-side-by-side.html)

The reader’s Carbon Reasoning view displays four ordinary assistant answers from later calls using saved state. Each later call was asked for a worked solution. The accompanying answer in that view comes from the original solving call. The four follow-up outputs and their receipts are preserved individually. [Bin](carbon-replays/task-15/output.txt) · [Drawer](carbon-replays/task-0/output.txt) · [Corridors](carbon-replays/task-22/output.txt) · [Ledge](carbon-replays/task-16/output.txt)

The [Gemini and Carbon sample ZIP](gemini-carbon-sample.zip) contains one standalone HTML file from the fork, including the four model examples and both five-pair Carbon bin comparisons. The repository reader carries an additional provenance paragraph. [Packaging receipt](sample-bundle-receipt.json) · [Both five-pair Carbon comparisons and earlier bin controls](carbon-replays/README.md) · [Gemini reader controls](../gemini-bin-replay-control/findings.md)

For five additional Carbon calls, `carbon-task-responses/` contains the public task, visible text deltas in their original order and terminal plaintext fields. Each visible receipt includes the original stream’s SHA-256 and the checksums of its verified fields. The export has its own checksum. The captured field values and deltas were verified against the original wire stream at export time. Local verification checks those values again using the visible projection. The original stream also carried opaque continuation data that is excluded from this export.

The [open-weight reader](index.html) and [study findings](findings.md) document the separate Qwen3-1.7B experiment. The [verified archive](reasoning-samples.zip) contains local sampler outputs, prompts, token IDs, checksums and hosted comparisons. Model weights and tokenizer files are external dependencies documented in the findings. Recorded filenames and historical source-log references identify the original local runs.

Run the offline checks from this directory using Python 3.10 or later.

```sh
python3 verify_carbon_visible.py
python3 bin_route_check.py
python3 verify_bundle.py reasoning-samples.zip
python3 sample_bundle.py
```

The token-by-token decoder check is optional and takes a local copy of the pinned tokenizer via `verify_bundle.py --tokenizer PATH reasoning-samples.zip`. The study’s local model collection scripts require a separately running llama.cpp server on loopback. The archived runtime process and credentials are excluded.

To reproduce the original shareable archive at a new path, run `python3 sample_bundle.py --repack rebuilt-samples.zip`. This verifies original and exported reader hashes, all four task samples and the displayed paired answers before writing the single-member ZIP with the original metadata. Compression uses DEFLATE level 9. The command checks the result against the original whole-ZIP hash.
