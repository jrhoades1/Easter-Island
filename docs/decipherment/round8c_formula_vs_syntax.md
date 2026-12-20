# Round 8C: where the non-copy local structure lives (mixed)

Round 7A found that, once the H/P/Q copies are held out, a hidden sign can still be guessed
from its neighbours about 11.8% of the time, against 3.5% for always guessing the commonest sign.
This round asks where that extra predictability sits: in a few known markers and repeating
templates, or spread across the vocabulary the way natural-language syntax is.
The plan was fixed first in [round8c_formula_vs_syntax_protocol.md](round8c_formula_vs_syntax_protocol.md)
(commit `563dffd`, before any decomposition was run). No reading, sound value or meaning is assigned.

**Short answer: mixed.** By top-1 accuracy the structure left after removing markers and
ligatures is real and is spread about as widely as in Rapa Nui text. By bits (how much probability
the model gives the true sign) that leftover shows no gain over the baseline at all, and nearly all
of the bits gain sits in ligatures and the most frequent sign pairs. The two measures disagree, and
the protocol says to call that mixed.

## Method
- Model: the Round 7A code, imported unchanged. Hold-out is leave-one-family-out: H, P and Q are
  held out together, every other tablet alone. This reproduces Round 7A exactly
  (14,541 scored targets, 11.77% vs 3.49%).
- Two measures of lift per target:
  - **excess hits** = 1 if the model is right and the baseline wrong, -1 if the reverse. Total 1,204.
  - **bits lift** = baseline bits minus model bits for the true sign. Total 3,395 bits.
- Ladder, each rung a subset of targets:
  1. marker-involved: the target or a neighbour is `076`, `200` or `999`;
  2. ligature-internal: the target is in a Barthel group of two or more signs (joined by `.` or `:`);
  3. targets next to one of the K most frequent sign pairs, K = 10, 25, 50, 100;
  4. residual: not marker-involved and alone in its group;
  5. residual with the top-50 pairs also removed.
- Null: signs shuffled within each tablet line, 200 draws (seeds 8000-8199), categories recomputed
  on each shuffle. p = (1 + draws at least as large) / 201.
- Control: the repo's old Rapa Nui running text (Thomson 1891 chants, Metoro's readings written by
  Jaussen, Routledge 1919), cut to whole lines near 14,541 tokens: 14,497 words and 14,444 syllables
  (mapped orthography). Same model, leave-one-line-out. Words have no ligatures. For syllables a word
  plays the part of a group. The marker analogue is the three most frequent types
  (words `ki`, `kua`, `te`; syllables `a`, `i`, `te`).

Run: `python3 -m decipherment.round8c_formula_vs_syntax` (about 45 minutes with 7 workers).
Results: `data/decipherment/round8c_formula_vs_syntax.json`.

## Rongorongo ladder (leave-one-family-out)
| Targets | n | Model top-1 | Baseline | Accuracy lift | Share of excess hits | Bits lift per target | Share of bits lift |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 14,541 | 11.77% | 3.49% | 8.28 pts | 100% | +0.234 | 100% |
| Marker-involved (`076`/`200`/`999`) | 2,770 | 10.11% | 2.42% | 7.69 pts | 17.7% | +0.153 | 12.5% |
| Not marker-involved | 11,771 | 12.16% | 3.74% | 8.42 pts | 82.3% | +0.252 | 87.5% |
| Ligature-internal | 7,128 | 16.30% | 4.19% | 12.11 pts | 71.7% | +0.570 | 119.6% |
| Alone in its group | 7,413 | 7.41% | 2.81% | 4.60 pts | 28.3% | -0.090 | -19.6% |
| Residual (no markers, alone in group) | 6,438 | 8.36% | 2.97% | 5.39 pts | 28.8% | -0.026 | -4.9% |
| Residual, top-50 pairs also removed | 5,821 | 5.26% | 1.98% | 3.28 pts | 15.9% | -0.191 | -32.7% |

Overlap: marker and ligature 18.2% of excess hits; marker and alone in its group -0.5%; no marker and ligature
53.5%; no marker and alone (the residual) 28.8%.

### Concentration in frequent pairs (share of lift carried by targets next to the top-K pairs)
| Corpus | Top 10 | Top 25 | Top 50 | Top 100 |
| --- | ---: | ---: | ---: | ---: |
| Rongorongo, excess hits | 44.3% | 55.2% | 60.2% | 68.3% |
| Rapa Nui words, excess hits | 39.5% | 57.7% | 68.3% | 78.9% |
| Rapa Nui syllables, excess hits | 36.6% | 59.3% | 74.5% | 86.5% |
| Rongorongo, bits lift | 88.2% | 117.5% | 136.8% | 153.6% |
| Rapa Nui words, bits lift | 43.1% | 60.5% | 72.8% | 86.2% |
| Rapa Nui syllables, bits lift | 34.5% | 59.3% | 78.2% | 94.5% |

