"""Round 7B: a copy-process null for the bird-sign swaps.

The protocol is frozen in `docs/decipherment/round7b_copy_null_protocol.md` (local commit before any null
was simulated). This module implements that protocol and nothing else. No message is
simulated and no sign class is given a preference: the substitution kernels see only
corpus frequencies and Barthel hundreds. `MockProvider` is not needed; no network, no paid API.

    python -m decipherment.round7b_copy_null            # full run (about 20 minutes on 8 cores)
    python -m decipherment.round7b_copy_null --quick    # tiny run for a smoke test, writes nothing
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
import multiprocessing as mp
import random
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from decipherment import retest as R
from decipherment.round4_tracka import class_of
from decipherment.track_c_parallels import smith_waterman
from decipherment.transcription import BASELINE_CSV, read_csv

REPO_ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_PATH = REPO_ROOT / "docs" / "decipherment" / "round7b_copy_null_protocol.md"
OUT_JSON = REPO_ROOT / "data" / "decipherment" / "round7b_copy_null.json"
OUT_MD = REPO_ROOT / "docs" / "decipherment" / "round7b_copy_null.md"

GATE = 0.05
N_TEST = 4000
N_CAL = 40
N_VALID = 400
N_REQUIRED = 600
N_SENS = 1000
TOLERANCE = 0.02
# Bisection brackets: the simulated mismatch and gap counts rise with eps and q only up to
# about eps 0.2 and fall once copies stop aligning, so the search stays in the rising range.
EPS_MAX = 0.2
Q_MAX = 0.3
RHO = 0.5
SEED_CAL, SEED_VALID, SEED_K1, SEED_K2, SEED_K3, SEED_REQ, SEED_SENS = 7021, 7022, 7023, 7024, 7025, 7026, 7027
KAPPA_GRID = (1, 2, 4, 8, 16, 32, 64, 128, 256, 512)
LAMBDA_GRID = (0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0)
B_GRID = (1, 2, 4, 8, 16, 32)


def hundred(sign: str) -> int:
    return int(sign) // 100


def is_46(a: str, b: str) -> bool:
    return {hundred(a), hundred(b)} == {4, 6}


# ------------------------------------------------------------------ context


class Context:
    """Everything the simulation needs, built once from the CSV."""

    def __init__(self) -> None:
        corpus = read_csv(BASELINE_CSV)
        run = R._parallel_run(corpus, True)
        self.sides = {name: tuple(text.signs) for name, text in run["sides"].items()}
        self.passages = [p for p in run["passages"] if p["significant"]]
        # Three stored passages end at the last index + 1 (the Round 4A slice
        # [start:end+1] ignores that); clamp to the text length the same way.
        self.slices = [
            (p["left"]["side"], p["left"]["start"], min(p["left"]["end"] + 1, len(self.sides[p["left"]["side"]])),
             p["right"]["side"], p["right"]["start"], min(p["right"]["end"] + 1, len(self.sides[p["right"]["side"]])))
            for p in self.passages
        ]
        freq: Counter[str] = Counter(s for seq in self.sides.values() for s in seq)
        self.freq = freq
        self.signs = sorted(s for s in freq if s.isdigit())
        self.f = {s: freq[s] for s in self.signs}
        rows = corpus_rows(corpus)
        flagged = sum(1 for r in rows if "?" in r.get("uncertainty", ""))
        self.tau = flagged / len(rows)
        self.tau_rows = (flagged, len(rows))
        lig = Counter(r["sign"] for r in rows if r.get("join") and r["sign"] in self.f)
        self.lig_signs = sorted(lig)
        self.lig_cum = _cum([lig[s] for s in self.lig_signs])
        self.all_cum = _cum([self.f[s] for s in self.signs])
        self._skeleton()

    # Skeleton: loci, structural gap tokens, covered tokens.
    def _skeleton(self) -> None:
        parent: dict[tuple[str, int], tuple[str, int]] = {}

        def find(x):
            while parent.setdefault(x, x) != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        paired: set[tuple[str, int]] = set()
        gap_seen: set[tuple[str, int]] = set()
        for ls, l0, l1, rs, r0, r1 in self.slices:
            for a, b, li, ri in align_indices(self.sides[ls][l0:l1], self.sides[rs][r0:r1], ls, l0, rs, r0):
                if a is not None and b is not None:
                    x, y = (ls, li), (rs, ri)
                    paired.update((x, y))
                    parent[find(x)] = find(y)
                else:
                    gap_seen.add((ls, li) if a is not None else (rs, ri))
        self.structural_gap = gap_seen - paired
        covered: dict[str, set[int]] = defaultdict(set)
        for ls, l0, l1, rs, r0, r1 in self.slices:
            covered[ls].update(range(l0, l1))
            covered[rs].update(range(r0, r1))
        self.covered = {s: sorted(v) for s, v in covered.items()}
        self.cpos = {s: {old: k for k, old in enumerate(v)} for s, v in self.covered.items()}
        groups: dict[tuple[str, int], list[tuple[str, int]]] = defaultdict(list)
        for tok in paired:
            groups[find(tok)].append(tok)
        self.loci = []
        for members in groups.values():
            members.sort()
            signs = Counter(self.sides[s][i] for s, i in members)
            top = max(signs.values())
            self.loci.append((tuple((s, self.cpos[s][i]) for s, i in members), tuple(sorted(k for k, v in signs.items() if v == top))))
        self.loci.sort(key=lambda item: item[0])
        self.n_loci = len(self.loci)
        self.tokens = {s: [self.sides[s][i] for i in v] for s, v in self.covered.items()}
        self.struct = {
            s: [(s, old) in self.structural_gap for old in v] for s, v in self.covered.items()
        }
        self.cslices = [
            (ls, self.cpos[ls][l0], self.cpos[ls][l1 - 1], rs, self.cpos[rs][r0], self.cpos[rs][r1 - 1])
            for ls, l0, l1, rs, r0, r1 in self.slices
        ]


def corpus_rows(corpus) -> list[dict[str, str]]:
    from decipherment.transcription import corpus_rows as rows

    return rows(corpus)


def _cum(weights) -> list[float]:
    total = 0.0
    out = []
    for w in weights:
        total += w
        out.append(total)
    return out


def align_indices(left, right, ls_name, ls_start, rs_name, rs_start):
    """smith_waterman columns with the absolute index of each token."""
    _score, a0, _a1, b0, _b1, columns = smith_waterman(list(left), list(right))
    i, j = a0, b0
    out = []
    for a, b in columns:
        li = ls_start + i if a is not None else None
        ri = rs_start + j if b is not None else None
        if a is not None:
            i += 1
        if b is not None:
            j += 1
        out.append((a, b, li, ri))
    return out


# ------------------------------------------------------------------ statistics


def compute_stats(seqs: dict[str, Any], slices, watch: tuple[tuple[int, int], ...] = ()) -> dict[str, Any]:
    """The one function that scores observed and simulated texts alike.

    `slices` are (left side, start, end inclusive, right side, start, end inclusive).
    """
    m = x = g = x46 = xn = hn = t = t400 = cross_classified = 0
    cells: Counter[tuple[int, int]] = Counter()
    bird_cols: list[tuple[tuple[str, int], tuple[str, int]]] = []
    for ls, l0, l1, rs, r0, r1 in slices:
        left = seqs[ls][l0 : l1 + 1]
        right = seqs[rs][r0 : r1 + 1]
        if not left or not right:
            continue
        for a, b, li, ri in align_indices(left, right, ls, l0, rs, r0):
            if a is None or b is None:
                g += 1
            elif a == b:
                m += 1
            else:
                x += 1
                ha, hb = hundred(a), hundred(b)
                cell = (min(ha, hb), max(ha, hb))
                if cell == (4, 6):
                    x46 += 1
                else:
                    xn += 1
                    if ha == hb:
                        hn += 1
                if cell in watch:
                    cells[cell] += 1
                ca, cb = class_of(a), class_of(b)
                if ca is not None and cb is not None and ha != hb:
                    cross_classified += 1
                    if ca == "bird" and cb == "bird":
                        t += 1
                        bird_cols.append(((ls, li), (rs, ri)))
                        if {a, b} == {"400", "600"}:
                            t400 += 1
    return {
        "M": m, "X": x, "G": g, "X46": x46, "Xn": xn, "Hn": hn, "T": t, "T400_600": t400,
        "cross_classified": cross_classified, "T_loci": _loci(bird_cols), "cells": dict(cells),
    }


def _loci(columns) -> int:
    parent: dict[Any, Any] = {}

    def find(v):
        while parent.setdefault(v, v) != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v

    for a, b in columns:
        parent[find(a)] = find(b)
    return len({find(v) for v in list(parent)})


# ------------------------------------------------------------------ kernels


class Kernel:
    """Q(s | a) over the 630 numeric signs. Never returns the ancestor."""

    def __init__(self, ctx: Context, kind: str, pi: float = 0.0, kappa: float = 1.0, lam: float = 0.0, b: float = 1.0):
        self.ctx, self.kind, self.pi, self.kappa, self.lam, self.b = ctx, kind, pi, kappa, lam, b
        self._cache: dict[str, tuple[list[str], list[float]]] = {}
        self._same: dict[str, tuple[list[str], list[float]]] = {}

    def weights(self, a: str, s: str) -> float:
        f = self.ctx.f[s]
        if self.kind in ("K1", "K2"):
            return float(f)
        d = abs(hundred(s) - hundred(a))
        w = self.kappa if d == 0 else math.exp(-self.lam * (d - 1))
        if self.kind == "K4" and {hundred(a), hundred(s)} == {4, 6}:
            w *= self.b
        return f * w

    def prob(self, a: str, s: str) -> float:
        """Exact Q(s | a) (used by the pseudo-likelihood and by tests)."""
        if s == a:
            return 0.0
        signs, cum = self._table(a)
        base = self.ctx.f[s] if self.kind in ("K1", "K2") else self.weights(a, s)
        p = base / cum[-1]
        if self.kind == "K2" and self.pi:
            same, scum = self._same_table(a)
            q = 0.0
            if same and hundred(s) == hundred(a):
                q = self.ctx.f[s] / scum[-1]
            p = (1 - self.pi) * p + self.pi * q if same else p
        return p

    def _table(self, a: str):
        hit = self._cache.get(a)
        if hit is None:
            signs = [s for s in self.ctx.signs if s != a]
            hit = (signs, _cum([self.weights(a, s) for s in signs]))
            self._cache[a] = hit
        return hit

    def _same_table(self, a: str):
        hit = self._same.get(a)
        if hit is None:
            signs = [s for s in self.ctx.signs if s != a and hundred(s) == hundred(a)]
            hit = (signs, _cum([self.ctx.f[s] for s in signs]))
            self._same[a] = hit
        return hit

    def draw(self, a: str, rng: random.Random) -> str:
        if self.kind == "K2" and rng.random() < self.pi:
            same, scum = self._same_table(a)
            if same:
                return same[bisect.bisect(scum, rng.random() * scum[-1])]
        signs, cum = self._table(a)
        return signs[min(bisect.bisect(cum, rng.random() * cum[-1]), len(signs) - 1)]


# ------------------------------------------------------------------ one replicate


def replicate(ctx: Context, kernel: Kernel, params: dict[str, float], rng: random.Random, watch=()) -> dict[str, Any]:
    eps, q, tau, rho = params["eps"], params["q"], params["tau"], params["rho"]
    tokens = {s: list(v) for s, v in ctx.tokens.items()}
    for members, tied in ctx.loci:
        ancestor = tied[0] if len(tied) == 1 else tied[rng.randrange(len(tied))]
        for side, k in members:
            tokens[side][k] = kernel.draw(ancestor, rng) if rng.random() < eps else ancestor
    if tau:
        for side, row in tokens.items():
            for k, sign in enumerate(row):
                if rng.random() < tau:
                    row[k] = kernel.draw(sign, rng)
    seqs: dict[str, list[str]] = {}
    bef: dict[str, list[int]] = {}
    aft: dict[str, list[int]] = {}
    all_cum, signs = ctx.all_cum, ctx.signs
    lig_cum, lig_signs = ctx.lig_cum, ctx.lig_signs
    for side, row in tokens.items():
        struct = ctx.struct[side]
        out: list[str] = []
        b = [0] * len(row)
        a_ = [0] * len(row)
        skip = False
        for i, tok in enumerate(row):
            b[i] = len(out)
            if skip or struct[i]:
                skip = False
                a_[i] = len(out)
                continue
            if q and rng.random() < q:
                u = rng.random()
                if u < (1 - rho) / 2:
                    pass  # deletion
                elif u < 1 - rho:
                    out.append(tok)
                    out.append(signs[min(bisect.bisect(all_cum, rng.random() * all_cum[-1]), len(signs) - 1)])
                elif u < 1 - rho / 2:
                    out.append(tok)
                    skip = True  # ligature merge: the next token is absorbed
                else:
                    out.append(tok)
                    out.append(lig_signs[min(bisect.bisect(lig_cum, rng.random() * lig_cum[-1]), len(lig_signs) - 1)])
            else:
                out.append(tok)
            a_[i] = len(out)
        seqs[side], bef[side], aft[side] = out, b, a_
    slices = []
    for ls, l0, l1, rs, r0, r1 in ctx.cslices:
        n0, n1 = bef[ls][l0], aft[ls][l1]
        m0, m1 = bef[rs][r0], aft[rs][r1]
        slices.append((ls, n0, n1 - 1, rs, m0, m1 - 1))
    return compute_stats(seqs, slices, watch)


# ------------------------------------------------------------------ parallel batches

_CTX: Context | None = None


def _ctx() -> Context:
    global _CTX
    if _CTX is None:
        _CTX = Context()
    return _CTX


_KCACHE: dict[tuple, Kernel] = {}


def _kernel_for(ctx: Context, spec: dict[str, Any]) -> Kernel:
    key = (spec["kind"], spec.get("pi", 0.0), spec.get("kappa", 1.0), spec.get("lam", 0.0), spec.get("b", 1.0))
    if key not in _KCACHE:
        _KCACHE[key] = Kernel(ctx, *key)
    return _KCACHE[key]


def _batch(args) -> list[dict[str, Any]]:
    spec, seed, lo, hi, watch = args
    ctx = _ctx()
    kernel = _kernel_for(ctx, spec)
    out = []
    for i in range(lo, hi):
        rng = random.Random(f"{seed}-{i}")
        out.append(replicate(ctx, kernel, spec, rng, tuple(watch)))
    return out


class Runner:
    def __init__(self, processes: int | None = None) -> None:
        _ctx()
        self.pool = mp.get_context("fork").Pool(processes or min(8, mp.cpu_count()))

    def run(self, spec: dict[str, Any], seed: int, n: int, watch=()) -> list[dict[str, Any]]:
        chunk = max(1, math.ceil(n / (self.pool._processes * 2)))
        jobs = [(spec, seed, lo, min(n, lo + chunk), tuple(watch)) for lo in range(0, n, chunk)]
        out: list[dict[str, Any]] = []
        for part in self.pool.map(_batch, jobs):
            out.extend(part)
        return out

    def close(self) -> None:
        self.pool.close()
        self.pool.join()


def _mean(rows: list[dict[str, Any]], key: str) -> float:
    return sum(r[key] for r in rows) / len(rows)


# ------------------------------------------------------------------ calibration


def fit_k3(ctx: Context, observed_pairs: list[tuple[str, str]]) -> dict[str, Any]:
    pairs = [(a, b) for a, b in observed_pairs if not is_46(a, b)]
    best = None
    table = []
    for kappa in KAPPA_GRID:
        for lam in LAMBDA_GRID:
            k = Kernel(ctx, "K3", kappa=kappa, lam=lam)
            ll = sum(math.log(0.5 * (k.prob(a, b) + k.prob(b, a))) for a, b in pairs)
            table.append((kappa, lam, ll))
            if best is None or ll > best[2]:
                best = (kappa, lam, ll)
    return {"kappa": best[0], "lam": best[1], "log_likelihood": best[2], "pairs_used": len(pairs)}


def _bisect(fn, target: float, lo: float, hi: float, steps: int = 12) -> float:
    """Root of a monotone increasing fn(x) = target; stops inside the tolerance."""
    mid = (lo + hi) / 2
    for _ in range(steps):
        mid = (lo + hi) / 2
        value = fn(mid)
        if abs(value - target) <= TOLERANCE * target:
            return mid
        if value < target:
            lo = mid
        else:
            hi = mid
    return mid


def calibrate(runner: Runner, base: dict[str, Any], targets: dict[str, float], *, seed: int, n: int = N_CAL, passes: int = 3) -> dict[str, Any]:
    spec = dict(base)
    spec.setdefault("eps", 0.1)
    spec.setdefault("q", 0.05)
    log = []

    def mean(key: str, **override) -> float:
        return _mean(runner.run({**spec, **override}, seed, n), key)

    for _ in range(passes):
        spec["eps"] = _bisect(lambda v: mean("Xn", eps=v), targets["Xn"], 0.0, EPS_MAX)
        spec["q"] = _bisect(lambda v: mean("G", q=v), targets["G"], 0.0, Q_MAX)
        if spec["kind"] == "K2":
            share = targets["share"]
            spec["pi"] = _bisect(
                lambda v: (lambda rows: sum(r["Hn"] for r in rows) / max(1, sum(r["Xn"] for r in rows)))(runner.run({**spec, "pi": v}, seed, n)),
                share, 0.0, 1.0,
            )
        log.append({k: spec[k] for k in ("eps", "q", "pi") if k in spec})
    spec["calibration_passes"] = log
    return spec


def pvalue(sims: list[dict[str, Any]], key: str, observed: int) -> dict[str, Any]:
    ge = sum(1 for r in sims if r[key] >= observed)
    values = [r[key] for r in sims]
    return {
        "observed": observed, "n": len(sims), "ge": ge, "p_add_one": (ge + 1) / (len(sims) + 1),
        "sim_mean": sum(values) / len(values), "sim_max": max(values),
        "sim_distribution": {str(k): v for k, v in sorted(Counter(values).items())},
    }


def verdict(p1: float, p2: float, p3: float) -> str:
    """The frozen rule."""
    if p1 > GATE:
        return "explained by copy noise"
    if max(p2, p3) > GATE:
        return "explained by visual similarity"
    return "beyond copy noise"


# ------------------------------------------------------------------ run


def git_hash(path: Path) -> str | None:
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%H", "--", str(path)], capture_output=True, text=True, cwd=REPO_ROOT, check=True
        ).stdout.strip()
        return out or None
    except Exception:  # pragma: no cover
        return None


def observed_stats(ctx: Context, watch=()) -> dict[str, Any]:
    slices = [(ls, l0, l1 - 1, rs, r0, r1 - 1) for ls, l0, l1, rs, r0, r1 in ctx.slices]
    return compute_stats(ctx.sides, slices, watch)


def observed_mismatch_pairs(ctx: Context) -> list[tuple[str, str]]:
    pairs = []
    for ls, l0, l1, rs, r0, r1 in ctx.slices:
        for a, b, _li, _ri in align_indices(ctx.sides[ls][l0:l1], ctx.sides[rs][r0:r1], ls, l0, rs, r0):
            if a is not None and b is not None and a != b:
                pairs.append((a, b))
    return pairs


def run_round7b(*, quick: bool = False, processes: int | None = None) -> dict[str, Any]:
    global SEED_CAL, SEED_VALID, SEED_K1, SEED_K2, SEED_K3, SEED_REQ, SEED_SENS
    if quick:  # development runs never use the frozen seeds
        SEED_CAL = SEED_VALID = SEED_K1 = SEED_K2 = SEED_K3 = SEED_REQ = SEED_SENS = 999
    scale = (lambda n: max(8, n // 40)) if quick else (lambda n: n)
    ctx = _ctx()
    pairs = observed_mismatch_pairs(ctx)
    cell_counts = Counter((min(hundred(a), hundred(b)), max(hundred(a), hundred(b))) for a, b in pairs if hundred(a) != hundred(b))
    watch = tuple(sorted(c for c, n in cell_counts.items() if n >= 2))
    obs = observed_stats(ctx, watch)
    targets = {"Xn": float(obs["Xn"]), "G": float(obs["G"]), "share": obs["Hn"] / obs["Xn"]}
    k3 = fit_k3(ctx, pairs)
    runner = Runner(processes)
    try:
        common = {"tau": ctx.tau, "rho": RHO}
        specs = {
            "K1": calibrate(runner, {"kind": "K1", **common}, targets, seed=SEED_CAL, n=scale(N_CAL)),
            "K2": calibrate(runner, {"kind": "K2", "pi": 0.5, **common}, targets, seed=SEED_CAL, n=scale(N_CAL)),
            "K3": calibrate(runner, {"kind": "K3", "kappa": k3["kappa"], "lam": k3["lam"], **common}, targets, seed=SEED_CAL, n=scale(N_CAL)),
        }
        seeds = {"K1": SEED_K1, "K2": SEED_K2, "K3": SEED_K3}
        models: dict[str, Any] = {}
        k3_sims: list[dict[str, Any]] = []
        for name, spec in specs.items():
            valid = runner.run(spec, SEED_VALID, scale(N_VALID))
            sims = runner.run(spec, seeds[name], scale(N_TEST), watch)
            if name == "K3":
                k3_sims = sims
            models[name] = {
                "parameters": {k: v for k, v in spec.items() if k not in ("calibration_passes",)},
                "calibration_passes": spec["calibration_passes"],
                "validation": {
                    "n": len(valid),
                    "mean_non46_mismatch": _mean(valid, "Xn"), "target_non46_mismatch": targets["Xn"],
                    "mean_gap_columns": _mean(valid, "G"), "target_gap_columns": targets["G"],
                    "mean_match_columns": _mean(valid, "M"), "observed_match_columns": obs["M"],
                    "mean_same_hundred_share": sum(r["Hn"] for r in valid) / sum(r["Xn"] for r in valid),
                    "target_same_hundred_share": targets["share"],
                    "mean_all_mismatch": _mean(valid, "X"), "observed_all_mismatch": obs["X"],
                },
                "T": pvalue(sims, "T", obs["T"]),
                "T_loci": pvalue(sims, "T_loci", obs["T_loci"]),
                "T_400_600": pvalue(sims, "T400_600", obs["T400_600"]),
            }
        verdicts = {
            "primary_T": verdict(*(models[k]["T"]["p_add_one"] for k in ("K1", "K2", "K3"))),
            "T_loci": verdict(*(models[k]["T_loci"]["p_add_one"] for k in ("K1", "K2", "K3"))),
        }
        verdicts["summary"] = (
            verdicts["primary_T"] if verdicts["primary_T"] == verdicts["T_loci"]
            else f"mixed: T {verdicts['primary_T']}; T_loci {verdicts['T_loci']}"
        )
        # Required bird preference (descriptive).
        required = []
        for b in B_GRID:
            base = {"kind": "K4", "kappa": k3["kappa"], "lam": k3["lam"], "b": b, **common}
            spec = calibrate(runner, base, targets, seed=SEED_CAL, n=scale(N_CAL), passes=2)
            sims = runner.run(spec, SEED_REQ, scale(N_REQUIRED))
            ge = sum(1 for r in sims if r["T"] >= obs["T"])
            required.append({"b": b, "mean_T": _mean(sims, "T"), "p_T_ge_observed": ge / len(sims), "eps": spec["eps"], "q": spec["q"]})
        # Cell scan on K3.
        scan = []
        for cell in watch:
            ge = sum(1 for r in k3_sims if r["cells"].get(cell, 0) >= cell_counts[cell])
            mean = sum(r["cells"].get(cell, 0) for r in k3_sims) / len(k3_sims)
            scan.append({"cell": f"{cell[0]}xx-{cell[1]}xx", "observed": obs["cells"].get(cell, 0),
                         "k3_sim_mean": mean, "p_add_one": (ge + 1) / (len(k3_sims) + 1)})
        scan.sort(key=lambda row: row["p_add_one"])
        # Sensitivity of K3.
        sens = []
        k3_base = {"kind": "K3", "kappa": k3["kappa"], "lam": k3["lam"]}
        variants = {
            "rho=0": ({**k3_base, "tau": ctx.tau, "rho": 0.0}, True),
            "rho=1": ({**k3_base, "tau": ctx.tau, "rho": 1.0}, True),
            "tau x2": ({**k3_base, "tau": 2 * ctx.tau, "rho": RHO}, True),
            "q x2 (no recalibration)": ({**specs["K3"], "q": 2 * specs["K3"]["q"]}, False),
        }
        for label, (base, recal) in variants.items():
            spec = calibrate(runner, base, targets, seed=SEED_CAL, n=scale(N_CAL), passes=2) if recal else base
            sims = runner.run(spec, SEED_SENS, scale(N_SENS))
            ge = sum(1 for r in sims if r["T"] >= obs["T"])
            sens.append({"variant": label, "p_add_one": (ge + 1) / (len(sims) + 1), "mean_T": _mean(sims, "T"), "n": len(sims)})
    finally:
        runner.close()
    return {
        "round": "7B",
        "protocol": str(PROTOCOL_PATH.relative_to(REPO_ROOT)),
        "protocol_commit": git_hash(PROTOCOL_PATH),
        "quick": quick,
        "provider_calls": 0,
        "source": str(BASELINE_CSV.relative_to(REPO_ROOT)),
        "passages": len(ctx.passages),
        "loci": ctx.n_loci,
        "structural_gap_tokens": len(ctx.structural_gap),
        "tau": {"value": ctx.tau, "flagged_rows": ctx.tau_rows[0], "rows": ctx.tau_rows[1]},
        "rho": RHO,
        "observed": {k: v for k, v in obs.items() if k != "cells"} | {"cells": {f"{a}xx-{b}xx": n for (a, b), n in obs["cells"].items()}},
        "targets": targets,
        "k3_fit": k3,
        "models": models,
        "verdicts": verdicts,
        "required_bird_preference": required,
        "cell_scan": scan,
        "sensitivity_k3": sens,
        "adopted_readings": [],
    }


def render(result: dict[str, Any]) -> str:
    m = result["models"]
    obs = result["observed"]
    lines = [
        "# Round 7B — a copy-process null for the bird-sign swaps",
        "",
        f"**Verdict: {result['verdicts']['summary']}.**" if False else "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--processes", type=int, default=None)
    args = parser.parse_args(argv)
    result = run_round7b(quick=args.quick, processes=args.processes)
    if args.quick:
        print(json.dumps({k: result[k] for k in ("observed", "targets", "k3_fit", "verdicts")}, indent=1)[:3000])
        for name, model in result["models"].items():
            print(name, model["parameters"], model["T"]["p_add_one"], model["T"]["sim_mean"], model["validation"])
        return 0
    OUT_JSON.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    OUT_MD.write_text(render(result), encoding="utf-8")
    print(result["verdicts"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
