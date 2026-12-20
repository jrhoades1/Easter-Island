# Round 8B protocol: does collapsing the sign inventory restore power to the sound tests?

**Status: frozen in this repository before any Round 8B statistic on the real tablets was computed.** This is a local freeze (a git commit on branch `round8b-collapsed-power`), not an external registry.

**Disclosure.** Before freezing, the collapse schemes and statistics below were tried on *planted* corpora only (seeds 1–3, scratch scripts outside the repo) to pick workable definitions. Those pilot runs looked at planted Track 2 labels and frequency-shape distances. No real-tablet statistic under any collapse was computed before this commit. Because the pilot used planted seeds 1–3, the reported grid uses disjoint seeds.

## Question

Round 7C (PR #1085) showed that the Track 2 syllabary label recovers a planted Rapanui syllabary only when the text is clean (20/20); with Barthel-like noise it mostly cannot. Does collapsing Barthel's ~630 stem types to a reduced base inventory of about 50–60 classes restore that power? If a collapsed test has real power, what does it say about the real tablets: a pure Rapanui syllabary, a logosyllabic/mixed script, or neither?

## Planted corpora (positive controls), built from real old-Rapanui text

- **Text.** Even rows of the Round 3 primary old-Rapanui running text, as in Round 7C (`round7c.split_source`; 44 rows, 15,491 syllables, 49 syllable types). Odd rows are the reference language (syllable lines and word lines) for every comparison.
- **Layout.** Cut into the 277 non-empty Barthel line lengths (14,841 positions), as in Round 7C.
- **Pure syllabary (`syl`).** Each (C)V syllable gets one 3-digit code, as in Round 7C.
- **Logosyllabic (`logo`).** As `syl`, plus a logogram for each of the 60 most frequent multi-syllable word types, used for 80% of that word's tokens (the rest spelled syllabically). Clean inventory about 109 types.
- **Noise.**
  - `clean`: none.
  - `light`: Round 7C `light` noise (10% lumping, Poisson(1) extra variant numbers, 2% misreads, 2.38% illegible dropped), about 95 types. This is heavier than 3%.
  - `noise3`: 3% of tokens misread as an unrelated code, 3% dropped as illegible, no variant splitting or lumping. This is the "~3% Barthel-style noise" condition.
  - `split`: Round 7C `split630` (light noise with variant rate 13.5), about 630 types. This is the Barthel-sized condition the question is about.
- **Grid.** 2 planted systems × 4 noise levels × 10 replicates, seeds 81000 + 1000·system + 100·noise + rep (rep 0–9).

## Collapse schemes (each mapping is built from the corpus it is applied to, with no labels and no test score)

- `stem`: no collapse (baseline, Round 7C).
- `freq_res_52`: the repo's `frequency_core_52`. Keep the 52 most frequent types; every other type becomes one residual class `RES`.
- `poz_res_51`: the repo's `pozdniakov_52` membership rule (stems outside the 51 Barthel stems named in the published Pozdniakov & Pozdniakov 2007 list become `RES`). Real tablets only: planted codes are random numbers, so the list cannot apply to them. The unpublished Pozdniakov allograph table is not in the repo and is not reconstructed.
- `attach_52` (data-driven): the 52 most frequent types are kept as core classes. Every other type is assigned to the core class whose left/right neighbour profile is most similar (cosine; neighbours are the current classes, so the profiles are recomputed; 4 rounds; ties broken by class name). Types never become `RES`.
- `oracle` (planted only, ceiling): every code is replaced by the syllable or logogram it most often stands for. Not applicable to real tablets. It shows what a perfect allograph merge could achieve.

Cited Horley 2005 and Pozdniakov 2007 merge schemes in `decipherment/allographs.py` only reduce the real inventory to 573 and 613 types, so they are not "collapsed" inventories and are not tested.

## Statistics (computed on the collapsed lines)

1. **Track 2 label** (`track2.classify_writing_system`, unchanged, against the Thomson syllable and word samples): `syllabic`, `mixed`, `logographic` or `non-linguistic`.
2. **Frequency shape** `D = fs_word − fs_syl`, where `fs_x` is the L1 distance between the corpus's top-40 relative frequencies (sorted) and those of reference x (odd-row Rapanui syllables, or odd-row Rapanui words). D > 0 means the frequency profile is closer to syllables than to words. This does not use inventory size, so a collapse that forces ~52 classes cannot pass it by construction.
3. Descriptive: number of classes, conditional entropy h2, adjacent-repeat rate, and (planted only) collapse purity (share of tokens whose class's majority true value is their own true value).

## Pass rules for one replicate

- **Syllabary detection.** Track 2: label `syllabic`. Frequency shape: D > 0.
- **Three-way call** (for the real tablets): `syllabic` if Track 2 says `syllabic` and D > 0; `logosyllabic/mixed` if Track 2 says `mixed` and D ≤ 0; otherwise `neither`.

## Controls for false positives

- **Shuffled**: the collapsed lines of each planted corpus, tokens permuted within lines (20 permutations per replicate, fixed seeds). Also reported for the real tablets.
- **Logosyllabic planted corpora** are the control for a syllabary call: a syllabary detector that also calls logosyllabic text "syllabic" cannot tell the two apart.
- **Structure-free**: planted syllabary tokens permuted across the whole corpus before collapsing (destroys order).

## Power gate

A (collapse, statistic) pair is **empowered** for a noise level if, on planted pure-syllabary corpora at that noise level, it passes in ≥ 80% of replicates, and it passes in ≤ 5% of shuffled controls. It is **discriminating** if, in addition, it calls planted logosyllabic corpora "syllabic" in ≤ 20% of replicates at that noise level.

The real tablets are scored under every collapse, but a real-tablet verdict is only interpreted for pairs that pass the gate at the `split` noise level (Barthel-sized inventory). Pairs that fail are reported as "too weak to tell".

Real-tablet verdict, for an empowered and discriminating pair: the three-way call above. For an empowered but non-discriminating pair: only "consistent with a syllabary or a collapsed logosyllabic script" versus "not consistent with either".

## Limits stated in advance

- The collapse schemes are our own; none is Pozdniakov's unpublished merge table.
- The planted noise is a model, not a measurement.
- The source and reference halves come from the same small corpus, which makes comparisons easier than on the real tablets.
- No reading, sound value or meaning is assigned.
