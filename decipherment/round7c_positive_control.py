"""Round 7C: positive control for the failed sound-value tests.

A known Rapanui text is enciphered into a synthetic, rongorongo-like Barthel
corpus with a known syllabic code. The existing scoring code of four failed
tests is then run on that corpus, with its gates and nulls unchanged, to see
whether those tests can detect a code that is known to be there.

Protocol: docs/decipherment/round7c_positive_control_preregistration.md
(frozen in this repository before any score was computed; local freeze, not an
external registry). No Barthel sign is given a reading here.
"""

from __future__ import annotations

import json
import math
import random
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from decipherment.barthel_corpus import load_barthel_sides
from decipherment.inventories import encode_lines
from decipherment.metrics import frequency_alignment, inventory_at, shuffle_lines, summarize
from decipherment.old_rapanui import cv_syllables_mapped, lexicon_headwords, primary_running_lines
from decipherment.rapanui import primary_thomson_sample
from decipherment import round2_trackb as r2b
from decipherment import round4_tracke as r4e
from decipherment import round4_trackb as r4b
from decipherment.round2_tracka import _syllabary_gate
from decipherment.track2 import _public_summary, classify_writing_system, ADOPT_NULL_FRACTION

REPO_ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = REPO_ROOT / "data" / "decipherment" / "round7c_positive_control.json"

# ---- Frozen protocol constants (see the pre-registration note) ----
CONDITIONS = ("clean", "light", "split630", "mixed630")
SIZES = ("full", "half")
REPLICATES = 20
FORMULA_REPLICATES = 3
MASTER_SEED = 7300
TARGET_TYPES = 630
ILLEGIBLE_RATE = 0.0238      # 353 / 14841 Barthel stems are 000
LIGATURE_RATE = 0.30         # 3343 / 11172 Barthel groups are ligatures
LIGATURE_REVERSED = 0.25     # share of ligatures written in the other order
MERGE_SHARE = 0.10           # share of syllables whose sign Barthel lumped with another
MISREAD_RATE = 0.02          # tokens replaced by an unrelated code
LIGHT_VARIANT_LAMBDA = 1.0   # mean extra Barthel numbers per syllable, light condition
LOGOGRAM_WRITE = 0.8         # a word with a logogram is written with it this often
CALIBRATION_GRID_SPLIT = tuple(round(0.5 * i, 1) for i in range(2, 61))
CALIBRATION_GRID_MIXED = tuple(round(0.01 * i, 2) for i in range(1, 101))
CRIB_SYLLABLES = {
    "H1": ("po", "ra", "o", "ta", "u"),
    "H2": ("ma", "ra", "o", "ko", "po"),
    "H3": ("po", "ra", "o", "ko", "u"),
    "H4": ("po", "ra", "o", "ko", "ta"),
}
EXPERT_SET_SIZES = (("set5", 5), ("set3", 3), ("set1a", 1), ("set1b", 1))
TOP_SYLLABLE_POOL = 30


# ---------------------------------------------------------------- source text
def _rows_as_syllable_words() -> list[list[tuple[str, ...]]]:
    rows = []
    for row in primary_running_lines(include_elliptical=True):
        words = []
        for word in row.words:
            parsed = cv_syllables_mapped(word)
            if parsed:
                words.append(tuple(parsed))
        if words:
            rows.append(words)
    return rows


def split_source() -> tuple[list[list[tuple[str, ...]]], list[list[tuple[str, ...]]]]:
    """Even rows are enciphered; odd rows are the reference language."""
    rows = _rows_as_syllable_words()
    return rows[0::2], rows[1::2]


def barthel_template() -> list[tuple[str, int]]:
    sides = load_barthel_sides()
    template = []
    for side in sides:
        for number, line in enumerate(side.lines, start=1):
            encoded = encode_lines([list(line)], "stem", drop_illegible=False)
            n = len(encoded[0]) if encoded else 0
            if n:
                template.append((side.side, number, n))
    return template


