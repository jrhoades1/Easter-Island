# Round 8A — are 400/600 and 200/300 allographs or a class?

**Verdict (protocol rule, frozen first): for both pairs, (c) free/functional.** Neither 400/600 nor 200/300 behaves like a scribe's or tablet's private way of drawing one sign, and neither behaves like a sign whose shape depends on where it sits in a ligature. Both pairs keep similar neighbours outside the parallel passages. The category (c) is deliberately wide: it does **not** separate "one sign drawn two ways, freely" from "two different signs that fill the same slots". Distribution alone cannot make that separation, and this round does not claim it.

For 200/300 the exact-sign result is **(c) free/functional, leaning class**: the two signs share contexts at an ordinary level but have clear neighbour preferences of their own (for example `200` next to `200`, which `300` almost never is). The head series 2xx/3xx as a whole has high context overlap. Test 1 could not be run properly for exact 200/300, because only **one** aligned column in the 99 passages is exactly `200` opposite `300`. The 13 head swaps of Round 7B are mostly other signs (205/305 four times, 220/320 twice, and so on).

Nothing here is a reading, a sound value or a meaning.

Protocol (frozen in commit `a89241b`, before any Round 8A statistic was computed): [round8a_allograph_vs_class_protocol.md](round8a_allograph_vs_class_protocol.md). Code: `decipherment/round8a_allograph_vs_class.py`. Numbers: `data/decipherment/round8a_allograph_vs_class.json`. Provider calls: 0.

## Earlier work this builds on

Round 2C found `400`–`600` as the strongest systematic substitution pair (9 columns). Round 2A applied published merges (Pozdniakov 1996 treats series 400 as variants of series 600; the 2007 list still keeps 400 apart; Horley 2005 lists other equivalences) as inventory switches, without testing them. Round 4D listed directed pair counts, including P–Q P:600>Q:400 ×4 and H–Q in both directions. Round 7B showed the swaps are beyond copying noise. No earlier round tested directionality or context similarity of these pairs.

## Data

`data/decipherment/transcriptions/barthel_ceipp.csv`, stem encoding, 36 sides, 14,488 stem tokens. The 99 significant parallel passages, realigned as in Round 7B. Ligature position comes from the CSV rows, replayed through the stem encoding; the replay matches the stem text sign for sign on every side. 11,407 stem tokens lie outside the 99 passages.

## Test 1 — directionality in the parallel passages

If one tablet's scribe wrote 400 where another's wrote 600, swaps between two tablets should go one way. C is the share of locus-level swap events that follow the majority direction of their tablet pair (1 = every pair one-sided). Null: each event's direction is a fair coin within its tablet pair, 10,000 draws.

| Pair | Swap columns | Events | C | Null mean C | p_dir | Label |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 400/600 | 9 | 9 | 0.889 | 0.723 | 0.138 | bidirectional |
| 4xx/6xx | 18 | 18 | 0.833 | 0.686 | 0.050 | neutral |
| 200/300 | 1 | 1 | 1.000 | 1.000 | 1.000 | underpowered |
| 2xx/3xx | 13 | 13 | 0.769 | 0.746 | 0.549 | bidirectional |