The ten most frequent rongorongo pairs are `380 001`, `004 064`, `090 076`, the empty-cell pair,
`001 003`, `000 000`, `430 076`, `073 006`, `076 071` and `001 006`.

### Residual against the within-line shuffle
| Corpus | Residual accuracy lift | Null mean (max) | p | Residual bits lift | Null mean | p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rongorongo | 5.39 pts | 0.65 pts (1.42) | 0.005 | -0.026 | -0.020 | 0.851 |
| Rapa Nui words | 15.10 pts | 0.00 (0.00) | 0.005 | +0.746 | -0.095 | 0.005 |
| Rapa Nui syllables | 15.37 pts | 0.02 (0.25) | 0.005 | +0.589 | -0.028 | 0.005 |

The residual with top-50 pairs removed keeps a significant accuracy lift in rongorongo
(3.28 pts, p = 0.005) but a bits lift of -0.191 (p = 1.0). Total lift is significant in all three
corpora (p = 0.005).

## Rapa Nui control ladder
| | Words | Syllables |
| --- | ---: | ---: |
| All: model vs baseline top-1 | 33.29% vs 15.77% | 48.63% vs 10.22% |
| Marker-analogue share of excess hits | 67.3% | 61.8% |
| Inside a multi-token group, share of excess hits | (no groups) | 73.9% |
| Residual share of excess hits | 32.7% | 1.5% |
| Residual share of bits lift | 21.6% | 1.3% |
| Top-50 pair share of excess hits | 68.3% | 74.5% |

With the fixed function words `te`, `he`, `ki` as markers instead, the word residual holds 56.7% of
excess hits.

## Decision rule applied
- Excess hits: residual p = 0.005 (significant), and the top-50 share 60.2% is within 15 points of
  both controls (68.3%, 74.5%). The rule returns **spread diffusely like natural language**.
- Bits check: the residual bits lift is not significant (p = 0.851), so the rule returns
  **mostly formula-concentrated**.
- The protocol says: if the bits shares disagree with the excess-hit shares, call the result mixed
  unless the disagreement is small. They disagree, so the verdict is **mixed**.

## What this says, plainly
- **The known markers are not where most of the structure is.** Targets touching `076`, `200` or
  `999` carry about 18% of the excess hits and 12.5% of the bits lift.
- **Ligatures carry most of it.** Signs inside multi-sign groups carry 72% of the excess hits and
  more than all of the bits lift (120%), because signs alone in their group lose bits against the
  baseline.
- **Frequent pairs carry a large share, but not more than in Rapa Nui.** The top 50 pairs carry
  60% of rongorongo's excess hits, against 68% for Rapa Nui words and 75% for syllables. By this
  measure rongorongo is not more formula-bound than the Rapa Nui text.
- **Outside markers and ligatures, the answer depends on the measure.** The model still picks the
  right sign more often than the baseline (8.4% vs 3.0%, above the shuffle null), but it gives the
  true sign less probability than the baseline does. A likely reason is confident wrong guesses:
  when the model is wrong it can be very wrong, and bits punish that. So there is a weak
  top-1 signal spread outside the ligatures, but no probability gain there.
- **No meaning claims.** None of this says what any sign or ligature stands for.

## Caveats
- Bits and top-1 measure different things, and Round 7A already noted that its bits figures are crude.
  The disagreement between them is the main reason for the mixed verdict.
- The 133 empty sign cells in the transcription stay as an empty stem, as in Round 7A, and the
  empty-empty pair is one of the ten most frequent pairs.
- Shares of lift are ratios; they can exceed 100% or go negative when another subset loses lift.
- Tokenization differs: Barthel stems are a cataloguer's classes (about 630 types), Rapa Nui words
  about 1,250 types, syllables about 50. Ligatures have no word-level analogue.
- Most of the Rapa Nui running text is Metoro's sign-by-sign recitation, which may itself be
  list-like, and the chants are repetitive. A more formulaic control makes rongorongo look less
  formulaic by comparison.
- The control has no copy family, so it uses leave-one-line-out.
- Stems follow Barthel's classes with their known uncertainties, and the transcription is CEIPP's.