# ---------------------------------------------------------------- cipher
class Cipher:
    def __init__(self, condition: str, syllables: list[str], word_counts: Counter, seed: int, param: float):
        rng = random.Random(seed)
        self.condition = condition
        pool = [f"{i:03d}" for i in range(1, 1000)]
        rng.shuffle(pool)
        self._pool = pool
        self.truth: dict[str, Counter] = defaultdict(Counter)  # code -> true values
        self.variants: dict[str, list[str]] = {}
        self.weights: dict[str, list[float]] = {}
        primaries = {s: self._take() for s in syllables}
        noisy = condition != "clean"
        if noisy:
            ranked = sorted(syllables)
            rng.shuffle(ranked)
            for s in ranked[: int(round(MERGE_SHARE * len(syllables)))]:
                other = rng.choice([x for x in syllables if x != s])
                primaries[s] = primaries[other]
        lam = 0.0
        if condition == "light" or condition == "mixed630":
            lam = LIGHT_VARIANT_LAMBDA
        elif condition == "split630":
            lam = param
        for s in syllables:
            extra = _poisson(rng, lam) if lam else 0
            codes = [primaries[s]] + [self._take() for _ in range(extra)]
            self.variants[s] = codes
            self.weights[s] = [1.0 / (r + 1) for r in range(len(codes))]
        self.primary = primaries
        self.logograms: dict[tuple[str, ...], str] = {}
        if condition == "mixed630":
            for word in sorted(word_counts):
                if len(word) >= 2 and rng.random() < param:
                    self.logograms[word] = self._take()
        self.noisy = noisy

    def _take(self) -> str:
        if self._pool:
            return self._pool.pop()
        self._extra = getattr(self, "_extra", 0) + 1
        return f"{999 + self._extra}"


def _poisson(rng: random.Random, lam: float) -> int:
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def encipher(cipher: Cipher, rows, template, size: str, seed: int) -> dict[str, Any]:
    """Return raw Barthel-style lines, stem lines, and per-stem truth."""
    rng = random.Random(seed + 1)
    lines_template = template if size == "full" else template[0::2]
    target = sum(n for _s, _n, n in lines_template)
    stream: list[tuple[str, str, int]] = []  # (code, true value, word id)
    word_id = 0
    start = rng.randrange(len(rows))
    index = start
    all_codes = [c for codes in cipher.variants.values() for c in codes]
    while len(stream) < target:
        for word in rows[index % len(rows)]:
            word_id += 1
            logo = cipher.logograms.get(word)
            if logo and rng.random() < LOGOGRAM_WRITE:
                stream.append((logo, "+".join(word), word_id))
                continue
            for syl in word:
                codes, weights = cipher.variants[syl], cipher.weights[syl]
                code = rng.choices(codes, weights)[0] if len(codes) > 1 else codes[0]
                if cipher.noisy and rng.random() < MISREAD_RATE:
                    code = rng.choice(all_codes + [f"{rng.randint(1, 799):03d}"])
                stream.append((code, syl, word_id))
        index += 1
    stream = stream[:target]
    raw_lines, stem_lines, truth_lines, word_lines, line_meta = [], [], [], [], []
    pos = 0
    for side, number, n in lines_template:
        chunk = stream[pos : pos + n]
        pos += n
        groups, stems, truths, wids = [], [], [], []
        i = 0
        while i < len(chunk):
            code, val, wid = chunk[i]
            if cipher.noisy and rng.random() < ILLEGIBLE_RATE:
                groups.append("000")
                i += 1
                continue
            if cipher.noisy and i + 1 < len(chunk) and rng.random() < LIGATURE_RATE:
                c2, v2, w2 = chunk[i + 1]
                pair = [(code, val, wid), (c2, v2, w2)]
                if rng.random() < LIGATURE_REVERSED:
                    pair.reverse()
                groups.append(pair[0][0] + "." + pair[1][0])
                for c, v, w in pair:
                    stems.append(c); truths.append(v); wids.append(w)
                i += 2
                continue
            groups.append(code)
            stems.append(code); truths.append(val); wids.append(wid)
            i += 1
        raw_lines.append(groups)
        stem_lines.append(stems)
        truth_lines.append(truths)
        word_lines.append(wids)
        line_meta.append((side, number))
    for code_line, val_line in zip(stem_lines, truth_lines):
        for code, val in zip(code_line, val_line):
            cipher.truth[code][val] += 1
    check = encode_lines(raw_lines, "stem")
    if check != [line for line in stem_lines if line]:
        raise RuntimeError("synthetic stems do not survive the Barthel stem encoder")
    return {
        "raw": raw_lines,
        "stems": stem_lines,
        "truth": truth_lines,
        "words": word_lines,
        "meta": line_meta,
        "tokens": sum(map(len, stem_lines)),
        "types": len({c for l in stem_lines for c in l}),
    }