By tablet pair (events; how many put the lower-lettered tablet's sign in the X series):

- **400/600:** G–K 2 (0: G has 600, K has 400 both times); H–Q 3 (1: both directions); P–Q 4 (0: P has 600, Q has 400 all four times).
- **4xx/6xx:** G–K 6 (0, exact binomial p 0.031); H–P 2 (1); H–Q 5 (1); P–Q 5 (1).
- **2xx/3xx:** H–Q 6 (4); P–Q 4 (3); H–P 1; B–H 1; E–H 1.

So G–K is one-sided, which fits a tablet habit, but H–Q swaps 400 and 600 both ways, and the H/P/Q pairs are mixed for the series. Across all tablet pairs the direction is not more consistent than coin flips would give for 400/600 (p 0.138). For 4xx/6xx p_dir is 0.0498, but C = 0.833 is below the frozen bar of 0.85, so the label is neutral; the one-sidedness there comes from G–K alone.

Controls, the other Round 2C systematic pairs: 001/011 C 1.00 (6 events, p 0.123); 002/021 C 0.857 (7, p 0.439); 056/084 C 1.00 (5, underpowered); 254/256 C 0.833 (6, p 0.626); 280/290 C 1.00 (4, underpowered). With so few events, C = 1 is common by chance, which is why the null matters.

**Companion 1b — tablet preference over the whole corpus.** Tablets differ strongly in how often they use each form (chi-square permutation p 0.0001 for every pair). Share of the X form among X ∪ Y, selected tablets:

| Pair | A | B | E | G | H | K | P | Q | I (Staff) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 400 vs 600 | 8/63 | 9/36 | 9/11 | 0/14 | 4/46 | 4/4 | 7/56 | 9/40 | 13/69 |
| 200 vs 300 | 14/32 | 31/49 | 14/41 | 17/19 | 54/61 | 2/2 | 55/64 | 33/44 | 22/27 |

Most tablets use **both** forms (H has 4 × `400` and 42 × `600`; P 7 and 49; Q 9 and 31). A tablet preference in proportions is real, but it is not the pattern of one tablet using only one form, and the parallel swaps are not one-directional. The preference can also come from content: different tablets carry different texts, and the Staff is repetitive.

## Test 2 — context outside the parallel passages

Cosine similarity of left- and right-neighbour distributions, compared with frequency-matched random sign pairs.

| Pair | Tokens X / Y | Cosine | JSD | Reference pairs (factor) | Reference median | Percentile | p_high | p_low | Label |
| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | --- |
| 400/600 | 67 / 267 | 0.544 | 0.513 | 732 (×2) | 0.332 | 0.954 | 0.048 | 0.954 | high overlap |
| 4xx/6xx | 109 / 769 | 0.723 | 0.363 | 86 (×2) | 0.353 | 1.000 | 0.011 | 1.000 | high overlap |
| 200/300 | 207 / 95 | 0.399 | 0.540 | 566 (×2) | 0.358 | 0.613 | 0.388 | 0.614 | mid overlap |
| 2xx/3xx | 922 / 709 | 0.836 | 0.210 | 42 (×4) | 0.473 | 1.000 | 0.023 | 1.000 | high overlap |

Including the parallel text gives the same labels (400/600 cosine 0.624; 200/300 0.392).

Distinct neighbour preferences (share differing by a factor of 3 or more, at least 5 occurrences): 400/600 has several, mostly contexts that `600` has and `400` lacks (`001`, `004`, `070`, `071` on the left), which is expected partly because `600` is four times as common. 200/300 has clear ones: `300` follows `040` 12 times and `200` never does; `200` is next to `200` 15 times on the left and 15 on the right, `300` once and never; `200` is followed by `076` 10 times, `300` once.

Caveat on the series references: 2xx and 3xx together are so frequent (1,256 and 953 tokens) that no single signs match them within ×2 or ×3; the factor widened to ×4 and the 42 reference pairs are pairs of the commonest signs (`001`, `002`, `003`, `076` and the like). That comparison is weak.

## Test 3 — ligature position and marker adjacency

| Pair | Tokens X / Y | Profile X (solo/initial/medial/final) | Profile Y | TVD | p_lig | Different profile? |
| --- | --- | --- | --- | ---: | ---: | --- |
| 400/600 | 81 / 342 | 48/26/1/6 | 223/76/4/39 | 0.099 | 0.156 | no |
| 4xx/6xx | 128 / 925 | 78/42/1/7 | 630/216/6/73 | 0.096 | 0.051 | no |
| 200/300 | 311 / 112 | 111/156/22/22 | 33/72/4/3 | 0.141 | 0.022 | no (TVD < 0.20) |
| 2xx/3xx | 1256 / 953 | 698/397/52/109 | 458/426/16/53 | 0.131 | 0.0001 | no (TVD < 0.20) |

The head signs differ detectably in ligature position (`300` and the 3xx series stand at the start of a ligature more often), but the difference is modest, below the frozen 0.20 size bar, and both forms occur in every position. That is not a complementary positional split.

Marker adjacency (share of tokens with `076`, `200` or `999` as left or right neighbour):

| Pair | 076: X / Y (Holm p) | 200: X / Y (Holm p) | 999: X / Y (Holm p) |
| --- | --- | --- | --- |
| 400/600 | 0.037 / 0.079 (0.69) | 0.074 / 0.073 (1.00) | 0.000 / 0.006 (1.00) |
| 4xx/6xx | 0.094 / 0.102 (1.00) | 0.047 / 0.039 (1.00) | 0.023 / 0.018 (1.00) |
| 200/300 | 0.077 / 0.027 (0.14) | 0.148 / 0.009 (0.0009) | 0.010 / 0.000 (0.56) |
| 2xx/3xx | 0.086 / 0.072 (0.27) | 0.070 / 0.020 (0.0003) | 0.013 / 0.005 (0.15) |

400 and 600 sit next to the markers at the same rates. 200 sits next to 200 far more than 300 does, which is one of the distinct preferences behind "leaning class".

## How the rule was applied

- **400/600:** Test 1 bidirectional, not directional. Ligature profile not different. Context overlap high. Rule 4 → (c) free/functional. The series 4xx/6xx gives the same letter.
- **200/300:** Test 1 underpowered (1 event), so not directional. Ligature profile not different under the size bar. Context overlap mid, with distinct preferences. Rule 5 → (c) free/functional, leaning class. The series 2xx/3xx gives (c) free/functional; same letter, so no mixed flag.
- 1b (tablet-conditioned proportions) is supporting only, by the protocol, and does not change the letters.

## Limits

- **Small swap counts.** 9 events for 400/600, 1 for exact 200/300. Test 1 has little power; "not directional" means no strong direction was found, not that none exists. G–K is one-sided for the bird series.
- **Scribes are not known.** Tablets stand in for scribes, and one tablet may have had more than one hand.
- **Barthel numbering.** Stems follow Barthel's classes. 400 and 600 differ by a head shape in his catalog (open mouth vs beak), but there are no sign images in this pipeline, so the shapes themselves were not compared.
- **Distributions cannot separate free allographs from a class of distinct signs that share slots.** Both predict shared contexts. What would separate them: sign images (same outline or not), and whether the swaps preserve or change repeated formulas.
- **Copies.** H, P and Q copy one another; locus merging removes double counting in Test 1, but most swap events are inside that family.
- **Reference pairs** for the head series are poorly matched (see Test 2).
- The findings of Rounds 2–7 are unchanged.
