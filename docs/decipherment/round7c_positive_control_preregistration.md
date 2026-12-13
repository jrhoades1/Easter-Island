# Round 7C pre-registration: a positive control for the failed sound-value tests

**Status: frozen in this repository before any reported score was computed.** This is a local freeze (a git commit on branch `cursor/round7c-positive-control`), not an external registry. One smoke run (seed 1, clean condition, full size) was executed only to confirm the code runs; it is not part of the reported results and its seed is not in the reported grid.

## Question

Our sound-value tests all failed on the Barthel corpus. Could they have succeeded if rongorongo really were a Rapanui syllabary (or a mixed word-and-syllable script) transcribed with Barthel-like noise? If a test cannot recover a code we planted ourselves, its failure on the real tablets tells us nothing.

## Synthetic corpus

- **Text.** The Round 3 primary old-Rapanui running text (`decipherment.old_rapanui.primary_running_lines`: Thomson 1891 chants without the love song, Metoro's recitations for Jaussen, Routledge 1919), parsed with `cv_syllables_mapped`. Even-numbered rows are enciphered (about 15.5k syllables). Odd-numbered rows are held back as the **reference language** for the tests that compare against attested Rapanui, so the reference does not contain the enciphered text itself. (Metoro's lines do repeat across tablets, so some phrase overlap between halves is expected; that is a limitation, and it makes the control easier, not harder.)
- **Layout.** The stream is cut into lines with the exact stem counts and side labels of the 277 non-empty Barthel lines (14,841 positions including `000`). "Half" size keeps every other template line (about 7.4k positions). No word dividers.
- **Code.** Each of the ~49 (C)V syllables gets a 3-digit code drawn at random (per replicate seed) from 001–999.
- **Conditions** (fixed before scoring):
  - `clean`: one sign per syllable, no noise.
  - `light`: Barthel-like noise. 10% of syllables share a sign with another syllable (lumping); each syllable gets Poisson(1.0) extra variant numbers used with 1/rank weights (splitting); 2% of tokens misread as an unrelated code; 2.38% of positions illegible `000` (the observed 353/14,841); 30% of groups written as two-sign ligatures (observed 3,343/11,172), 25% of those in reversed order. Raw groups go through the unchanged `encode_lines(..., "stem")`.
  - `split630`: `light` noise, but the variant rate is calibrated so the stem inventory is as near 630 types as the grid allows (Pozdniakov-style view: many Barthel numbers are allographs).
  - `mixed630`: `light` noise plus logograms: each multi-syllable word type gets its own sign with probability q, used 80% of the time; q calibrated toward 630 types (logo-syllabic view).
  - Calibration uses only the corpus inventory of seed 7300 at full size, never a test score.
- **Grid.** 4 conditions × 2 sizes × 20 replicates (seeds 7300 + 1000·condition + 100·size + rep). The formula test, which is slow, runs on the first 3 replicates of each cell.

## Tests (scoring code and gates imported unchanged)

1. **Track 2 syllabary label** (`track2.classify_writing_system` against the same Thomson syllable and word samples). Pass = label `syllabic`. Also reported: the Round 2 syllabary gate (`round2_tracka._syllabary_gate`), the Track 2 rank-alignment adoption rule, and how many of the 30 rank-aligned sign–syllable pairs are actually correct.
2. **Round 2 sound crib** (`round2_trackb`). The real test valued five anchor signs with the first syllables of cited words (H1–H4). Here the five syllables of each map are given to the signs that truly carry them (oracle), relabelled to the five anchor codes so `_score_windows`, `_random_scores` (500 draws, seed 0) and `_permutation_null` run unchanged. With no anchors in a synthetic corpus, every window counts as "outside". Pass = `reading_adopted` rule (crib-target score > 0 and both nulls ≤ 5%).
3. **Round 4E expert values** (`round4_tracke._score_set`, `holm`). Four oracle sets mirroring the real family sizes: 5 values (Fischer), 3 values (Davletshin names), 1 value, 1 value (Davletshin numeral, tangata). Syllable values go on true signs of syllables drawn from the 30 most frequent; in `mixed630` the 5-value and 1-value sets use true logogram word values instead (like Fischer's and the tangata readings). Language = reference half plus lexicon headwords, built with Round 4E's own construction. Pass = observed > 0, both raw p ≤ 0.05, Holm (m = 4) ≤ 0.05.
4. **Round 4B formula match** (`round4_trackb._run_matches`, 400-draw nulls). Sign units = the true words (oracle segmentation, the most generous case) on lines labelled H, P, Q; families built the way Round 4B builds them; language word lines = reference half. Pass = any pair match, Zipf match, or productivity match.

## Decision rule for the write-up

For each test: power = share of replicates passing, with a Wilson 95% interval. A test whose power is ≥ 0.8 under a condition "can recover a known code" there. A test with power ≤ 0.2 under `clean` "cannot recover even a clean known code", and its failure on the real corpus is uninformative. Anything between is reported as weak.

Out of scope: segmentation-length test (Round 3A), petroglyphs and pictograph packages (meaning, not sound).