def _majority(cipher: Cipher, code: str) -> str | None:
    counts = cipher.truth.get(code)
    if not counts:
        return None
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


# ---------------------------------------------------------------- calibration
def calibrate(rows, template, syllables, word_counts) -> dict[str, float]:
    """Pick the variant rate / logogram share whose full-size seed-0 inventory is nearest 630.

    Uses only the corpus inventory, never a test score.
    """
    out = {}
    for condition, grid in (("split630", CALIBRATION_GRID_SPLIT), ("mixed630", CALIBRATION_GRID_MIXED)):
        best = None
        for param in grid:
            cipher = Cipher(condition, syllables, word_counts, MASTER_SEED, param)
            types = encipher(cipher, rows, template, "full", MASTER_SEED)["types"]
            gap = abs(types - TARGET_TYPES)
            if best is None or gap < best[0]:
                best = (gap, param, types)
            if types > TARGET_TYPES + 60:
                break
        out[condition] = best[1]
        out[condition + "_types_seed0"] = best[2]
    return out


# ---------------------------------------------------------------- tests
def test_track2(corpus, cipher, syllable_sample, word_sample) -> dict[str, Any]:
    lines = corpus["stems"]
    stem = _public_summary(summarize(lines))
    shuffled = summarize(shuffle_lines(lines))
    verdict = classify_writing_system(stem, syllable_sample, word_sample, float(shuffled["h2_conditional_mle"]))
    gate = _syllabary_gate(dict(stem))
    syllable_lines = [list(l) for l in primary_thomson_sample().syllable_lines]
    alignment = frequency_alignment(lines, syllable_lines)
    adopted = (
        verdict["label"] == "syllabic"
        and alignment["cosine_null_ge_fraction"] is not None
        and float(alignment["cosine_null_ge_fraction"]) <= ADOPT_NULL_FRACTION
    )
    pairs = alignment.get("pairs", [])
    correct = sum(1 for p in pairs if _majority(cipher, p["sign"]) == p["syllable"])
    return {
        "label": verdict["label"],
        "structure_index": verdict["structure_index"],
        "ratio_to_syllables": verdict["ratio_stem_to_syllables"],
        "syllabary_gate": gate["passes"],
        "alignment_cosine_p": alignment["cosine_null_ge_fraction"],
        "alignment_adopted": adopted,
        "alignment_pairs_correct": correct,
        "alignment_pairs": len(pairs),
        "passes": verdict["label"] == "syllabic",
    }


def _windows_all(lines, assigned: set[str]):
    found = []
    for flat in lines:
        n = len(flat)
        for start in range(n):
            for width in r2b.WINDOW_LENGTHS:
                if start + width > n:
                    continue
                gram = tuple(flat[start : start + width])
                if all(s in assigned for s in gram):
                    found.append(gram)
    return tuple(found)


_CRIB_CACHE: dict[str, Any] = {}


