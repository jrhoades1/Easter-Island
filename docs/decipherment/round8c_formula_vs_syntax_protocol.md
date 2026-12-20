# Round 8C protocol (pre-registered): is the non-copy local structure in formulas or spread like syntax?

Written and committed before any Round 8C decomposition was run on the real tablets.
Only inventory counts (file sizes, token totals, vocabulary sizes) were looked at beforehand.

## Question
Round 7A (`round7a_masked.md`) found that, with the H/P/Q copy family held out together,
masked-sign prediction is still about 8-13% top-1 against a 3-5% unigram baseline.
Is that above-baseline structure concentrated in a few known structural markers and
repeating templates (`076`, `200`, `999` bars, ligature-internal pairs, the most frequent
sign pairs), or spread diffusely across the vocabulary, as in natural language?

No reading, sound value or meaning is assigned anywhere in this round.

## Frozen model
- Input: `data/decipherment/transcriptions/barthel_ceipp.csv`, exactly as Round 7A loads it
  (stems, variant letters dropped; empty sign cells stay as the empty stem).
- Model: the Round 7A code `decipherment/round7a_masked.py`, imported unchanged
  (`build_tokens`, `run_scheme`, `held_schemes`). Same mixture of seven count tables,
  same EM weight fit (seed 1), same smoothing.
- Hold-out: **lofo** only. H, P and Q are held out together as one family; every other
  tablet is held out alone. Each scored target is therefore predicted by a model that has
  never seen its own tablet, nor a copy partner in H/P/Q.
- Scored targets: as in Round 7A, stems `000` and `999` are never targets (14,541 targets).
- Metrics per target, taken from Round 7A's output:
  - `excess hits` = `full_hit - uni_hit` (+1 model right and baseline wrong, -1 the reverse, 0 otherwise);
  - `bits lift` = `bits_uni - bits_full` (positive when the model gives the true sign more probability).
- **Total lift** = sum of excess hits over all scored targets. **Total bits lift** likewise.
  Share of lift for a set of targets = sum of excess hits in the set / total lift.
  Shares can be negative or above 100% because a set can hurt.

## Categories (fixed now)
- **Marker token**: stem `076`, `200` or `999`.
- **Marker-involved target**: the target is a marker, or its left or right neighbour
  (boundary marks ignored) is a marker. `999` can only appear as a neighbour.
- **Ligature-internal target**: the target's Barthel group (one `position`, signs joined by
  `.` or `:`) has two or more signs, so at least one of its neighbours is inside the same group.
- **Ligature-group member touched by a boundary**: glen > 1.
- **Cross-group-only target**: glen == 1 (the target is alone in its group).
- **Adjacent pair of a target**: the pair (left neighbour stem, target stem) or
  (target stem, right neighbour stem), ignoring line-edge neighbours (BOL/EOL) and with
  boundary marks removed. Pair frequencies are counted over the whole corpus
  (all adjacent pairs within a line). Ties in frequency are broken by the pair's text order.
- **Adjacent trigram of a target**: (left, target, right), counted the same way; used as a secondary curve.
- **Top-K sets**: K = 10, 25, 50, 100. A target is "in top-K" if at least one of its adjacent
  pairs (or trigrams) is among the K most frequent.

## Ablation / decomposition ladder
For each rung, report n, top-1 full, top-1 unigram, accuracy lift, bits lift, and share of total lift.
1. **All targets** (reproduce Round 7A lofo: about 11.8% vs 3.5%).
2. **Markers**: the marker-involved set, and the remainder after removing marker-involved targets.
3. **Ligatures**: ligature-internal targets vs cross-group-only targets.
4. **Top-K pairs**: concentration curve, share of total lift (and of bits lift) carried by
   targets in the top 10, 25, 50, 100 pairs, and the same for trigrams.
5. **Residual**: targets that are not marker-involved and are cross-group-only
   (markers `076`/`200`/`999` and all ligature-internal edges removed).
6. **Residual after formulas too** (secondary): the residual of rung 5 with targets in the
   top-50 pairs also removed.

Overlap table: marker-involved x ligature-internal, with shares of lift.

## Significance of the residual
- Null: shuffle the sign labels within each tablet line (tablet, side, line), keeping every
  line's sign inventory and the group layout. Seeds 8000..8199 (200 draws).
- For each draw the categories are recomputed on the shuffled corpus, the lofo model is refit,
  and the residual accuracy lift and residual bits lift are recorded.
- p = (1 + number of draws with null value >= observed) / (1 + 200), one-sided.
- The same null is also applied to the total lift (sanity) and to rung 6.

## Rapa Nui control
- Corpus: the repo's primary running text, `decipherment.old_rapanui.primary_running_lines()`
  (Thomson 1891 chants without the love song, Metoro's readings written by Jaussen,
  Routledge 1919 timo), words lower-cased as the loader gives them.
- Two tokenizations:
  - **word level**: each word is a token;
  - **syllable level**: each word is split into (C)V syllables with
    `decipherment.rapanui.syllabify_lines(..., "mapped")` (the repo's primary orthography);
    words that cannot be syllabified are dropped.
- Units ("tablets"/"lines"): each source line is one unit. Hold-out is leave-one-unit-out.
  There is no copy family in the control.
- **Length match**: keep whole lines from the start of the corpus order until the token
  count first reaches 14,541, then drop the last kept line if that brings the count closer
  to 14,541. Same rule for both tokenizations.
- Same model code: control tokens are turned into the same feature format.
  - Word level: every word is its own group (glen 1), so there is no ligature analogue.
  - Syllable level: a word is a group, so "ligature-internal" = a syllable inside a
    multi-syllable word.
- Marker analogue: the control has no `076`/`200`/`999`. Two analogues are reported:
  - **frequency-matched**: the three most frequent token types of that control;
  - **fixed function words** (word level only): `te`, `he`, `ki`.
  The marker rung and the residual use the frequency-matched analogue as primary.
- The same ladder, concentration curves and within-line shuffle null (same 200 seeds) are run.

## Decision rule (fixed now)
Let S50 be the share of total excess-hit lift carried by targets in the top-50 pairs,
and R the residual accuracy lift of rung 5 with its shuffle p-value.
- **Mostly formula-concentrated** if the residual is not significant (p >= 0.05), or if
  S50 is at least 0.75 and at least 0.15 above both control S50 values.
- **Spread diffusely like natural language** if the residual is significant (p < 0.05) and
  S50 is within 0.15 of at least one control S50.
- **Mixed** otherwise.
Bits-lift shares are reported alongside and used only as a check; if they disagree with the
excess-hit shares, the write-up says so and calls the result mixed unless the disagreement is small.

## Caveats fixed now
- Barthel stems are a cataloguer's classes; tokenization differs from words and syllables.
- Metoro's text is a sign-by-sign recitation, not ordinary prose, and may itself be list-like.
- The Rapa Nui corpus is small and repetitive (chants), which can make it look formulaic.
- Shares of lift are ratios and are noisy when total lift is small (as in the residual).
