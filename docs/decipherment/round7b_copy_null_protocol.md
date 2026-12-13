# Round 7B — a copy-process null for the bird-sign swaps (protocol, frozen before the run)

Status: **FROZEN** in a local commit before any null was simulated. The commit hash of this file is written into the results JSON. Nothing below was changed after a null result was seen. If a deviation becomes necessary it is added to the "Deviations" section at the bottom with a date and the reason; the frozen text above it is not edited.

## Question

Round 4A found that in the 99 parallel passages, 18 of the 34 cross-hundred substitutions pair two signs of one pictured class, and all 18 are bird: a 400-series sign (400–409) opposite a 600-series sign (600–699), with `400`/`600` nine times. The null was a shuffle of class labels over the classified signs that occur in mismatch columns (add-one p 0.048; adjusted to 0.7186 inside the 24-test Round 5 family). That null says "class labels are not random". It does not ask what a scribe who copies with ordinary variation and no message would produce, and it does not separate "birds are a class" from "bird signs look alike". This round builds a generative copy process that has **no message and no bird preference**, calibrated to the observed overall variation, and asks how often it produces 400↔600 swaps as numerous as observed.

## Data and the observed statistic

- Transcription: `data/decipherment/transcriptions/barthel_ceipp.csv`, stem encoding (`retest.side_texts`).
- Passages: the same ones the retest harness finds: `retest._parallel_run` on that CSV, all passages whose score exceeds the within-side shuffle maximum (99; the shuffle maximum is 0, which is why this null is weak). Each passage is realigned with the Round 4A scorer (`track_c_parallels.smith_waterman`, match +2, mismatch −1, gap −1).
- A **mismatch column** is a realigned column with two different signs and no gap. Observed: 249 mismatch columns, 1,753 match columns, 123 gap columns.
- **Primary statistic T**: the number of mismatch columns where both signs are bird (`round4_tracka.class_of`) and their hundreds digits differ. That is the Round 4A gate count (18; every one is a 4xx–6xx pair, so it equals the count of 400–409 opposite 600–699).
- **Secondary statistics** (reported, not gating on their own):
  - T_loci: T after merging columns that share a token (one real change seen through two copy pairs is one locus). The H/P/Q family counts one change twice (H–P and H–Q), so T_loci is the fair count of independent events.
  - T_400_600: columns that are exactly `400` opposite `600`.
  - T_share: T divided by the number of cross-hundred mismatch columns where both signs have a class (Round 4A: 18/34).
- Observed values were already known from Round 4A; the pair listing was looked at while planning (that listing is why T_loci is in the plan). No simulated result existed when this was written.

## The generative process (no message)

**Skeleton.** The aligned columns of the 99 realigned passages are joined into **loci**: tokens (side, index) that sit in a column together are one locus (union–find). A locus is a set of copies of one ancestral sign. Tokens that appear only in gap columns and in no two-sided column of any passage are **structural gap tokens**; they are removed from the simulated texts (the simulation makes its own insertions and deletions). Tokens in a passage slice that the local alignment trimmed (flanks) are kept unchanged.

**Per replicate** (all draws from one seeded `random.Random`):

1. *Ancestor.* For each locus the ancestor is the most common real sign among its members; ties are broken by a draw.
2. *Copy substitution.* Each member token becomes the ancestor with probability 1−ε, otherwise a sign drawn from the kernel Q(· | ancestor) (never the ancestor itself). Members vary independently, so a change in one tablet shows up against every other member of its locus (this reproduces the H/P/Q double counting).
3. *Transcription noise.* Each token independently, with probability τ, is redrawn from Q(· | its current sign). τ is the share of rows in the CSV carrying a `?` uncertainty mark (a reading Barthel or the editors marked uncertain). It uses the same kernel as copying, so it carries no bird preference either.
4. *Insertions, deletions, ligature splits and merges.* Every token inside any passage slice independently has an event with probability q. Event types: deletion of the token (weight (1−ρ)/2); insertion of a new sign after it, drawn by corpus frequency (weight (1−ρ)/2); ligature merge, which deletes the next token (ρ/2); ligature split, which inserts after it a sign drawn from the frequency of signs that occur as a non-first element of a ligature in the CSV (ρ/2). ρ = 0.5. In stem encoding a ligature is already written as separate stems, so a merge or split shows up as an indel and the only difference between the four types is where inserted signs come from.
5. *Realign and count.* Each passage slice pair (mapped through the insertions and deletions) is realigned with the same scorer, and the statistics are computed by the same function that computes the observed ones on the real texts.

