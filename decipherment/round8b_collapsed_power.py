"""Round 8B: does collapsing the sign inventory restore power to the sound tests?

Planted pure-syllabary and logosyllabic codes of real old-Rapanui text are
written with Barthel-style noise, collapsed by several inventory reductions,
and scored with the unchanged Track 2 label and a frequency-shape statistic.
Only a (collapse, statistic) pair that passes the pre-registered power gate is
interpreted on the real tablets.

Protocol: docs/decipherment/round8b_collapsed_power_protocol.md (frozen before
any real-tablet statistic was computed). No sign is given a reading.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from decipherment import round7c_positive_control as r7
from decipherment.barthel_corpus import load_barthel_sides
from decipherment.inventories import encode_lines, pozdniakov_barthel_stems
from decipherment.metrics import shuffle_lines, summarize
from decipherment.rapanui import primary_thomson_sample
from decipherment.track2 import _public_summary, classify_writing_system

REPO_ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = REPO_ROOT / "data" / "decipherment" / "round8b_collapsed_power.json"

SYSTEMS = ("syl", "logo")
NOISES = ("clean", "noise3", "light", "split")
REPLICATES = 10
MASTER_SEED = 81000
CORE_K = 52
ATTACH_ROUNDS = 4
LOGO_WORDS = 60
LOGO_WRITE = 0.8
SPLIT_LAMBDA = 13.5
NOISE3_MISREAD = 0.03
NOISE3_ILLEGIBLE = 0.03
SHUFFLES = 20
TOP_FREQ = 40
POWER_MIN = 0.8
FP_MAX = 0.05
LOGO_SYLLABIC_MAX = 0.2
COLLAPSES = ("stem", "freq_res_52", "attach_52", "oracle")
REAL_COLLAPSES = ("stem", "freq_res_52", "poz_res_51", "attach_52")


# ------------------------------------------------------------------ planted
def source_rows():
    src, ref = r7.split_source()
    return src, ref


def make_planted(kind: str, noise: str, seed: int, rows, template) -> dict[str, Any]:
    rng = random.Random(seed)
    sylls = sorted({s for row in rows for w in row for s in w})
    wc = Counter(w for row in rows for w in row)
    pool = [f"{i:03d}" for i in range(1, 1000)]
    rng.shuffle(pool)
    prim = {s: pool.pop() for s in sylls}
    logos: dict[tuple[str, ...], str] = {}
    logo_of_code: dict[str, str] = {}
    if kind == "logo":
        multi = sorted((w for w in wc if len(w) >= 2), key=lambda w: (-wc[w], w))
        for w in multi[:LOGO_WORDS]:
            logos[w] = pool.pop()
            logo_of_code[logos[w]] = "+" + "+".join(w)
    noisy = noise in ("light", "split")
    var = {s: [prim[s]] for s in sylls}
    if noisy:
        ranked = sorted(sylls)
        rng.shuffle(ranked)
        for s in ranked[: int(round(r7.MERGE_SHARE * len(sylls)))]:
            other = rng.choice([x for x in sylls if x != s])
            var[s] = [prim[other]]
        lam = r7.LIGHT_VARIANT_LAMBDA if noise == "light" else SPLIT_LAMBDA
        for s in sylls:
            extra = r7._poisson(rng, lam)
            var[s] = var[s] + [pool.pop() for _ in range(extra)]
    misread = r7.MISREAD_RATE if noisy else (NOISE3_MISREAD if noise == "noise3" else 0.0)
    illegible = r7.ILLEGIBLE_RATE if noisy else (NOISE3_ILLEGIBLE if noise == "noise3" else 0.0)
    all_codes = [c for v in var.values() for c in v] + list(logos.values())
    stream: list[tuple[str, str]] = []
    target = sum(n for _s, _n, n in template)
    idx = rng.randrange(len(rows))
    while len(stream) < target:
        for w in rows[idx % len(rows)]:
            if w in logos and rng.random() < LOGO_WRITE:
                stream.append((logos[w], logo_of_code[logos[w]]))
                continue
            for s in w:
                codes = var[s]
                c = rng.choices(codes, [1 / (i + 1) for i in range(len(codes))])[0] if len(codes) > 1 else codes[0]
                truth = s
                if misread and rng.random() < misread:
                    c = rng.choice(all_codes)
                    truth = "?"  # a misread token has no true value of its own
                stream.append((c, truth))
        idx += 1
    stream = stream[:target]
    lines, truths = [], []
    pos = 0
    for _side, _num, n in template:
        chunk = stream[pos : pos + n]
        pos += n
        line, tl = [], []
        for c, v in chunk:
            if illegible and rng.random() < illegible:
                continue
            line.append(c)
            tl.append(v)
        lines.append(line)
        truths.append(tl)
    return {"lines": lines, "truth": truths}


# ------------------------------------------------------------------ collapses
def _ranked(lines) -> list[str]:
    uni = Counter(x for l in lines for x in l)
    return [s for s, _ in sorted(uni.items(), key=lambda kv: (-kv[1], kv[0]))]


def freq_res_map(lines, k: int = CORE_K) -> dict[str, str]:
    uni = Counter(x for l in lines for x in l)
    core = set(_ranked(lines)[:k])
    return {s: (s if s in core else "RES") for s in uni}


def poz_res_map(lines) -> dict[str, str]:
    core = pozdniakov_barthel_stems()
    uni = Counter(x for l in lines for x in l)
    return {s: (s if s in core else "RES") for s in uni}


def _neighbour_profiles(lines, nb) -> dict[str, np.ndarray]:
    left: dict[str, Counter] = defaultdict(Counter)
    right: dict[str, Counter] = defaultdict(Counter)
    cnt = Counter(x for l in lines for x in l)
    for line, nline in zip(lines, nb):
        for i, s in enumerate(line):
            if i > 0:
                left[s][nline[i - 1]] += 1
            if i + 1 < len(line):
                right[s][nline[i + 1]] += 1
    keys = sorted({k for d in (left, right) for c in d.values() for k in c})
    ki = {k: i for i, k in enumerate(keys)}
    width = len(keys)
    out = {}
    for s in cnt:
        v = np.zeros(2 * width)
        for c, n in left[s].items():
            v[ki[c]] = n
        for c, n in right[s].items():
            v[width + ki[c]] = n
        norm = np.linalg.norm(v)
        out[s] = v / norm if norm else v
    return out


def attach_map(lines, k: int = CORE_K, rounds: int = ATTACH_ROUNDS) -> dict[str, str]:
    uni = Counter(x for l in lines for x in l)
    core = _ranked(lines)[:k]
    mapping = {s: s for s in core}
    for _ in range(rounds):
        nb = [[mapping.get(x, "RARE") for x in l] for l in lines]
        prof = _neighbour_profiles(lines, nb)
        core_here = [c for c in core if c in prof]
        new = {}
        for s in uni:
            if s in mapping and s in core:
                new[s] = s
                continue
            best = max(core_here, key=lambda c: (float(prof[c] @ prof[s]), [-ord(ch) for ch in c]))
            new[s] = best
        mapping = new
    return mapping


def oracle_map(lines, truths) -> dict[str, str]:
    by: dict[str, Counter] = defaultdict(Counter)
    for line, tl in zip(lines, truths):
        for x, v in zip(line, tl):
            by[x][v] += 1
    return {x: sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] for x, c in by.items()}


def apply_map(lines, mapping) -> list[list[str]]:
    return [[mapping.get(x, x) for x in l] for l in lines]


def purity(lines, truths, mapping) -> float | None:
    by: dict[str, Counter] = defaultdict(Counter)
    for line, tl in zip(lines, truths):
        for x, v in zip(line, tl):
            if v != "?":
                by[mapping.get(x, x)][v] += 1
    total = sum(sum(c.values()) for c in by.values())
    if not total:
        return None
    return sum(max(c.values()) for c in by.values()) / total


# ------------------------------------------------------------------ statistics
class Stats:
    def __init__(self, ref_rows):
        syl = [[s for w in row for s in w] for row in ref_rows]
        wrd = [["+".join(w) for w in row] for row in ref_rows]
        self.ref_syl = _freq_dist(syl)
        self.ref_wrd = _freq_dist(wrd)
        sample = primary_thomson_sample()
        self.syl_summary = _public_summary(summarize([list(l) for l in sample.syllable_lines]))
        self.wrd_summary = _public_summary(summarize([list(l) for l in sample.word_lines]))

    def __call__(self, lines) -> dict[str, Any]:
        lines = [l for l in lines if l]
        d = _freq_dist(lines)
        fs_syl = float(np.abs(d - self.ref_syl).sum())
        fs_wrd = float(np.abs(d - self.ref_wrd).sum())
        stem = _public_summary(summarize(lines))
        sh = summarize(shuffle_lines(lines))
        verdict = classify_writing_system(stem, self.syl_summary, self.wrd_summary, float(sh["h2_conditional_mle"]))
        label = verdict["label"]
        D = fs_wrd - fs_syl
        if label == "syllabic" and D > 0:
            three = "syllabic"
        elif label == "mixed" and D <= 0:
            three = "logosyllabic/mixed"
        else:
            three = "neither"
        pairs = sum(max(len(l) - 1, 0) for l in lines)
        rep = sum(1 for l in lines for a, b in zip(l, l[1:]) if a == b) / pairs if pairs else 0.0
        return {
            "classes": len({x for l in lines for x in l}),
            "tokens": sum(len(l) for l in lines),
            "track2": label,
            "structure_index": round(float(verdict["structure_index"]), 4),
            "fs_syl": round(fs_syl, 4),
            "fs_word": round(fs_wrd, 4),
            "D": round(D, 4),
            "h2": round(float(stem["h2_conditional_mle"]), 4),
            "repeat_rate": round(rep, 4),
            "three_way": three,
            "pass_track2": label == "syllabic",
            "pass_freq": D > 0,
        }


def _freq_dist(lines, n: int = TOP_FREQ) -> np.ndarray:
    c = Counter(x for l in lines for x in l)
    total = sum(c.values()) or 1
    vals = [k / total for _, k in c.most_common(n)]
    vals += [0.0] * (n - len(vals))
    return np.array(vals)


def wilson(k: float, n: int) -> list[float]:
    if n == 0:
        return [0.0, 1.0]
    z = 1.96
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3)]


# ------------------------------------------------------------------ real corpus
def real_lines() -> list[list[str]]:
    sides = load_barthel_sides()
    raw = [list(l) for s in sides for l in s.lines]
    return [l for l in encode_lines(raw, "stem") if l]


def collapse_real(lines, name):
    if name == "stem":
        return lines
    if name == "freq_res_52":
        return apply_map(lines, freq_res_map(lines))
    if name == "poz_res_51":
        return apply_map(lines, poz_res_map(lines))
    if name == "attach_52":
        return apply_map(lines, attach_map(lines))
    raise ValueError(name)


# ------------------------------------------------------------------ run
def run(replicates: int = REPLICATES, write: bool = True, real: bool = True) -> dict[str, Any]:
    t0 = time.time()
    rows, ref = source_rows()
    template = r7.barthel_template()
    stats = Stats(ref)
    planted = []
    for si, kind in enumerate(SYSTEMS):
        for ni, noise in enumerate(NOISES):
            for rep in range(replicates):
                seed = MASTER_SEED + 1000 * si + 100 * ni + rep
                corpus = make_planted(kind, noise, seed, rows, template)
                lines, truths = corpus["lines"], corpus["truth"]
                rec: dict[str, Any] = {"system": kind, "noise": noise, "seed": seed, "collapses": {}}
                for cname in COLLAPSES:
                    if cname == "stem":
                        mapping = {}
                    elif cname == "freq_res_52":
                        mapping = freq_res_map(lines)
                    elif cname == "attach_52":
                        mapping = attach_map(lines)
                    else:
                        mapping = oracle_map(lines, truths)
                    collapsed = apply_map(lines, mapping)
                    res = stats(collapsed)
                    res["purity"] = None if cname == "stem" else round(purity(lines, truths, mapping) or 0.0, 4)
                    if cname == "stem":
                        res["purity"] = round(purity(lines, truths, {}) or 0.0, 4)
                    # shuffled controls: permute tokens within lines after collapsing
                    sh_t2 = sh_f = 0
                    for j in range(SHUFFLES):
                        s = stats(shuffle_lines(collapsed, seed=seed * 100 + j))
                        sh_t2 += s["pass_track2"]
                        sh_f += s["pass_freq"]
                    res["shuffled_pass_track2"] = sh_t2 / SHUFFLES
                    res["shuffled_pass_freq"] = sh_f / SHUFFLES
                    rec["collapses"][cname] = res
                planted.append(rec)
    # structure-free control: tokens permuted across the corpus before collapsing
    free = []
    for ni, noise in enumerate(NOISES):
        seed = MASTER_SEED + 100 * ni
        corpus = make_planted("syl", noise, seed, rows, template)
        rng = random.Random(seed + 7)
        flat = [x for l in corpus["lines"] for x in l]
        rng.shuffle(flat)
        lines, pos = [], 0
        for l in corpus["lines"]:
            lines.append(flat[pos : pos + len(l)])
            pos += len(l)
        entry = {"noise": noise, "seed": seed}
        for cname in ("stem", "freq_res_52", "attach_52"):
            mapping = {} if cname == "stem" else (freq_res_map(lines) if cname == "freq_res_52" else attach_map(lines))
            entry[cname] = stats(apply_map(lines, mapping))
        free.append(entry)

    # power table
    power: dict[str, Any] = {}
    for cname in COLLAPSES:
        for stat, key, shkey in (("track2", "pass_track2", "shuffled_pass_track2"), ("freq", "pass_freq", "shuffled_pass_freq")):
            for noise in NOISES:
                syl = [r["collapses"][cname] for r in planted if r["system"] == "syl" and r["noise"] == noise]
                logo = [r["collapses"][cname] for r in planted if r["system"] == "logo" and r["noise"] == noise]
                k = sum(x[key] for x in syl)
                fp = sum(x[shkey] for x in syl + logo) / max(len(syl + logo), 1)
                lg = sum(x[key] for x in logo)
                n = len(syl)
                empowered = n > 0 and k / n >= POWER_MIN and fp <= FP_MAX
                discr = empowered and lg / max(len(logo), 1) <= LOGO_SYLLABIC_MAX
                power[f"{cname}|{stat}|{noise}"] = {
                    "syllabary_pass": k, "n": n, "power": round(k / n, 3) if n else None,
                    "power_wilson95": wilson(k, n),
                    "shuffled_fp": round(fp, 4),
                    "logo_called_syllabic": lg, "logo_n": len(logo),
                    "empowered": empowered, "discriminating": discr,
                }

    real_out: dict[str, Any] = {}
    if real:
        rl = real_lines()
        for cname in REAL_COLLAPSES:
            collapsed = collapse_real(rl, cname)
            res = stats(collapsed)
            sh_t2 = sh_f = 0
            for j in range(SHUFFLES):
                s = stats(shuffle_lines(collapsed, seed=99 * 100 + j))
                sh_t2 += s["pass_track2"]
                sh_f += s["pass_freq"]
            res["shuffled_pass_track2"] = sh_t2 / SHUFFLES
            res["shuffled_pass_freq"] = sh_f / SHUFFLES
            uni = Counter(x for l in collapsed for x in l)
            res["residual_share"] = round(uni.get("RES", 0) / sum(uni.values()), 4)
            real_out[cname] = res

    out = {
        "round": "8B",
        "protocol": "docs/decipherment/round8b_collapsed_power_protocol.md",
        "reading": None,
        "grid": {"systems": SYSTEMS, "noises": NOISES, "replicates": replicates, "master_seed": MASTER_SEED},
        "power": power,
        "planted": planted,
        "structure_free_control": free,
        "real": real_out,
        "runtime_seconds": round(time.time() - t0, 1),
    }
    if write:
        JSON_PATH.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--replicates", type=int, default=REPLICATES)
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    out = run(args.replicates, write=not args.no_write)
    for key, v in out["power"].items():
        print(key, v)
    for key, v in out["real"].items():
        print("real", key, {k: v[k] for k in ("classes", "track2", "D", "three_way", "residual_share")})
    print("runtime", out["runtime_seconds"])


if __name__ == "__main__":
    main()
