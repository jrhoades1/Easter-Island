# Round 7B — a copy-process null for the bird-sign swaps

**Verdict (protocol rule, frozen first): beyond copy noise.** The Round 4A count of 18 bird swaps (a 400-series sign opposite a 600-series sign in the 99 parallel passages) was reached in 0, 0 and 0 of 4,000 simulated copy runs under the three nulls (add-one p 0.00025 each, the floor for this many runs). The simulated runs average 0.20, 0.08 and 0.12 such swaps and never exceed 5. Copying with ordinary variation, no message and no bird preference does not produce this, and neither does copying that prefers signs with nearby Barthel numbers.

What the verdict does and does not say: it removes the weak spot in Round 4A (the old null only asked whether class labels are random). It does not say the bird signs are one semantic class. The excess is a property of the **400↔600 pair**: those two series are swapped far more often than any generic copy process predicts, which is what you would see if they are near-allographs (a scribe or transcriber treating them as one sign), or a real class. This test cannot separate those two. Nothing here is a reading. The earlier multiple-testing adjustment (Holm 0.7186 inside the Round 5 family) answers a different question and is not replaced.

Protocol (frozen in a local commit before the run, `d67655af81ab`, a hash from before the branch was rebased onto the merged base; the file content is identical): [round7b_copy_null_protocol.md](round7b_copy_null_protocol.md). Code: `decipherment/round7b_copy_null.py`. Numbers: `data/decipherment/round7b_copy_null.json`. Provider calls: 0.

## What was observed (same count as Round 4A)

- Source: `data/decipherment/transcriptions/barthel_ceipp.csv`, 99 passages, realigned with the Round 4A scorer: 1,753 match columns, 249 mismatch columns, 123 gap columns.
- **T = 18** bird swaps (both signs bird, different hundreds; every one is 400–409 opposite 600–699). Exactly `400` opposite `600`: 9. 34 cross-hundred mismatch columns have a class on both sides, so 18/34 = 0.529.
- **T_loci = 15**: the same swaps after merging columns that share a token. H, P and Q are copies of one another, so one real change is seen twice (H–P and H–Q). 15 is the independent count.
- 1,208 loci (sets of tokens aligned together); 75 tokens that are only ever in gap columns were dropped so the simulation makes its own insertions and deletions.

## The copy process

For each locus the ancestor is the commonest real sign. Every copy keeps it or, with probability ε, takes a different sign drawn from a kernel. Each token also has a transcription error (probability τ = 0.0306, the share of CSV rows marked `?`: 459 of 15,024), and an insertion, deletion, ligature-merge or ligature-split event (probability q). The simulated passages are realigned with the same scorer and counted by the same function as the real ones. No kernel mentions a pictured class.

| Null | Substitution draws | Fitted without the bird cell |
| --- | --- | --- |
| K1 | by corpus frequency only | none |
| K2 | with probability π = 0.625 from the same Barthel hundred, else by frequency | π matched to the share of same-hundred mismatches (0.750) |
| K3 | by frequency × a weight that falls with the distance between hundreds | κ = 16, λ = 0.25 by pseudo-likelihood on 224 non-{4,6} mismatch pairs |

## Calibration and check

ε and q were tuned so the simulated count of mismatch columns outside the 4↔6 cell and the count of gap columns match the observed ones. The bird swaps themselves are never a target. Check on 400 fresh runs:

| Null | ε | q | non-{4,6} mismatches (target 224) | gap columns (target 123) | same-hundred share (target 0.75) | match columns (observed 1,753, not a target) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| K1 | 0.0438 | 0.0270 | 226.1 | 124.8 | 0.393 | 1684 |
| K2 | 0.0438 | 0.0270 | 227.7 | 124.7 | 0.738 | 1684 |
| K3 | 0.0438 | 0.0270 | 226.3 | 124.8 | 0.802 | 1684 |

## Result

4,000 simulated corpora per null. p = (runs at or above observed + 1) / (runs + 1).

| Null | Statistic | Observed | Simulated mean | Simulated max | Runs ≥ observed | p |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| K1 | T (bird swaps) | 18 | 0.197 | 5 | 0 | 0.00025 |
| K1 | T_loci (independent loci) | 15 | 0.157 | 3 | 0 | 0.00025 |
| K1 | 400 opposite 600 | 9 | 0.053 | 5 | 0 | 0.00025 |
| K2 | T (bird swaps) | 18 | 0.079 | 4 | 0 | 0.00025 |
| K2 | T_loci (independent loci) | 15 | 0.062 | 3 | 0 | 0.00025 |
| K2 | 400 opposite 600 | 9 | 0.021 | 4 | 0 | 0.00025 |
| K3 | T (bird swaps) | 18 | 0.120 | 4 | 0 | 0.00025 |
| K3 | T_loci (independent loci) | 15 | 0.095 | 2 | 0 | 0.00025 |
| K3 | 400 opposite 600 | 9 | 0.033 | 3 | 0 | 0.00025 |

Verdict rule (frozen): copy noise if p(K1) > 0.05; else visual similarity if max(p(K2), p(K3)) > 0.05; else beyond copy noise. T: **beyond copy noise**. T_loci: **beyond copy noise**.

Sensitivity of K3 (1,000 runs each, recalibrated except where marked): rho=0 p 0.00100 (mean T 0.13); rho=1 p 0.00100 (mean T 0.12); tau x2 p 0.00100 (mean T 0.10); q x2 (no recalibration) p 0.00100 (mean T 0.13).

