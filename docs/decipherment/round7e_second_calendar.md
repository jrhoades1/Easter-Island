# Round 7E: second-calendar search (results)

Protocol: [round7e_second_calendar_protocol.md](round7e_second_calendar_protocol.md), frozen in its own commit before any non-Mamari side was run. Code `decipherment/round7e_second_calendar.py`, numbers `data/decipherment/round7e_second_calendar.json`, tests `tests/test_round7e_second_calendar.py`.

**Verdict: no second calendar found.** No side outside Ca6–Ca9 passes the primary call, contains 143 or 152, or contains the eight-sign delimiter, even with the tolerance set out below. The search can find a copy of the Mamari calendar, but not reliably if the copy is heavily damaged (see the positive control).

## Reference (reproduced from the CSV)

Ca6 group 18 to Ca9 group 1: 101 stems, 28 of 040 (13 before 152, 13 between 152 and the last delimiter, 2 closing crescents), one 143, one 152, eight delimiters, 7 delimiter-040 blocks. Most 040 in any 20, 40, 101 stem window: 9, 13, 28.

## Search

32 independent sides plus Ca outside the calendar (two segments, Ca[pre] and Ca[post]) and Cb, which are reported as the same tablet. 10,000 stem shuffles per side, seed 20261213. Matching ignores variant letters and edition marks. The delimiter matcher allows two substitutions (not insertions or deletions) or a free third stem.

- **143 or 152 outside the calendar:** none, on any side, including the rest of Mamari.
- **Delimiter hits outside the calendar** (exact, one or two substitutions, or free third stem): none.
- **Calendar blocks (S5):** none outside the reference.
- **Primary call** (strict 040 density in 40 stems, Holm p < 0.05, plus a block or a full-moon sign): no side. Crescent clusters without calendar structure under the same Holm rule: none.
- Densest windows elsewhere: Er (Keiti) has 16 of 040 on its side but at most 5 in any 40 stems (p = 0.30). Cb (Mamari verso) has 5 in 40 (raw p = 0.045, same tablet, not adjusted). Bv (Aruku Kurenga verso) is the only side with a notable secondary signal: Holm p = 0.09 for strict 040 in 40 stems, and 0.012 for the {040, 041} family in 40 stems. It is one short passage, Bv2, `541 040 040 445.041 040 745.076`: four crescents in six groups, with no delimiter, no 143/152 and no repeated blocks. B is a nineteenth-century tablet (1832–1857). A short crescent cluster, not a calendar, and not a lead to chase without new data.

## Positive control: can the search see a calendar?

A copy of the 101-stem calendar was planted at a random place in a shuffled host side, 30 plants into each of five hosts (Qv, Er, Gr, Aa, Sb), 150 plants per row. Detection at the real search threshold (p < 0.05/30 on 3,000 shuffles, plus a block or a full-moon sign):

| Damage to the copy | Detected |
| --- | --- |
| none | 98% |
| 10% of stems substituted | 97% |
| 20% substituted | 85% |
| 30% substituted | 73% |
| 10% substituted and 10% dropped | 98% |
| 20% substituted and 10% dropped | 91% |
| 30% substituted and 10% dropped | 75% |

Under the stricter frozen rule (above every one of 3,000 draws) the numbers are lower (73% undamaged, 48% at 30% substituted), mostly on hosts that already hold many 040 (Er: 6 of 30). So a full calendar would very likely have shown up. A calendar broken into scattered fragments, or one that uses different signs for the nights, would not.

## Limits

- The shuffle null treats a side as a bag of signs. Real text repeats, so a hit would only mean "unusual for a bag of signs".
- The delimiter matcher does not model insertions or deletions.
- Short sides (under 40 stems) cannot show a 40-stem window; Ua and Va are the shortest, and sides under 20 stems (Fb, J, W) were dropped.
- The search looks for Mamari's own signs. A calendar written with other signs would be invisible to it.

## Deviations from the frozen protocol

1. The positive control is also reported at the real search threshold. The frozen rule is stricter than the search.
2. The planting levels were read as two series: substitution only, and substitution plus 10% deletion for the nonzero levels.
3. "13 after 152" is counted up to the last delimiter, as in track 1 and Guy 1990.

## Literature checked on 2026-12-13

- Horley 2011, *JSO* 132: 17–38, doi:10.4000/jso.6314. The abstract was read: it analyses the Mamari calendar, argues for 30 nights with the last two crescents moonless, and treats 152 as full moon.
- Wieczorek 2011, "Astronomical Content in Rongorongo Tablet Keiti", *JSO* 132. The title was confirmed by search. The abstract page returned a 403, so no claim about what it concludes is made. Keiti (E) is the tablet whose crescents (16 on its two sides) are the closest thing to a candidate here; this search finds no 143, no 152 and no delimiter on it.