**Kernels Q(s | a)** over the 630 signs that occur in the stem texts. f(s) is the corpus count and h(s) = int(s)//100.

- **K1, frequency only.** Q ∝ f(s). No similarity of any kind.
- **K2, same-Barthel-hundred similarity.** With probability π the draw is restricted to the ancestor's own hundred (frequency-weighted); otherwise K1. Barthel's hundreds are the closest thing to a catalogue of shape families. It is the baseline version of "visually similar signs are swapped".
- **K3, graded similarity fitted without the bird cell.** Q ∝ f(s)·w(|h(s)−h(a)|), w(0) = κ, w(d) = exp(−λ(d−1)) for d ≥ 1. κ and λ are chosen by pseudo-likelihood on the observed mismatch pairs **excluding every pair whose hundreds are {4, 6}**: for a pair {a, b} the score is log of the mean of Q(b|a) and Q(a|b). Grid: κ ∈ {1, 2, 4, 8, 16, 32, 64, 128, 256, 512}, λ ∈ {0, 0.25, 0.5, 0.75, 1, 1.5, 2, 3}. The bird cell is therefore predicted, not fitted. K3 lets numerically near series (2 and 3, 3 and 4, and 4 and 6 at distance 2) swap more than far ones, as the rest of the data say they do.

K2 and K3 are the two "visual similarity" nulls. Neither uses a pictured class or any bird list. Neither has image data for the shapes; Barthel's numbering is the only similarity information, and the doc says so in the verdict.

## Calibration

Targets, taken from the observed realignment with the {4,6} cell removed from the mismatch counts, so that the bird swaps themselves never enter a target: non-{4,6} mismatch columns (249 minus the {4,6} mismatch columns), gap columns (123), and, for K2 only, the share of non-{4,6} mismatch columns whose two signs share a hundred (168 over the non-{4,6} total).

- ε (copy substitution probability) is tuned so the mean simulated non-{4,6} mismatch count equals its target; q (event rate) so the mean simulated gap count equals 123; π (K2 only) so the same-hundred share equals its target. Each is found by bisection on a mean of 40 replicates with fixed seeds (common random numbers), tolerance 2 percent, three passes over the parameters. τ and ρ are fixed as above.
- After calibration a 400-replicate validation run reports the simulated means against all targets, plus the match count (1,753), which was not a target.

## Test

- N = 4,000 replicates per null (K1, K2, K3). p = (number of replicates with T ≥ 18, plus 1) / (N + 1). The same for T_loci against its observed value and T_400_600 against 9.
- **Verdict rule (fixed now).** Let p1, p2, p3 be the primary-statistic p-values under K1, K2, K3.
  - `explained by copy noise` if p1 > 0.05.
  - Otherwise `explained by visual similarity` if max(p2, p3) > 0.05.
  - Otherwise `beyond copy noise` (p1, p2, p3 all ≤ 0.05).
  - The same rule is applied to T_loci. If the two verdicts differ, the summary says "mixed" and reports both.
- A p-value from this round is not put into the Round 5 Holm family and does not replace the 0.7186 there. It answers a different question (a better null for one cell), and it was chosen after the cell was already flagged.

## Descriptive extras (no gate)

1. **Required bird preference.** Under K3, multiply the weight of every {4xx, 6xx} swap by b ∈ {1, 2, 4, 8, 16, 32}; 600 replicates each, recalibrated each time to the same non-{4,6}-cell targets. Report mean T and P(T ≥ 18) per b, and the smallest b at which P(T ≥ 18) ≥ 0.5. This is a size, not a test: how strongly would 400↔600 have to be preferred over what numeric nearness predicts.
2. **Cell scan.** With the K3 replicates, for every unordered pair of hundreds with at least 2 observed mismatch columns, observed count vs. simulated mean and upper-tail p. If other cells (for example 2↔3, the human heads) also exceed K3, then K3's similarity proxy is too crude and the bird excess is not unique. Multiple cells are looked at, so these p-values are descriptive.
3. **Sensitivity of K3's p-value:** ρ ∈ {0, 1}; τ doubled; q doubled (without recalibration) — 1,000 replicates each, reported as p only.

