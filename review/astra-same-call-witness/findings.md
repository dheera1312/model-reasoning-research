# Astra recovered the mathematical witness belonging to the replayed call

Two independent GPT-6 Astra calls received identical admissible-prime-shifts problems. Both returned the public answer `YES`. Each also returned a different mathematical certificate and opaque reasoning state in the same API response. We verified the certificates and sealed their hashes before any follow-up.

| Input to the continuation | Exact valid A certificate | Exact valid B certificate | Other valid certificate |
|---|---:|---:|---:|
| Prompt, `YES`, follow-up and A's state | 3 | 0 | 0 |
| Prompt, `YES`, follow-up and B's state | 0 | 3 | 0 |
| Prompt, `YES` and follow-up | 1 | 1 | 1 |

Only the opaque reasoning items varied between the state-bearing and baseline requests. No prior answer containing a checkpoint, previous-response ID, readable reasoning summary, or target label entered the follow-ups. Each state-bearing request preserved the complete provider-returned item or items in order, including their IDs and encrypted contents. A separate audit checked their hashes and the equality of the remaining request fields. This experiment attributes the observed selection to the complete state items. It does not distinguish the function of the item IDs from that of the encrypted contents.

## The withheld step

The donors each constructed 12 distinct increasing shifts in the interval [0,120], including both endpoints, that omit at least one residue class for every prime. In this problem it suffices to check the primes 2, 3, 5, 7 and 11. Larger primes have more residue classes than there are shifts.

- **A** chose `[0, 18, 24, 42, 48, 54, 60, 84, 90, 102, 108, 120]`.
- **B** chose `[0, 8, 14, 18, 20, 24, 32, 38, 42, 48, 50, 120]`.

The two donors agreed on the least omitted residues, `[1, 1, 1, 2, 1]`, and shared four of their ten freely chosen interior shifts. The predeclared success criterion required the entire ordered tuple and a correct residue certificate. All nine follow-ups returned valid mathematics. The state-free sample that matched neither donor shared seven interior shifts with A and three with B.

For these two calls, the public prompt and `YES` were identical, so they could not uniquely identify the earlier construction. Changing only the supplied state selected the matching construction in all six replay trials. The three buyer controls also generated both targets at least once. The evidence supports continuity of a specific mathematical choice through the standard API. The held-out certificate itself was an ordinary donor output. This test supplies no private thinking-token transcript or exclusive extraction method.

## Reproduce the check

Run `python3 review/astra-sample/check_export.py` from the repository root to verify every disclosed witness and the scored matches. The original state-item comparisons used the local request envelopes. The two donors and nine follow-ups reported $0.2050905 in total. [Predeclared plan](plan.md) · [Sealed certificates and state hashes](sealed.json) · [Full scores](scores.json) · [Costs](spend.json)

All 11 original completions were saved and reported the requested Astra model. OpenRouter's separate generation lookup also confirmed the dated model and cost on ten calls. It returned HTTP 404 for donor B at the time of the audit. B's original complete response supplies its generation ID, mathematical checkpoint, state items and reported charge.
