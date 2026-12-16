# Reference holder instructions

1. Receive one JSON file from `identity_kit.py make-case`. It contains the candidate transcript and cryptographic binding but no reference transcript.
2. Confirm that its `response_id`, `request_sha256`, and `block_sha256` identify the same generation you are authorized to release or inspect.
3. Add exactly one field:

```json
"reference_text": "THE_AUTHORIZED_RAW_PLAINTEXT_TRANSCRIPT"
```

4. Do not normalize, trim, rewrap, reflow, repair spelling, strip whitespace, or convert newlines. Use the provider’s raw returned string.
5. Run:

```sh
python3 reference_eval.py --case UPDATED_CASE.json --out reference-result.json
```

6. Return `reference-result.json` only. It reports hashes and metrics, not the transcript. Optionally return the updated case privately if the holder is trusted with the reference.
7. If token IDs are available, add `reference.token_ids` and `candidate.token_ids`. Token-ID equality is stronger than word equality, but raw UTF-8 byte equality remains the only byte-identity claim.

