# Reference-holder request

Please answer these two provider questions:

1. Is `reasoning_details[].data` decryptable to contiguous reasoning text, or
   is it opaque provider state?
2. Can an authorized holder retrieve or evaluate the raw same-generation
   plaintext for the response IDs in the attached cases?

The cases and candidate hashes are listed in
`reference-cases/reference-holder-manifest.json`. Please start with the Astra
case because it is smallest and cheapest to validate.

For each case, add only the raw provider transcript as `reference_text`. Do
not trim, normalize, rewrap, repair spelling, or expose the transcript. Run:

```sh
python3 reference_eval.py --case UPDATED_CASE.json --out reference-result.json
```

Return the result JSON only. Please include token IDs and tokenizer names if
they are available.
