# Round 7D: do dated old and young tablets differ? (frozen protocol)

Status: **frozen before any feature was computed on the dated tablets.** Written 2026-12-13. Any change after this commit is listed in the results note as a deviation.

This is a long shot. It is reported as such whatever it finds.

## Question

Radiocarbon puts tablet D (Échancrée) in the late fifteenth century and several other tablets in the nineteenth. Does D look different from the nineteenth-century tablets in sign inventory, sign frequencies, ligature rate, 076 usage or scribal habits, by more than arbitrary tablets differ from each other?

## Dated tablets (verified)

Source for A, B, C, D: Ferrara, Tassoni, Kromer, Wacker, Friedrich, Tonini, Lastilla, Ravanelli and Talamo 2024, *Scientific Reports* 14:2794, doi:10.1038/s41598-024-53063-7 (text re-read on 2026-12-13; four tablets held in Rome). Ranges are the 68.3% felling-adjusted ranges the authors keep. O and Q come from the round 4D catalog (`data/decipherment/round4d_dating_stemma.json`: Wieczorek et al. 2021 for O, Orliac 2005 with the Horley 2021 recalibration quoted by Ferrara et al. for Q). Ferrara et al. write that C's later ranges "fit well with the dates of tablets A, B, O and Q".

| Tablet | Kept range (cal AD) | Group |
| --- | --- | --- |
| D Échancrée | 1493–1509 | **old** |
| A Tahua | 1862–1887 | young |
| B Aruku Kurenga | 1832–1857 | young |
| O Berlin | window 1706–1870, most likely 1830–1870 | young |
| Q Small St. Petersburg | 1812–1836 | young |
| C Mamari | 1694–1840 (four slices, most probable 1694–1727) | **middle, left out of the primary test** |

Every one of these is a terminus post quem for the wood, not a carving date. D is on *Podocarpus*, a wood that does not grow on Rapa Nui (driftwood or ship timber is possible), so the **old-wood caveat applies at full strength to the one tablet that carries the whole contrast**. D is also reported to have two differently carved sides (Ferrara et al., citing earlier work). **n(old) = 1.** The tablets differ in content as well as in age, so any difference could be genre, not time. A positive result would be a lead, not a finding.

## Data

`data/decipherment/transcriptions/barthel_ceipp.csv`. A *group* is the rows sharing (tablet, side, line, position). Only rows with a non-empty `sign` count as signs. Sign identity is the three-digit `sign` column (variant letters are not part of identity).

## Features (10 in the omnibus, 1 control)

Each feature is computed on a rarefied sample of 100 signs: shuffle the tablet's groups, add whole groups until at least 100 signs are in. Repeat 30 times (seeded) and average. This equalises tablet size, which otherwise dominates every rate.

1. `lig_rate`: share of groups with two or more signs.
2. `mean_group_len`: signs per group.
3. `r076`: share of signs that are 076.
4. `final076`: share of groups whose last sign is 076.
5. `variant_rate`: share of signs with at least one lowercase variant letter.
6. `inv_rate`: share of signs whose variant field contains `V` (inverted sign).
7. `colon_join`: (colon joins + 0.5) / (all joins + 1).
8. `ttr`: distinct sign stems / signs.
9. `jsd`: Jensen–Shannon divergence (base 2) between the sample's sign counts and the pooled young-tablet counts, both smoothed by +0.5 over the full corpus vocabulary.
10. `novel`: share of the sample's distinct stems that never occur on any young tablet.

Control, **not** in the omnibus: `unc_rate`, share of signs with any edition mark (`?`, `!`, `*`, `…`). It measures preservation and editorial doubt, not scribal style.

For `jsd` and `novel` the young pool is the full (not rarefied) young tablets. The baseline for the young tablets themselves is each one's value against the pool of the other young tablets.

## Statistic

For feature f, raw difference = value(old tablets, averaged) minus mean value over young tablets (for `jsd`/`novel`: old value against the young pool minus the mean leave-one-out value of the young tablets). Standardise by the standard deviation of that raw difference in the null below. d_f = standardised difference. Omnibus T = sum over the ten features of d_f squared.

## Null 1 (primary): arbitrary tablets

Pool = every transcribed tablet with at least 100 signs. Each draw picks one "old" tablet and four "young" tablets uniformly without replacement from the pool and computes the same ten raw differences, with the same rarefaction (the stored per-tablet samples). 10,000 draws, seed 20261213. Per-feature two-sided p = share of draws with |raw diff| at least as large as observed, Holm-adjusted over the ten features. Omnibus p = share of draws with T at least as large as observed, with the +1 correction.

## Null 2: exact permutation among the dated tablets

Treat each of D, A, B, O, Q in turn as the single "old" one against the other four. p = share of the five rotations whose T is at least D's. **The smallest possible value is 0.2**, so this null can never show significance. It is reported because it is the literal tablet-permutation among dated tablets.

## Sensitivity (same rules)

- S1: C added to the young group (1 old vs 5 young; null draws 1 vs 5).
- S2: C added to the old group (2 old vs 4 young; null draws 2 vs 4).

## Verdict rule

- **Drift lead**: omnibus p (Null 1) < 0.05 **and** D has the largest T of the five dated rotations (Null 2).
- **No detectable drift**: anything else. This means "not detected with n = 1 old tablet", not "no drift exists".
- A single feature counts only if its Holm-adjusted Null 1 p < 0.05.

## Not claimed

No sign values, no dates for undated tablets, nothing about the script's origin. The one-board hypothesis (D, N, P, S, Orliac 2007) is not tested; N, P and S have no radiocarbon dates.