## Seeds

Master 7020. Calibration 7021, validation 7022, K1 7023, K2 7024, K3 7025, required-preference 7026, cell scan reuses K3 draws, sensitivity 7027. Replicate i of a stage uses `random.Random(f"{seed}-{i}")`. Development runs used seed 999 and N ≤ 20 only, to debug code.

## Honest limits stated in advance

- Barthel's numbering is a crude proxy for shape. If a bird-specific visual similarity exists that numbering does not capture, K3 cannot represent it and the required-preference estimate (extra 1) is the only way to read it.
- The H/P/Q copy family dominates the passages (69 of 99 are H, P or Q against each other). The loci structure handles the double counting but the effective number of independent events is small.
- Ancestor = plurality over copies is not a reconstructed stemma. Ties are random.
- The test gives no information about meaning. A bird swap beyond copy noise would still not say what bird signs mean.

## Deviations

### Deviations from the frozen text, recorded before the main run finished being read

1. **Bisection brackets.** The protocol did not state them. The first development run (seed 999, 10 replicates) showed that mismatch and gap counts rise with ε and q only up to about ε 0.2 and q 0.3 and then fall (copies stop aligning), so the search is bounded at ε ≤ 0.2 and q ≤ 0.3. No frozen rule or seed changed.
2. **Passage ends.** Three stored passages end at the last index plus one; the slice is clamped to the text length, which is what the Round 4A slice `[start:end+1]` already does.
3. **Sensitivity scoping.** "q doubled (without recalibration)" was read as applying to the q variant only; the ρ and τ variants were recalibrated (ε and q) to the same targets.

## Addendum A — post-hoc robustness (written after the frozen run, before this stage ran)

The frozen run gave the verdict `beyond copy noise` (see the results doc). Its required-preference table also showed that the uniform-ε copy process cannot reach T = 18 even when the 4↔6 preference b is 32 (mean T 1.8). The reason is visible in the model: every locus gets the same copy-variation probability ε, so even a model in which every variation of a bird sign becomes the other bird series reaches only the number of bird tokens times ε. Real tablets do not vary uniformly; some sign families are variable hot spots. A null that ignores this could be unfairly weak. This addendum was therefore added **after seeing that result**; it is post-hoc, it is labelled so in the results, and it cannot change the frozen verdict. It can only say how fragile that verdict is.

- **Heterogeneous variation (model "H").** The copy-substitution probability for a locus is ε·r_h, where h is the hundred of the locus ancestor. r_h is estimated from the observed realignment without the {4,6} cell: C_h = two-sided columns with a sign in hundred h; X_h = non-{4,6} mismatch columns with a sign in h; r̄ = (total non-{4,6} mismatch columns)/(total two-sided columns); r_h = ((X_h + 20·r̄)/(C_h + 20))/r̄. (A shrinkage of 20 pseudo-columns toward the mean.) ε is recalibrated to the same targets. So hundred 4 and hundred 6 vary at the rate the rest of their behaviour shows, not at the rate of their mutual swaps.
- **Models K1H, K2H, K3H**: K1, K2, K3 with the H rates. N = 4,000 each. Seed 7028 (replicate i uses `random.Random(f"7028-{i}")`). The frozen verdict rule is applied to them too and reported as post-hoc.
- **Saturation.** K3 and K3H with b ∈ {64, 128, 256, 512, 10000} (10000 means: a bird-sign substitution goes to the other bird series whenever a 4xx or 6xx sign varies); 600 replicates each, seed 7028. Reports how large T can get at all.
- **Hot-spot bound.** For K3H with b = 10000, the number of loci whose ancestor is a 4xx or 6xx sign and the mean number of members in them, so that the reader can see the arithmetic ceiling of T.