def test_crib(corpus, cipher) -> dict[str, Any]:
    if not _CRIB_CACHE:
        open_lexicon, _forms, targets = r2b.build_lexicon(r2b.load_headwords())
        _CRIB_CACHE["open"] = open_lexicon
        _CRIB_CACHE["targets"] = targets
        _CRIB_CACHE["types"] = tuple(sorted({p for w in open_lexicon for p in w}))
    open_lexicon, targets, types = _CRIB_CACHE["open"], _CRIB_CACHE["targets"], _CRIB_CACHE["types"]
    out = {}
    for name, syls in CRIB_SYLLABLES.items():
        missing = [s for s in syls if s not in cipher.primary]
        codes = [cipher.primary.get(s) for s in syls]
        if missing or len(set(codes)) < len(codes):
            out[name] = {"scored": False, "why": "a crib syllable has no sign or two share one sign", "passes": False}
            continue
        relabel = dict(zip(codes, r2b.SIGNS))
        lines = [[relabel.get(c, "x") for c in l] for l in corpus["stems"]]
        windows = _windows_all(lines, set(r2b.SIGNS))
        assignment = dict(zip(r2b.SIGNS, syls))
        crib = sum(r2b._score_windows(windows, assignment, targets).values())
        opn = sum(r2b._score_windows(windows, assignment, open_lexicon).values())
        open_random, crib_random = r2b._random_scores(windows, types, open_lexicon, targets)
        crib_perm = r2b._permutation_null(windows, syls, crib, targets)
        crib_rand = r2b._null_from_scores(crib, crib_random)
        out[name] = {
            "scored": True,
            "windows": len(windows),
            "crib_hits": crib,
            "open_hits": opn,
            "crib_permutation_p": crib_perm.ge / crib_perm.trials,
            "crib_random_p": crib_rand.ge / crib_rand.trials,
            "passes": bool(crib_perm.survives and crib_rand.survives),
        }
    return out


def build_reference_language(ref_rows) -> r4e.Language:
    words, formulas, syl_types = set(), set(), set()
    phrases = {w: set() for w in r4e.PHRASE_DRAW_WORDS}
    for row in ref_rows:
        buffer = list(row)
        for w in buffer:
            words.add(w); syl_types.update(w)
        r4e._add_sequence(buffer, formulas, phrases)
    for item in lexicon_headwords():
        parsed = cv_syllables_mapped(item.word)
        if parsed:
            words.add(tuple(parsed)); syl_types.update(parsed)
    by_length = defaultdict(list)
    for shape in sorted(words):
        if len(shape) >= 2:
            by_length[len(shape)].append(shape)
    return r4e.Language(
        words=frozenset(s for s in words if len(s) >= 2),
        formulas=frozenset(formulas),
        syllables=tuple(sorted(syl_types)),
        words_by_length={k: tuple(v) for k, v in by_length.items()},
        phrases_by_count={k: tuple(sorted(v)) for k, v in phrases.items()},
    )


def _line_texts(corpus):
    out = []
    for (side, number), stems in zip(corpus["meta"], corpus["stems"]):
        out.append(r2b.LineText(side, number, tuple(stems), tuple((s,) for s in stems)))
    return tuple(out)


def test_expert(corpus, cipher, language, seed) -> dict[str, Any]:
    rng = random.Random(seed + 2)
    lines = _line_texts(corpus)
    counts = Counter(c for l in corpus["stems"] for c in l)
    syl_rank = sorted(cipher.primary, key=lambda s: -counts.get(cipher.primary[s], 0))
    pool = [s for s in syl_rank[:TOP_SYLLABLE_POOL] if list(cipher.primary.values()).count(cipher.primary[s]) == 1]
    logo_pool = sorted(
        (w for w, c in cipher.logograms.items() if counts.get(c, 0) >= 10 and w in language.words),
        key=lambda w: "+".join(w),
    )
    rows, p_worse = [], []
    used: set[str] = set()
    for set_id, k in EXPERT_SET_SIZES:
        values = []
        use_logo = cipher.condition == "mixed630" and set_id != "set3" and len(logo_pool) >= k
        if use_logo:
            picks = rng.sample([w for w in logo_pool if cipher.logograms[w] not in used], k)
            for w in picks:
                code = cipher.logograms[w]
                used.add(code)
                values.append(r4e.Value(code, ("".join(w),), tuple(w), "oracle logogram", "oracle"))
        else:
            avail = [s for s in pool if cipher.primary[s] not in used]
            for s in rng.sample(avail, k):
                code = cipher.primary[s]
                used.add(code)
                values.append(r4e.Value(code, (s,), (s,), "oracle syllable", "oracle"))
        item = r4e.ProposalSet(set_id, "oracle", "synthetic", True, "true values", tuple(values))
        scored = r4e._score_set(item, lines, language)
        rows.append({
            "set_id": set_id,
            "kind": "logogram" if use_logo else "syllable",
            "values": k,
            "observed": scored["observed"]["primary"],
            "spans": scored["observed"]["spans"],
            "shuffle_p": scored["shuffle"]["p"],
            "random_p": scored["random"]["p"],
            "worse_p": scored["worse_p"],
        })
        p_worse.append((set_id, scored["worse_p"]))
    holm = r4e.holm(p_worse)
    for row in rows:
        row["holm"] = holm[row["set_id"]]
        row["passes"] = bool(
            row["observed"] > 0 and row["shuffle_p"] <= r4e.ADOPT_FRACTION
            and row["random_p"] <= r4e.ADOPT_FRACTION and row["holm"] <= r4e.ADOPT_FRACTION
        )
    return {"sets": rows, "any_pass": any(r["passes"] for r in rows)}


