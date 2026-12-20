# Round 8A — are 400/600 and 200/300 allographs or a class? (protocol, frozen before the run)

Status: **FROZEN** in a commit before any Round 8A statistic was computed on the real corpus. The commit hash of this file is written into the results JSON. If a change becomes necessary it goes in "Deviations" at the bottom, with a date and reason; the frozen text is not edited.

## Question

Round 7B (PR #1087) showed that the 18 bird swaps (400–409 opposite 600–699) and the 13 human-head swaps (2xx opposite 3xx) in the 99 parallel passages are far beyond scribe-copying noise (p = 0.00025). It left open whether 400 and 600 (and 200s and 300s) are **one sign drawn two ways** (allographs: by scribe/tablet, or by position in a ligature) or **a real functional class** of distinct signs. This round asks which.

What was known before freezing: the Round 2C pair table (400–600 is a systematic pair, count 9), the Round 4D table of directed pair counts (it lists P–Q P:600>Q:400 ×4, H–Q H:600>Q:400 ×2, G–K G:600>K:400 ×2, H–Q H:400>Q:600 ×1), and Pozdniakov 1996's proposal that series 400 are variants of series 600 (2007 still lists 400 apart from 600). No Round 8A statistic (directionality score, context similarity, ligature profile) had been computed.

## Data

- Transcription: `data/decipherment/transcriptions/barthel_ceipp.csv`, stem encoding through `retest.side_texts` (ligatures split, variant letters stripped, `000` and broken-edge `…` tokens dropped), 36 sides.
- Parallel passages: the 99 significant passages from `retest._parallel_run`, each realigned with `track_c_parallels.smith_waterman` exactly as Round 7B (`round7b_copy_null.align_indices`).
- Ligature position: CSV rows mapped to stem tokens by replaying the stem encoding line by line; the mapping is checked sign by sign against the stem text of every side (the run fails if any side disagrees).
- **Loci.** Columns that share a token are one locus (union–find, as Round 7B). H, P and Q copy each other, so one change can appear in two passages.

## Pairs

Each pair is (X, Y) with two members.
- **Primary:** exact signs `400` vs `600`; exact signs `200` vs `300`.
- **Secondary (reported, can only turn a verdict into mixed):** bird series `4xx` = 400–409 vs `6xx` = 600–699; head series `2xx` = 200–299 vs `3xx` = 300–399.

## Test 1 — directionality in parallel passages (scribe/tablet allograph)

If X and Y are tablet-specific (or scribe-specific) allographs, swaps between two tablets should go one way.

- A **swap column** is a realigned mismatch column with X on one side and Y on the other.
- Each column gets an oriented tablet pair (T_lo, T_hi) by alphabetical tablet letter, and a direction d = +1 if T_lo carries X and T_hi carries Y, −1 if reversed. Columns whose two sides are on the same tablet are counted and listed but left out of the direction statistic (no pair exists).
- **Locus rule.** Columns in one locus that share the same oriented tablet pair count once; if they disagree in direction, the locus is a "tie" and is dropped from that pair (ties are counted).
- For each oriented tablet pair p with n_p events, let k_p be the events with d = +1. The pair contributes max(k_p, n_p − k_p) to the numerator and n_p to the denominator.
- **Statistic C** = Σ max(k_p, n_p − k_p) / Σ n_p. C = 1 means every tablet pair is one-sided.
- **Null (symmetric flip):** within each oriented tablet pair, the events are split between the two directions by Binomial(n_p, ½). 10,000 draws, seed 8001. p_dir = (1 + draws with C_null ≥ C) / (1 + 10,000). Also reported: for each pair with n_p ≥ 2, the two-sided exact binomial p, descriptive only.
- **Gate:** if Σ n_p < 6 the test is *underpowered* and cannot support (a). p_dir ≤ 0.05 and C ≥ 0.85 → *directional*. p_dir > 0.05 and at least one tablet pair with events in both directions → *bidirectional*. Anything else → *neutral*.
- **Companion 1b, tablet preference over the whole corpus.** Over all stem tokens of X and Y on the corpus, for tablets with at least 5 tokens of X ∪ Y, Pearson chi-square of tablet × {X, Y}. Null: the X/Y labels are permuted among those tokens, 10,000 draws, seed 8002; p_tab upper tail. Also reported: the share of X on each tablet. p_tab ≤ 0.05 → *tablet-conditioned*. 1b is supporting evidence only: it does not gate on its own, and it is reported whatever Test 1 says.
- **Controls (descriptive):** the same Test 1 on the Round 2C systematic pairs 002/021, 001/011, 056/084, 254/256, 280/290.

## Test 2 — context distributions outside the parallel passages

- **Non-parallel text:** stem tokens not inside any of the 99 passage slices (start..end inclusive). Neighbours are taken within the same line of the stem text; at a line edge the neighbour is the token `<EDGE>`.
- For each member, the context vector is the left-neighbour counts and the right-neighbour counts concatenated (two copies of the neighbour alphabet plus `<EDGE>`).
- **Similarity:** cosine between the two raw count vectors; Jensen–Shannon divergence (base 2) between the two vectors normalised to probabilities.
- **Reference pairs (frequency-matched):** unordered pairs {A, B} of distinct numeric signs, each with whole-corpus stem frequency ≥ 8, neither equal to 400, 600, 200 or 300, and neither in 400–409. A pair matches target (X, Y) if, after sorting both pairs by frequency, each reference frequency is within a factor 2 of the target frequency at the same rank. If fewer than 30 pairs match, the factor is widened to 3, then 4. The factor used is reported.
- p_high = (1 + reference pairs with cosine ≥ observed) / (1 + number of reference pairs); p_low = (1 + reference pairs with cosine ≤ observed) / (1 + number of reference pairs). Percentile = share of reference pairs with cosine below observed.
- **Labels:** *high overlap* if percentile ≥ 0.75; *low overlap* if p_low ≤ 0.05; otherwise *mid overlap*.
- **Sensitivity (reported):** the same with parallel text included.

## Test 3 — ligature position and marker adjacency

- Ligature position of a stem token in its hyphen-separated group: *solo* (group of 1), *initial* (first of 2+), *medial* (inside), *final* (last of 2+). Groups are counted after the stem encoding dropped illegible and broken-edge components.
- **3a.** Over all corpus tokens of X and Y, 2 × 4 table (member × position). Statistic TVD = ½ Σ |p_i − q_i|. Null: permute the X/Y labels among the pooled tokens, 10,000 draws, seed 8003; p_lig upper tail. *Different ligature profile* if p_lig ≤ 0.05 and TVD ≥ 0.20.
- **3b.** For each marker m in {076, 200, 999}: share of tokens of X (resp. Y) whose left or right neighbour in the line is m. Statistic |rate_X − rate_Y|; permutation as in 3a, seed 8004. Three markers, so Holm correction across the three; *different marker adjacency* if the smallest Holm-adjusted p ≤ 0.05. When a member is itself 200, adjacency to another 200 is still counted.
- **Sensitivity (reported):** 3a on non-parallel text only.

## Decision rule (per primary pair)

Flags: D = Test 1 *directional*; Bi = Test 1 *bidirectional*; L = Test 3a *different ligature profile*; C_hi, C_lo, C_mid = Test 2 labels.

1. If Test 1 is underpowered and Test 2 cannot be computed (a member has fewer than 10 non-parallel tokens): **(d) inconclusive**.
2. D and not L → **(a) scribal/tablet allograph**. D and L → **(d) mixed**.
3. Not D, L and C_lo → **(b) positional/ligature allograph**.
4. Not D, not L, C_hi → **(c) free/functional**: the two signs share contexts and positions. This category does **not** separate free-variation allographs from a functional class of distinct signs with the same slots; that separation needs more than distributions and is stated as open.
5. Not D, not L, C_mid → **(c) free/functional, leaning class** if at least one context shows a distinct lexical preference (a neighbour whose share differs by a factor ≥ 3 with at least 5 occurrences for one member), otherwise **(c) free/functional**.
6. Not D, C_lo, not L → **(d) mixed** (contexts differ but not by ligature position or tablet).
7. Not D, L, not C_lo → **(d) mixed**.
8. If Test 1 is neutral (not D, not Bi, not underpowered) the rules above apply with "not D", and the neutral result is stated.
9. If the secondary (series) pair gets a different letter, the primary verdict is reported with the note "series differs", and the overall label becomes **(d) mixed** only when the letters conflict between (a)/(b) and (c).

No result is a reading. Nothing here assigns a sound or a meaning to any sign.

## Outputs

`decipherment/round8a_allograph_vs_class.py`, `data/decipherment/round8a_allograph_vs_class.json`, `docs/decipherment/round8a_allograph_vs_class.md`, `tests/test_round8a_allograph_vs_class.py`.

## Deviations

(none)
