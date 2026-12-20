# Round 8B: does collapsing the sign inventory restore power to the sound tests?

**Short answer: collapsing restores detection, but not discrimination.** A data-driven collapse to 52 classes makes the Track 2 label call a planted Rapanui syllabary "syllabic" in 10 of 10 runs even at Barthel's ~630 sign types, where the uncollapsed label manages 0 of 10. But the same collapsed label also calls a planted *logosyllabic* script "syllabic" in 10 of 10 runs, because forcing the inventory to about 52 classes removes the inventory-size difference that Track 2 uses to tell syllabic from mixed. So the collapse gives a test that can say "looks like a syllabary or a collapsed mixed script" but cannot say which. On the real tablets, the data-driven collapse gives Track 2 "syllabic" and a syllable-like frequency profile, which under the frozen rule means only "consistent with a syllabary or a collapsed logosyllabic script". A perfect (oracle) merge, which needs the true values and so cannot be used on the tablets, does restore full discrimination (10/10 syllabary, 0/10 logosyllabic called syllabic). Nothing here is a reading; `reading` stays `None`.

Protocol, frozen in commit `980bfa4` before any real-tablet statistic was computed: [round8b_collapsed_power_protocol.md](round8b_collapsed_power_protocol.md). Code: `decipherment/round8b_collapsed_power.py`. Every replicate: `data/decipherment/round8b_collapsed_power.json`. Runtime about 6 minutes.

**Disclosure.** Before the freeze, the collapse definitions were piloted on planted corpora only (seeds 1–3). No real-tablet statistic under any collapse was computed before the protocol commit. The reported grid uses disjoint seeds (81000+).

## What was built

- **Text and layout:** as Round 7C. Even rows of the old-Rapanui running text (15,491 syllables, 49 types), cut into the 277 Barthel line lengths.
- **Planted pure syllabary:** one code per syllable.
- **Planted logosyllabic:** the same, plus a logogram for each of the 60 most frequent multi-syllable words, used 80% of the time (about 109 types clean).
- **Noise:** `clean`; `noise3` (3% misreads, 3% illegible); `light` (Round 7C light noise, about 95 types); `split` (about 630 types, Barthel-sized).
- **Grid:** 2 systems × 4 noise levels × 10 seeds.

**Collapses** (each built from the corpus itself, with no labels or scores):
- `stem`: none (baseline).
- `freq_res_52`: keep the 52 most frequent types, the rest become one `RES` class (the repo's `frequency_core_52`).
- `attach_52`: keep the 52 most frequent types as cores; assign every other type to the core whose neighbour profile it most resembles (4 rounds).
- `poz_res_51`: the repo's Pozdniakov membership rule, real tablets only (planted codes are random numbers). The unpublished Pozdniakov merge table is not in the repo and was not reconstructed.
- `oracle`: planted only; each code replaced by its true value. A ceiling.

**Statistics:** the unchanged Track 2 label, and a frequency-shape score D (positive = the top-40 frequency profile is closer to Rapanui syllables than to Rapanui words).

## Power (share of 10 planted pure-syllabary runs that pass)

| Collapse | Statistic | clean | noise3 | light | split (~630) | Shuffled false positives | Logosyllabic called "syllabic" (split) |
|---|---|---:|---:|---:|---:|---:|---:|
| stem | Track 2 | 10/10 | 10/10 | 1/10 | 0/10 | 0 | 0/10 |
| stem | frequency D | 10/10 | 10/10 | 10/10 | 0/10 | up to 85% | 0/10 |
| freq_res_52 | Track 2 | 10/10 | 10/10 | 10/10 | 0/10 | 0 | 6/10 |
| freq_res_52 | frequency D | 10/10 | 10/10 | 10/10 | 0/10 | up to 100% | 0/10 |
| attach_52 | Track 2 | 10/10 | 10/10 | 10/10 | **10/10** | 0 | **10/10** |
| attach_52 | frequency D | 10/10 | 10/10 | 10/10 | 10/10 | 100% | 10/10 |
| oracle | Track 2 | 10/10 | 10/10 | 10/10 | **10/10** | 0 | **0/10** |

Wilson 95% interval for 10/10 is 0.72–1.00; for 0/10 it is 0–0.28. With 10 seeds, the gate (≥ 80%) is met by 8/10 or better.

**Gate results at Barthel size (`split`):**
- `attach_52` + Track 2: **empowered** (10/10, shuffled false positives 0), **not discriminating** (logosyllabic text called syllabic 10/10 at every noise level).
- `oracle` + Track 2: empowered and discriminating, but unusable on real tablets.
- `freq_res_52` fails at Barthel size: lumping the tail into one `RES` class makes about 26–30% of adjacent pairs repeats of `RES`, and Track 2 calls the planted syllabary "non-linguistic" (10/10).
- `stem` fails, as in Round 7C.
- The frequency-shape statistic fails the false-positive gate everywhere it has power, because it ignores sign order: a shuffled syllabary keeps its frequency profile, so shuffled controls pass too. It is reported only as a description.

The structure-free control (planted syllabary tokens permuted across the corpus before collapsing) is labelled "non-linguistic" by Track 2 under every collapse, so the collapsed Track 2 label still needs real sign order.

## Real tablets

| Collapse | Classes | Track 2 | D | `RES` share | Three-way call | Gate status at Barthel size |
|---|---:|---|---:|---:|---|---|
| stem | 630 | mixed | −0.263 | 0 | logosyllabic/mixed | too weak to tell (Round 7C) |
| freq_res_52 | 53 | syllabic | −0.361 | 35.1% | neither | too weak to tell |
| poz_res_51 | 52 | non-linguistic | −0.406 | 46.8% | neither | not power-tested (cannot apply to planted codes) |
| attach_52 | 52 | syllabic | +0.141 | 0 | syllabic | empowered, not discriminating |

**Verdict under the frozen rule:** the only usable pair that passes the power gate (`attach_52` + Track 2) is not discriminating. Its real-tablet result, Track 2 "syllabic" with D = +0.141, therefore reads: **consistent with a pure Rapanui syllabary or with a logosyllabic script whose word signs were folded into 52 classes.** It does not decide between them. The uncollapsed "mixed" label remains too weak to tell, as Round 7C found.

For description only: under `attach_52`, the real tablets' D (+0.141) sits near the planted logosyllabic split runs (mean D about +0.13) and the planted syllabary split runs (mean about +0.14), so the frequency profile after this collapse does not separate them either. The Pozdniakov membership collapse puts 46.8% of real tokens in `RES`, and Track 2 then calls the corpus "non-linguistic"; that collapse is not Pozdniakov's allograph analysis, which needs the unpublished merge table.

## Caveats

- `attach_52` is our own construction, not a scholarly allograph list. It folds every rare type into one of 52 cores, including real logograms, which is why mixed scripts come out "syllabic".
- The oracle result shows that a *correct* allograph merge would restore discrimination. Whether any published or future merge table is close enough to correct is untested, because the full Pozdniakov table is not available here.
- The planted noise is a model of Barthel noise, not a measurement. The source and reference halves come from the same small corpus, which makes comparisons easier than on the real tablets.
- 10 seeds per cell: power estimates are coarse.
- The shuffled control permutes tokens across the whole corpus (the repo's `shuffle_lines`), not within lines as the protocol wrote; both destroy order, and the frequency statistic ignores order either way.
- No reading, sound value or meaning is claimed.