GT_TABLETS = frozenset("HPQ")


def test_formula(corpus, ref_rows) -> dict[str, Any]:
    """Oracle word segmentation of the H/P/Q-labelled synthetic lines."""
    gt_lines, all_counts = [], Counter()
    for (side, _n), stems, wids in zip(corpus["meta"], corpus["stems"], corpus["words"]):
        units, current, last = [], [], None
        for code, wid in zip(stems, wids):
            if wid != last and current:
                units.append(tuple(current)); current = []
            current.append(code); last = wid
        if current:
            units.append(tuple(current))
        all_counts.update(units)
        if side[0] in GT_TABLETS:
            gt_lines.append(units)
    gt_counts = Counter(u for l in gt_lines for u in l)
    families = {k: [] for k in ("all_recurring", "monosign", "multisign", "gt_only", "also_outside", "ends_076", "marker_095")}
    for unit, c in sorted(gt_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        if c < 2:
            continue
        uid = "+".join(unit)
        families["all_recurring"].append(uid)
        families["monosign" if len(unit) == 1 else "multisign"].append(uid)
        families["gt_only" if all_counts[unit] == c else "also_outside"].append(uid)
    sign_lines = [["+".join(u) for u in l] for l in gt_lines]
    word_lines = [["".join(w) for w in row] for row in ref_rows]
    matches = r4b._run_matches(sign_lines, families, word_lines)
    formula = bool(matches["any_match"] or matches["productivity"]["match"])
    return {
        "units": sum(map(len, sign_lines)),
        "recurring_types": len(families["all_recurring"]),
        "pairs_matching": sum(1 for r in matches["pairs"] if r["match"]),
        "zipf_gap": None if matches["zipf"].get("sign_units_floor4") is None or matches["zipf"].get("formulas") is None
        else abs(matches["zipf"]["sign_units_floor4"] - matches["zipf"]["formulas"]),
        "productivity_match": bool(matches["productivity"]["match"]),
        "passes": formula,
    }


# ---------------------------------------------------------------- driver
def _wilson(k: int, n: int) -> list[float]:
    if n == 0:
        return [0.0, 1.0]
    z, p = 1.96, k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 3), round(min(1.0, c + h), 3)]


