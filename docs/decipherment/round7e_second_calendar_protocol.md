# Round 7E: is there a second lunar calendar? (frozen protocol)

Status: **frozen before anything was run on any side other than the Mamari reference.** Written 2026-12-13. Changes after this commit are listed in the results note as deviations.

## Question

Mamari (C) side a carries the lunar calendar read by Barthel and Guy: 28 crescents (sign 040), the full-moon pair 143 then 152 on Ca7, 13 crescents before 152 and 13 after, and an eight-sign delimiter between night groups. Does any other tablet side carry the same pattern, or a fragment of it?

## Data and reference

`data/decipherment/transcriptions/barthel_ceipp.csv`. Per side, the stem stream is the rows with a non-empty `sign`, in file order (line, group, slot). Stem = the three-digit `sign`. Variant letters and edition marks (`?`, `!`, `*`, `…`) are ignored when matching, which is the tolerance for Barthel variants and noise.

The reference passage is Ca, from the first `390 041 31x 041` delimiter in Ca6 through the second stem of Ca9. Documented values it must reproduce (the test suite checks them): 101 stems, 28 stems of 040, 13 before and 13 after 152, one 143, one 152, eight delimiters.

Reference numbers taken from Ca before freezing (the only look): the most 040 stems in any 20, 40 and 101 stem window of Ca are 9, 13 and 28.

## Searched sides

Every side of every tablet except Ca lines 6–9. Ca outside the calendar and Cb are searched but reported as "same tablet", not as independent tablets. A window length longer than a side is skipped for that side.

## Statistics

- **S1, crescent density.** For W in {20, 40, 101}: the maximum number of 040 stems in any W-stem window. Also S1f, the same with the crescent family {040, 041} (a labelled family from track 1, not an identification).
- **S2, delimiter hits.** A hit starts at stream position i if either the core `390 041 * 041` matches (third stem free) or at least 6 of the 8 positions of `390 041 378 041 670 008 078 711` match (substitutions only; no insertions or deletions are modelled). Hits whose starts are within 7 stems are merged. Statistic = number of hits.
- **S3, full-moon signs.** Count of 143 and 152 stems, and for each the number of 040 stems within 10 stems either side.
- **S5, calendar blocks.** Pairs of consecutive S2 hits at most 30 stems apart with at least two 040 stems between them. The calendar has 7.

## Null

Shuffle the stems within a side (Fisher–Yates, seed 20261213, 10,000 draws), keeping the side's stem multiset. p = (1 + draws with statistic at least the observed) / (draws + 1). This null is liberal for real text because real sign streams are not exchangeable (repetition is the norm), so a hit means "unusual under a bag of signs", not "unusual for text". Holm adjustment runs over sides within each statistic and window.

## Primary call

A side is a **second-calendar candidate** if S1 (strict 040, W = 40) has Holm-adjusted p < 0.05 **and** it also has S5 ≥ 1 or an S3 count ≥ 1. A side with only S1 significant is a **crescent cluster**, listed but not a calendar. Hits report tablet, side, line and group position.

## Positive control

Plant a copy of the calendar passage into a shuffled copy of another side (several sides, 30 plants each, seeded), at 0, 10, 20, 30% of stems substituted with a random stem from that side and with one random stem dropped per 10. The pipeline's detection rate for each damage level is reported. A search that cannot find a damaged copy of the thing it hunts cannot be read as finding nothing.

## Literature (verified on 2026-12-13)

- Horley 2011, *Journal de la Société des Océanistes* 132: 17–38, doi:10.4000/jso.6314, abstract read: analyses the Mamari calendar, argues 30 nights with the last two crescents moonless, 152 as full moon.
- Wieczorek 2011, "Astronomical Content in Rongorongo Tablet Keiti", *JSO* 132. The title was confirmed by search on 2026-12-13; the content was **not** read (the abstract page returned 403), so no claim about Keiti is made beyond its title.

## Not claimed

No night is given a name. A hit is a pattern match, not a reading.
