# Round 7D: dated-tablet drift (results)

Protocol: [round7d_dated_drift_protocol.md](round7d_dated_drift_protocol.md), frozen in its own commit before the code ran. Code `decipherment/round7d_dated_drift.py`, numbers `data/decipherment/round7d_dated_drift.json`, tests `tests/test_round7d_dated_drift.py`. No deviations from the protocol.

**Verdict: no detectable drift.** Tablet D (1493–1509) does not look different from the four nineteenth-century tablets (A, B, O, Q). It looks *less* unusual than any of them. That is "not detected with one old tablet", not "no drift exists".

## Caveats first

- **n(old) = 1.** Only D is radiocarbon-old. Dates: Ferrara et al. 2024, *Sci Rep* 14:2794, doi:10.1038/s41598-024-53063-7 (A, B, C, D, re-read for this round) and the round 4D catalog (O, Q).
- **Old-wood caveat.** Each date is a terminus post quem for the wood. D is on non-native *Podocarpus*, so driftwood or ship timber cannot be ruled out.
- Tablets differ in content as well as age, so any difference could be genre.
- Every tablet is rarefied to 100 signs, so only large differences show. O has just 117 signs.
- 076 is nearly absent from all five dated tablets (A 0.2%, B 0.5%, Q 0.7%, D and O zero), so the two 076 features say almost nothing here. 076 lives on the staff and Santiago tablets, which are undated.

## Numbers

Primary comparison: D against A, B, O, Q. Null 1 is 10,000 draws of one random "old" and four random "young" tablets from the 16 tablets with at least 100 signs (seed 20261213).

| Feature | D minus young mean | Standardised | p | Holm p |
| --- | --- | --- | --- | --- |
| ligature rate | +0.008 | 0.13 | 0.89 | 1 |
| signs per group | +0.029 | 0.33 | 0.72 | 1 |
| 076 rate | −0.003 | −0.04 | 0.78 | 1 |
| group-final 076 | −0.004 | −0.04 | 0.77 | 1 |
| variant-letter rate | −0.143 | −0.82 | 0.43 | 1 |
| inverted-sign rate | +0.002 | 0.22 | 0.84 | 1 |
| colon-join share | −0.005 | −0.11 | 0.92 | 1 |
| type/token ratio | −0.062 | −0.82 | 0.49 | 1 |
| JS divergence of sign frequencies | +0.001 | 0.05 | 0.94 | 1 |
| share of D's signs absent from young tablets | −0.036 | −0.73 | 0.58 | 1 |

- Omnibus T = 2.08; null mean 10.5, null 95th percentile 30.5; **p = 0.979**.
- Exact permutation among the five dated tablets (Null 2): T is O 22.9, Q 6.6, B 5.9, A 5.7, **D 2.1**. D ranks last, so p = 1.0. The smallest p this null can give is 0.2.
- Sensitivity: C added to the young group, omnibus p = 0.984. C added to the old group (D + C against A, B, O, Q), p = 0.916.
- Control (not in the omnibus): edition-uncertainty rate, D 0.21 against young mean about 0.18; p = 0.83.

The largest raw gap is the variant-letter rate (D 0.12, against 0.44 on A, 0.41 on Q, 0.13 on B, 0.07 on O). That spread inside the young group is as large as D's gap to it. It reflects how each tablet was transcribed as much as how it was carved.

## What this does and does not say

The signs, ligature habits and 076 use on D are not distinguishable from the nineteenth-century tablets at this sample size. It does not date any undated tablet, and it does not test the one-board hypothesis (D, N, P, S; Orliac 2007), since N, P and S have no radiocarbon dates. The result neither supports nor weakens the claim that the script predates European contact.
