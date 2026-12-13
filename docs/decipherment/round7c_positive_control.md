# Round 7C: can our failed sound-value tests recover a code we planted?

**Short answer: mostly no.** On a synthetic corpus built by enciphering real Rapanui text with a known syllabic code, three of the four failed sound tests either cannot recover the code at all or recover it only in a clean, noise-free corpus that looks nothing like Barthel's. Their failures on the real tablets are therefore weak evidence, or none, against a syllabic reading. One crib map (H2) and the 5-value expert test have some power, and the formula test is too unstable to call. Nothing here is a reading; `reading` stays `None`.

The protocol was frozen in [round7c_positive_control_preregistration.md](round7c_positive_control_preregistration.md) and committed before the reported run (a local freeze, not an external registry). Code: `decipherment/round7c_positive_control.py`. Every replicate: `data/decipherment/round7c_positive_control.json`.

## What was built

- **Text:** even rows of the Round 3 old-Rapanui running text (Thomson 1891, Metoro for Jaussen, Routledge 1919): 44 rows, 15,491 syllables, 49 syllable types. Odd rows (44 rows, 14,712 syllables) are the reference language for the tests that need one.
- **Layout:** cut into the 277 real Barthel line lengths and side labels (14,841 positions; half size about 7.3k).
- **Conditions:** `clean` (one sign per syllable); `light` (Barthel-like lumping, variant numbers, 2% misreads, 2.38% `000`, 30% ligatures, a quarter reversed: about 95 types); `split630` (light noise plus enough variant numbers to reach about 630 types; calibrated rate 13.5); `mixed630` (light noise plus word signs, calibrated share 0.8 of word types, about 630 types). Calibration looked only at the inventory, never at a test score.
- **Grid:** 4 conditions × full/half × 20 seeds; the slow formula test ran on 3 seeds per cell. Runtime 466 s.

## Results (power = share of replicates that pass the test's own unchanged gate)

| Condition | Size | Stem types | Track 2 says "syllabic" | Syllabary gate | Crib H2 | Crib H1/H3/H4 | Expert 5-value | Expert 3- and 1-value | Formula match |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| clean | full | 49 | 20/20 | 20/20 | 20/20 | 0/20 each | 5/20 | 0/20 | 1/3 |
| clean | half | 49 | 20/20 | 20/20 | 20/20 | 0/20 each | 8/20 | 0/20 | 3/3 |
| light | full | 95 | 1/20 | 0/20 | 14/20 | 0/20 each | 3/20 | 0/20 | 0/3 |
| light | half | 94 | 1/20 | 0/20 | 15/20 | 0/20 each | 2/20 | 0/20 | 0/3 |
| split630 | full | 650 | 0/20 (all "non-linguistic") | 0/20 | 4/20 | 0/20 each | 1/20 | 0/20 | 3/3 |
| split630 | half | 590 | 0/20 (all "non-linguistic") | 0/20 | 7/20 | 0/20 each | 2/20 | 0/20 | 0/3 |
| mixed630 | full | 629 | 0/20 (all "mixed") | 0/20 | 14/20 | 0/20 each | 0/20 | 0/20 | 2/3 |
| mixed630 | half | 494 | 0/20 (all "mixed") | 0/20 | 5/20 | 0/20 each | 0/20 | 0/20 | 2/3 |

Wilson 95% intervals for every cell are in the JSON. With 20 seeds, 0/20 means power is below about 0.16; with 3 seeds, the formula column is only a hint.

## Verdict per test

**Track 2 syllabary label and the Round 2 syllabary gate.** They can recover a known syllabary only when it is transcribed perfectly (20/20 clean). Light Barthel-style noise alone, at about 95 types, already turns the label to "mixed" in 19 of 20 seeds and closes the gate in all of them. At 630 types a true syllabary is labelled "mixed" (with word signs) or even "non-linguistic" (with heavy variant splitting, because the variants scramble sign order). **So our real "mixed, not a syllabary" result cannot tell a noisy Rapanui syllabary from a non-syllabary. That failure is uninformative.**

**Track 2 rank alignment.** Its adoption rule fired in 18/20 and 19/20 clean seeds, but only 3.9 and 3.4 of its 30 sign–syllable pairs were correct on average (1–3 with noise). It is not a recovery method even when it "passes".

**Round 2 sound crib.** Maps H1, H3 and H4 cannot spell any crib target even with the true sound values (0 target hits in all 160 seeds), because their five syllables do not make up any target word. **Their failure on the real corpus says nothing.** Map H2 (ma, ra, o, ko, po, which spells *marama*) can work: power 1.0 clean, about 0.7 with light noise, 0.2–0.35 with heavy variant splitting, 0.25–0.7 with word signs. H2's real failure is the only crib result with some weight, and only if rongorongo is not heavily split into variants.

**Round 4E published sound values.** With true values, the 5-value set (Fischer-sized) passed in 25–40% of clean seeds, 10–15% with light noise, 5–10% at 630 variant types, and 0% when the values were word signs in the mixed script. Even the unadjusted 5% gates were met in only 13/20 clean full seeds; the Holm step (m = 4) removes most of the rest. The 3-value and 1-value sets never passed (0/160 each), as the protocol's own permutation floor implies: 3! = 6 orders give a minimum p of 1/6, and one value against 30 alternatives gives 1/31, which Holm ×4 lifts above 0.05. **So Davletshin's two sets and the tangata retest could never have been adopted, even if true. Fischer's set had real but low power (at best about 0.4).**

**Round 4B formula match.** Even with perfect word boundaries (more generous than the real MDL segmentation), the result swings from 0/3 to 3/3 between cells with no clear pattern. Most passes came from the frame-rate (productivity) check or a single profile pair, not the Zipf gate: the Zipf gap stayed above the 0.15 tolerance in all 24 runs (0.16–0.52). **Inconclusive: this run cannot say whether the test has power.** It would need more seeds and a run with the real segmenter.

## Limitations

- The synthetic script is our model of Barthel noise, not a measured one. Real lumping, splitting and misreading rates are unknown; the four conditions bracket plausible cases.
- The source and reference halves come from the same small corpus, and Metoro's lines repeat, so phrase overlap makes the comparison tests easier here than on real tablets. Low power here is therefore an upper bound on real power.
- Oracle values were placed on the most frequent sign carrying each syllable; real proposals were not that lucky.
- Crib windows ignore anchors (a synthetic corpus has none), so more windows count than in the real test.
- The formula test ran on only 3 seeds per cell.
- Out of scope: the segmentation-length test and the meaning-based (pictograph, petroglyph) tests.