def run(replicates: int = REPLICATES, formula_replicates: int = FORMULA_REPLICATES, write: bool = True) -> dict[str, Any]:
    t0 = time.time()
    src_rows, ref_rows = split_source()
    template = barthel_template()
    word_counts = Counter(w for row in src_rows for w in row)
    syllables = sorted({s for row in src_rows for w in row for s in w})
    params = calibrate(src_rows, template, syllables, word_counts)
    language = build_reference_language(ref_rows)
    primary = primary_thomson_sample()
    syl_sample = _public_summary(summarize([list(l) for l in primary.syllable_lines]))
    word_sample = _public_summary(summarize([list(l) for l in primary.word_lines]))
    cells = []
    for condition in CONDITIONS:
        param = params.get(condition, 0.0)
        for size in SIZES:
            reps = []
            for rep in range(replicates):
                seed = MASTER_SEED + 1000 * CONDITIONS.index(condition) + 100 * SIZES.index(size) + rep
                cipher = Cipher(condition, syllables, word_counts, seed, param)
                corpus = encipher(cipher, src_rows, template, size, seed)
                row = {
                    "seed": seed,
                    "tokens": corpus["tokens"],
                    "types": corpus["types"],
                    "track2": test_track2(corpus, cipher, syl_sample, word_sample),
                    "crib": test_crib(corpus, cipher),
                    "expert": test_expert(corpus, cipher, language, seed),
                }
                if rep < formula_replicates:
                    row["formula"] = test_formula(corpus, ref_rows)
                reps.append(row)
            cells.append({"condition": condition, "size": size, "param": param, "replicates": reps})
    summary = []
    for cell in cells:
        reps = cell["replicates"]
        n = len(reps)
        def frac(pred, rows=reps):
            k = sum(1 for r in rows if pred(r))
            return {"k": k, "n": len(rows), "power": round(k / len(rows), 3) if rows else None, "ci95": _wilson(k, len(rows))}
        fr = [r for r in reps if "formula" in r]
        set_power = {}
        for set_id, _k in EXPERT_SET_SIZES:
            set_power[set_id] = frac(lambda r, s=set_id: any(x["set_id"] == s and x["passes"] for x in r["expert"]["sets"]))
        summary.append({
            "condition": cell["condition"],
            "size": cell["size"],
            "param": cell["param"],
            "mean_tokens": round(sum(r["tokens"] for r in reps) / n, 1),
            "mean_types": round(sum(r["types"] for r in reps) / n, 1),
            "track2_syllabic": frac(lambda r: r["track2"]["passes"]),
            "track2_labels": dict(Counter(r["track2"]["label"] for r in reps)),
            "syllabary_gate": frac(lambda r: r["track2"]["syllabary_gate"]),
            "alignment_adopted": frac(lambda r: r["track2"]["alignment_adopted"]),
            "alignment_mean_correct_of_30": round(sum(r["track2"]["alignment_pairs_correct"] for r in reps) / n, 2),
            "crib_any_adopted": frac(lambda r: any(h.get("passes") for h in r["crib"].values())),
            "crib_by_map": {h: frac(lambda r, h=h: r["crib"][h].get("passes", False)) for h in CRIB_SYLLABLES},
            "crib_mean_hits": {h: round(sum(r["crib"][h].get("crib_hits", 0) for r in reps) / n, 2) for h in CRIB_SYLLABLES},
            "expert_any_adopted": frac(lambda r: r["expert"]["any_pass"]),
            "expert_by_set": set_power,
            "formula_any_match": frac(lambda r: r["formula"]["passes"], fr),
        })
    result = {
        "track": "round7c_positive_control",
        "reading": None,
        "protocol_doc": "docs/decipherment/round7c_positive_control_preregistration.md",
        "source": {
            "enciphered_rows": len(src_rows),
            "enciphered_syllables": sum(len(w) for row in src_rows for w in row),
            "reference_rows": len(ref_rows),
            "reference_syllables": sum(len(w) for row in ref_rows for w in row),
            "syllable_types": len(syllables),
        },
        "calibration": params,
        "constants": {
            "replicates": replicates, "formula_replicates": formula_replicates, "master_seed": MASTER_SEED,
            "illegible_rate": ILLEGIBLE_RATE, "ligature_rate": LIGATURE_RATE, "ligature_reversed": LIGATURE_REVERSED,
            "merge_share": MERGE_SHARE, "misread_rate": MISREAD_RATE, "light_variant_lambda": LIGHT_VARIANT_LAMBDA,
            "logogram_write": LOGOGRAM_WRITE, "target_types": TARGET_TYPES,
        },
        "summary": summary,
        "cells": cells,
        "seconds": round(time.time() - t0, 1),
    }
    if write:
        JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
        JSON_PATH.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    import sys
    reps = int(sys.argv[1]) if len(sys.argv) > 1 else REPLICATES
    frep = int(sys.argv[2]) if len(sys.argv) > 2 else FORMULA_REPLICATES
    res = run(reps, frep)
    print(json.dumps(res["summary"], indent=1))
