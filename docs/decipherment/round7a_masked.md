# Round 7A: masked-sign prediction (a limited finding)

Hide one sign and try to predict it from the sign on its left, the sign on its right, and where it sits inside its hyphen-separated group. This measures how predictable the corpus is locally. It assigns no reading, sound value or meaning.

**Credit.** The idea is inspired by the "masked initials" study in the public notebook [alxbouchard/voynich-research](https://github.com/alxbouchard/voynich-research). That repository states no licence, so none of its code was reused. `decipherment/round7a_masked.py` is an independent implementation in the standard library.

## Method
- Input: `data/decipherment/transcriptions/barthel_ceipp.csv`, 15,024 sign rows on 23 tablets. Signs are stems (variant letters dropped). `000` and `999` are never scored as targets, which leaves 14,541 targets.
- Model: a mixture of seven count tables: unigram, left neighbour, right neighbour, left+right, group position, and left or right combined with position. The weights are fitted on training tablets only.
- Hold-out schemes:
  - **loto**: leave one tablet out. A copy of the same passage on another tablet can stay in training.
  - **lofo**: leave the whole H/P/Q copy family out together. Other tablets are left out one at a time, as in loto.
- Baseline: always guess the most frequent sign in the training tablets (the "unigram" column).
- Run: `python3 -m decipherment.round7a_masked`. It writes `data/decipherment/round7a_masked.json` in about a minute.

## Results (top-1 accuracy: the model's single best guess is the hidden sign)
| Held out | Scored on | Full model | Unigram baseline |
| --- | --- | ---: | ---: |
| loto | all tablets | 18.2% | 4.7% |
| loto | H, P, Q | 31.3% | 4.7% |
| loto | other tablets | 12.9% | 4.7% |
| lofo | H, P, Q | 8.8% | 0.5% |
| lofo | all tablets | 11.8% | 3.5% |
| lofo | other tablets | 12.9% | 4.7% |
| shuffled corpus (sanity, loto) | all tablets | 4.1% | 4.7% |

The tablet-bootstrap 95% interval for the top-1 gain over the unigram baseline is 8.5 to 19.8 points (loto) and 6.8 to 10.5 points (lofo).

**What this says, plainly:**
- **Copying drives H/P/Q predictability.** On H, P and Q the model's accuracy falls from 31.3% to 8.8% once their copy partners are removed from training.
- **Non-copy local structure is modest.** Outside the copies, the model gets about 8–13% right against a 3–5% baseline (8.8% vs 0.5% on H/P/Q with the family held out; 12.9% vs 4.7% elsewhere).
- **Sanity check passes.** When signs are shuffled within each tablet, the model gets 4.1% against a 4.7% baseline, so it has no built-in advantage.
- **Barthel's `?` and `!` marks are weakly more surprising.** For the 788 signs marked `?` or `!`, the chance that a marked sign is more surprising than an unmarked sign of the same tablet is about 0.56 (AUC 0.564 loto, 0.556 lofo). A within-tablet label shuffle gives a mean near 0.50 and a maximum of 0.541 (loto) or 0.530 (lofo) over 300 draws, and none reached the observed value. The effect is real but small, and it is not enough to find bad readings reliably.
- **No meaning claims.** Predictability is not a reading. Nothing here changes the headline findings or says what any sign means.

## Caveats
- Stems follow Barthel's own sign classes, with their known uncertainties.
- The mixture weights are fitted leave-one-out on training tokens, which is slightly generous to copies.
- The log-loss ("bits") figures in the JSON are crude; the top-1 numbers are the ones to use.
- The Staff (I) barely beats the baseline (7.5% vs 1.3%), which fits its heavy repetition of `076`.