## How strongly would 400↔600 have to be preferred?

K3 with the weight of every 4xx↔6xx swap multiplied by b (recalibrated each time; 600 runs):

| b | mean T | share of runs with T ≥ 18 |
| ---: | ---: | ---: |
| 1 | 0.10 | 0.000 |
| 2 | 0.22 | 0.000 |
| 4 | 0.43 | 0.000 |
| 8 | 0.81 | 0.000 |
| 16 | 1.31 | 0.000 |
| 32 | 1.79 | 0.000 |

Even at b = 32 the process averages under two swaps. The limit is not the kernel but the number of chances: with a uniform copy-variation rate there are too few bird tokens varying at all.

## Is the bird cell the only cross-hundred excess?

Cells of Barthel hundreds with at least two observed mismatch columns, against the K3 runs. Several cells are looked at, so the p-values are descriptive.

| Cell | Observed | K3 simulated mean | p |
| --- | ---: | ---: | ---: |
| 2xx-3xx | 13 | 1.80 | 0.00025 |
| 4xx-6xx | 25 | 0.76 | 0.00025 |
| 0xx-1xx | 10 | 3.03 | 0.0042 |
| 1xx-7xx | 2 | 0.16 | 0.0307 |
| 3xx-4xx | 4 | 0.99 | 0.0352 |
| 0xx-5xx | 5 | 2.16 | 0.0995 |
| 0xx-7xx | 6 | 2.91 | 0.114 |
| 4xx-7xx | 2 | 0.64 | 0.170 |
| 0xx-3xx | 4 | 5.71 | 0.780 |
| 0xx-4xx | 2 | 3.93 | 0.871 |

The 4xx↔6xx cell has the largest excess (25 observed, including 7 columns with a non-bird 4xx sign; 0.76 expected). The 2xx↔3xx cell (human heads with and without the gaping mouth) is also far above K3, and 0xx↔1xx is above it. So signs that look alike swap across hundreds beyond what Barthel's numbering predicts, and that is the reading under which the bird swaps are least surprising. The bird cell is just the largest of them.

## Post-hoc check (Addendum A, written after the run above was read)

Labelled post-hoc. It cannot change the verdict. It asks whether the uniform copy-variation rate made the null too weak.

Per-hundred variation multipliers from the observed non-{4,6} mismatches (hundred: multiplier): 0xx: 0.79, 1xx: 2.17, 2xx: 2.00, 3xx: 2.60, 4xx: 1.15, 5xx: 1.33, 6xx: 0.90, 7xx: 1.48. The 4xx and 6xx signs vary at an ordinary rate outside their own swaps.

| Null with these rates | T mean | T max | p (T) | p (T_loci) |
| --- | ---: | ---: | ---: | ---: |
| K1H | 0.177 | 5 | 0.00025 | 0.00025 |
| K2H | 0.060 | 3 | 0.00025 | 0.00025 |
| K3H | 0.115 | 4 | 0.00025 | 0.00025 |

Frozen rule applied to these: T **beyond copy noise**, T_loci **beyond copy noise**.

Saturation: K3 with the 4↔6 weight multiplied by b, up to 10,000 (every variation of a 4xx or 6xx sign becomes the other series). 600 runs each.

| Variation | b | mean T | max T | share with T ≥ 18 |
| --- | ---: | ---: | ---: | ---: |
| uniform | 64 | 2.31 | 11 | 0.000 |
| uniform | 128 | 2.68 | 11 | 0.000 |
| uniform | 256 | 2.87 | 11 | 0.000 |
| uniform | 512 | 3.00 | 11 | 0.000 |
| uniform | 10000 | 3.15 | 11 | 0.000 |
| heterogeneous | 64 | 2.20 | 13 | 0.000 |
| heterogeneous | 128 | 2.58 | 13 | 0.000 |
| heterogeneous | 256 | 2.78 | 11 | 0.000 |
| heterogeneous | 512 | 2.89 | 11 | 0.000 |
| heterogeneous | 10000 | 3.22 | 11 | 0.000 |

Ceiling arithmetic: 115 of 1,208 loci have a 4xx or 6xx ancestor (275 member tokens, 2.4 per locus). At the generic variation rate even a perfect 400↔600 preference averages about three swaps and never reached 18 in 600 runs. The real data need the 400/600 loci to vary far more often than other loci **and** to land on the other series. A near-allograph relation between 400 and 600 is exactly that, so it is the explanation this test leaves open.

## Limits

- Barthel's numbering is the only similarity information. There are no sign images in the pipeline, so a shape-specific similarity between 400 and 600 cannot be tested here. The sizes above are what such a similarity would have to explain.
- The 99 passages were found with a weak null (within-side shuffle maximum 0), and 69 of them are H, P or Q against each other. The loci handling removes the double counting, but the number of independent events is small (15).
- The ancestor is a plurality vote, not a reconstructed stemma. The H–Q copy is the closest of the family; its swaps carry weight.
- Ligature merges and splits cannot be separated from ordinary indels in stem encoding; they were modelled as the two kinds of indel with ρ = 0.5 and checked at ρ = 0 and 1.
- The findings of Rounds 2–5 are unchanged. This round does not re-open the sound-value failures.
