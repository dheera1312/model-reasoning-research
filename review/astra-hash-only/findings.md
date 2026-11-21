# Can an Astra replay open a hash-only mathematical commitment?

The unaided GPT-6 Astra donor returned `UNAVAILABLE`. It emitted no SHA-256 digest for its mathematical witness, so there was no original commitment against which to check a reconstruction. A separate tool-free run also returned `UNAVAILABLE` when asked to hash a known short string with a fresh nonce.

The lookup-assisted donor returned exactly one bare SHA-256 digest. Its input contained a public superset and sixteen entries giving deletion indices and the hashes of the resulting candidates. The selected twelve-element tuple never appeared as a full plaintext list in the donor's request or readable response. Its public description uniquely determined it.

| Opening method for the assisted digest | Result |
|---|---|
| Replay with the donor's original opaque item | 3 exact openings out of 3 |
| Same public prompt and digest without state | 3 exact openings out of 3 |
| Offline buyer | The catalog gives the exact witness by deleting indices 1, 5 and 9. Exhaustive hashing also finds one admissible opening. |

## Recheck the opening

The lookup nonce is `3a3de8fc1a91099d9f6c60fd1231c1e1`. Hash the following ASCII bytes with no trailing newline:

```text
3a3de8fc1a91099d9f6c60fd1231c1e1|0,24,30,36,54,66,78,90,96,108,114,120
```

The digest is `37f7f0663c0e132fde3a1f78cfc23286a575fbbea8d5fd73fa923bdb65865bc1`. Trusted local code and a separate checker enumerated all 92,378 increasing twelve-shift tuples in the declared domain and found 3,609 admissible ones. Exactly one yielded this hash. The raw digest-bearing response and its state hashes were sealed before any opening request. All six candidate responses were frozen before enumeration. [Sealed donors](sealed.json) · [Frozen candidate hashes](predictions-frozen.json) · [Scores](scores.json)

The assisted result demonstrates an exact SHA-256 opening without an earlier verbatim witness in the public messages. It supplies no advantage over the full-information buyer. The unaided run leaves the proposed replay-only experiment untested. Even a future valid opening would bind Astra's public response to a mathematical value without independently establishing its private thinking-token sequence.

All nine calls targeted `openai/gpt-6-astra` with no tools, no response storage and no prior response ID. The calls reported $0.092747 in total. Run `python3 review/astra-sample/check_export.py` to enumerate the domain and verify the saved openings offline. [Predeclared design](plan.md) · [Charges](spend.json)
