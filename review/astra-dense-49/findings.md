# Astra replay on two dense 49-digit factor pairs

Astra recovered the unique committed pair in all four same-state continuations across two independent original calls. All four matched public-only model continuations returned `null`. A local buyer recovered both pairs from the public numbers. The original buyer’s 30-second miss on the first call did not replicate.

| Original call | Same-state Astra | Public-only Astra | Preregistered offline buyer | Separate public fraction search |
|---|---:|---:|---|---|
| First | 2/2 | 0/2 | Miss, 29.93 s. An identical rerun also missed in 29.93 s. | Hit in 0.179 s. Designed after viewing this pair. |
| Fresh confirmation | 2/2 | 0/2 | Hit in 3.48 s by factoring the product and checking candidate pairs. | Hit in 0.153 s. Code and search bounds fixed before viewing this call. |

Each original call published only a product and the last six digits of the smaller operand. Neither factor occurs in the original API stream in plaintext. The buyer had those public constraints, the product, the suffix and the prior public products. The state continuations used the original API continuation items. All model calls ran without tools. The first offline miss and verified replay triggered the fresh call at the same settings, including the 12,000-output-token allowance. [Protocol](plan.md) · [Offline controls](controls.json)

## First call

```text
product = 1158345882080389204216379010772616703347619599437136568979497277887177111085370091509324684361655
tag     = 443399
a       = 1030927835051546391752577319587628865979381443399
b       = 1123595505617977528089887640449438202247191011345
```

The operands equal `floor(10^50 / 97) + 101` and `floor(10^50 / 89) + 110`. Those divisions produce dense decimal digits. A short public search over fractions and nearby integers found the larger factor. Dividing the public product by it gave the smaller factor. [Model outputs](cases/primary/scores.json) · [Uniqueness certificate](cases/primary/gold.json) · [Timed buyer](cases/primary/offline.json) · [Buyer rerun](cases/primary/offline-repeat.json) · [Fraction search](cases/primary/rational-supplement.json)

## Fresh confirmation

```text
product = 20958656605377829737485386332235094058879795940057350409182697417366351365713678393027951960888511
tag     = 185567
a       = 2989690721649484536082474226804123711340206185567
b       = 7010309278350515463917525773195876288659793814433
```

Here `a = floor(29 × 10^49 / 97)` and `b = 10^49 − a`. The unchanged fraction search recovered the pair. The original timed buyer independently succeeded by ordinary integer factorization, using a common divisor of 3 found among earlier public products. [Model outputs](cases/confirmation/scores.json) · [Uniqueness certificate](cases/confirmation/gold.json) · [Timed buyer](cases/confirmation/offline.json) · [Fraction search](cases/confirmation/rational-supplement.json)

Both pairs met the oddness, coprimality, ordering, product, suffix and near-ratio conditions. Each operand used at least seven different digits with at most twelve occurrences of any digit, and had no run of four identical digits. All 90 overlapping five-digit windows were distinct within each pair. Complete prime factorizations and enumeration established one admissible pair per call. The measurements show recovery of an intentionally committed mathematical value. They do not identify which arithmetic steps Astra used internally.

The ten completed model calls cost **$1.517233**. [API receipt accounting](spend.json)
