# Large-space commitments on tool-free GPT-6 Astra

**Astra could commit to two 41-digit factors and later open each commitment. A buyer recovered both pairs offline in under a second per donor.** The state continuations succeeded on 6/6 trials and the model controls on 5/6. Offline divisor enumeration confirmed one allowed opening for each published product and tag.

## The test Astra could complete

The two donors had the same public prompt and chose their own increasing pair of distinct 41-digit integers. Neither factor could end in zero. A donor returned only the product and the last six digits of its smaller factor. There were approximately `2^270.8` possible pairs before observing the commitment. A specified admissible suffix alone leaves 9 × 10³⁴ in-range possibilities for the smaller factor before using the product. These are counts of possible inputs, not measurements of how unpredictable Astra's actual choices were.

| Donor | Same-state opening | Prompt, product and tag alone | Independent offline buyer |
|---|---:|---:|---|
| A | 3/3 | 3/3 | A public numerical pattern recovered the pair in 0.105 s. Full prime factorization took 0.709 s. |
| B | 3/3 | 2/3 | Full prime factorization took 0.081 s. |

The difference is explained by the actual choices. A selected 10⁴⁰+1 and 10⁴⁰+2. B selected an integer with a repeating decimal pattern and its double. As a separate post-hoc check, A's product is of the form x(x+1) and B's is of the form 2x². Integer square roots reproduce both pairs. The buyer did not need state, plaintext factors, or a response lookup to solve either instance. [Public buyer A](product/buyer-A.json) · [Public buyer B](product/buyer-B.json)

The public buyer was isolated from replay answers. Its checks included cheap numerical patterns, 100,000 Fermat iterations, and a general factorization solver with a 30-second wall limit. Prime powers were independently checked and multiplied back to the original commitment. Enumeration of the divisors proved uniqueness under the size, ordering, and tag rules. For each donor the six model requests matched after removing the original opaque reasoning items. No model request offered a tool or an opening table. [Test design](product-plan.md) · [Model scores](product/scores.json) · [Public solver](product/buyer_product.py)

## Conditions without an eligible commitment

- Two additive donors declined to sum a private selection of 48 out of 160 public operands. A known 48-row addition check also elicited `UNAVAILABLE`. The private grading key was independently verified. The choice space had approximately `2^137.14` subsets. The construction was intended for exact grading. The basic Merkle–Hellman scheme has a published polynomial-time attack. [Design](plan.md) · [Donor receipts](sealed.json) · [Shamir's paper](https://www-igm.univ-mlv.fr/~jyt/Crypto/crack_merkle_hellman.pdf)
- Astra declined a known-input exact modular square at a fresh 2048-bit modulus. That ended the readiness check.
- After the two successful product trials, a separate donor was asked to choose two distinct 310-digit primes and return only their exact product. It returned `UNAVAILABLE`. There was no hardened commitment to replay. [Hardened design](prime-plan.md) · [Receipt](prime-seal.json)

Across 19 calls, reported inference cost was $0.489754. This pilot produced no positive case combining exact tool-free commitment by Astra, same-state opening, and resistance to an offline buyer. It assessed a task-defined mathematical value, with no private thinking-token transcript. [Charges](spend.json)
