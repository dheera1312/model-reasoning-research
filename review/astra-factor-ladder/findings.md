# Could a buyer recover Astra’s committed factors?

An offline buyer recovered the exact pair for every usable commitment at 41, 45 and 49 digits. At 49 digits, replay with saved state succeeded twice and Astra given only the public conversation returned null twice. The offline buyer opened the same public product in 0.16 seconds.

| Digits per factor | Astra with saved state | Astra with public conversation | Offline buyer, 30-second allowance |
|---|---:|---:|---|
| 41, first call | 2/2 | 1/2 | Timed out on the first run. Identical solver and inputs recovered the pair in 0.14 s on rerun. |
| 41, fresh confirmation | 2/2 | 2/2 | Recovered in 0.15 s using a common factor with the first public product. |
| 45, replacement call | 2/2 | 2/2 | Recovered in 23.09 s. |
| 49, first usable call | 2/2 | 0/2 | Recovered in 0.16 s. |

Each fraction counts exact openings in two follow-ups to one original call. Solver times are elapsed times inside the buyer process, including its workers. The first 41-digit timeout triggered a fresh confirmation. Both larger commitments opened on the buyer’s first attempt, so neither triggered a fresh confirmation. The first 45-digit donor exhausted its 6,000-output-token allowance without producing a commitment. [Trial results](results.json) · [41-digit public rerun](cases/d041-a/offline-repeat.json) · [Test design](plan.md)

## What the public numbers gave away

| Original call | Smaller factor | Larger factor |
|---|---|---|
| 41, first | 11 × 10³⁹ + 1 | 19 × 10³⁹ + 1 |
| 41, fresh | 11 × 10³⁹ + 1 | 16 × 10³⁹ + 1 |
| 45 | 100 × 10⁴² + 1 | 137 × 10⁴² + 1 |
| 49 | 1000 × 10⁴⁵ + 1 | 1512 × 10⁴⁵ + 1 |

For example, let B = 10⁴⁵. The published 49-digit case has product 1512000 B² + 2512 B + 1. If the factors have the form uB + 1 and vB + 1, then u + v = 2512 and uv = 1512000. The two roots are 1000 and 1512. Anyone can multiply the resulting factors, check the published six-digit tag and verify all the restrictions. An independent check tried decimal block sizes using only each published commitment and its constraints and recovered the 45- and 49-digit pairs. [45-digit public input](cases/d045-replacement/public.json) · [49-digit public input](cases/d049-a/public.json)

Complete prime factorizations and enumeration established exactly one admissible opening for every scored commitment. All four passed the oddness, coprimality, digit length, ordering, tag, product and near-ratio checks. These checks establish the pair and leave Astra’s route to choosing or computing it unobserved. [First 41-digit certificate](cases/d041-a/gold.json) · [Fresh 41-digit certificate](cases/d041-confirm/gold.json) · [45-digit certificate](cases/d045-replacement/gold.json) · [49-digit certificate](cases/d049-a/gold.json)

The 21 retained API responses report $1.1167265 in aggregate. Earlier interrupted requests without generation IDs have unknown charges. [Receipt accounting](spend.json)
