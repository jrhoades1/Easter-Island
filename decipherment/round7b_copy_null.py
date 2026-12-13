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
    rates = params.get("rates")  # Addendum A: per-hundred variation multipliers
    tokens = {s: list(v) for s, v in ctx.tokens.items()}
    for members, tied in ctx.loci:
        ancestor = tied[0] if len(tied) == 1 else tied[rng.randrange(len(tied))]
        e = eps * rates[hundred(ancestor)] if rates else eps
        for side, k in members:
            tokens[side][k] = kernel.draw(ancestor, rng) if rng.random() < e else ancestor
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


SEED_POST = 7028
SHRINK = 20
B_SATURATION = (64, 128, 256, 512, 10000)


def hundred_rates(ctx: Context) -> dict[str, Any]:
    """Addendum A: per-hundred variation multipliers from the observed non-{4,6} mismatches."""
    columns: Counter[int] = Counter()
    mismatches: Counter[int] = Counter()
    for ls, l0, l1, rs, r0, r1 in ctx.slices:
        for a, b, _li, _ri in align_indices(ctx.sides[ls][l0:l1], ctx.sides[rs][r0:r1], ls, l0, rs, r0):
            if a is None or b is None:
                continue
            for h in {hundred(a), hundred(b)}:
                columns[h] += 1
                if a != b and not is_46(a, b):
                    mismatches[h] += 1
    # Each column is counted once per hundred present, so the overall rate uses distinct columns.
    total_columns = sum(
        1 for ls, l0, l1, rs, r0, r1 in ctx.slices
        for a, b, _li, _ri in align_indices(ctx.sides[ls][l0:l1], ctx.sides[rs][r0:r1], ls, l0, rs, r0)
        if a is not None and b is not None
    )
    total_mismatch = sum(
        1 for ls, l0, l1, rs, r0, r1 in ctx.slices
        for a, b, _li, _ri in align_indices(ctx.sides[ls][l0:l1], ctx.sides[rs][r0:r1], ls, l0, rs, r0)
        if a is not None and b is not None and a != b and not is_46(a, b)
    )
    mean = total_mismatch / total_columns
    rates = [((mismatches[h] + SHRINK * mean) / (columns[h] + SHRINK)) / mean for h in range(10)]
    return {
        "rates": rates,
        "columns_by_hundred": {str(h): columns[h] for h in range(10)},
        "non46_mismatch_by_hundred": {str(h): mismatches[h] for h in range(10)},
        "overall_rate": mean,
    }


def run_posthoc(processes: int | None = None) -> dict[str, Any]:
    """Addendum A. Reads the frozen results, adds a clearly labelled post-hoc block."""
    ctx = _ctx()
    frozen = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    obs = frozen["observed"]
    targets = frozen["targets"]
    pairs = observed_mismatch_pairs(ctx)
    k3 = frozen["k3_fit"]
    het = hundred_rates(ctx)
    rates = tuple(het["rates"])
    common = {"tau": ctx.tau, "rho": RHO, "rates": rates}
    runner = Runner(processes)
    models: dict[str, Any] = {}
    try:
        bases = {
            "K1H": {"kind": "K1", **common},
            "K2H": {"kind": "K2", "pi": 0.5, **common},
            "K3H": {"kind": "K3", "kappa": k3["kappa"], "lam": k3["lam"], **common},
        }
        for name, base in bases.items():
            spec = calibrate(runner, base, targets, seed=SEED_CAL, n=N_CAL)
            sims = runner.run(spec, SEED_POST, N_TEST)
            valid = runner.run(spec, SEED_VALID, N_VALID)
            models[name] = {
                "parameters": {k: v for k, v in spec.items() if k not in ("calibration_passes", "rates")},
                "validation": {
                    "mean_non46_mismatch": _mean(valid, "Xn"), "target_non46_mismatch": targets["Xn"],
                    "mean_gap_columns": _mean(valid, "G"), "target_gap_columns": targets["G"],
                    "mean_same_hundred_share": sum(r["Hn"] for r in valid) / sum(r["Xn"] for r in valid),
                    "mean_match_columns": _mean(valid, "M"),
                },
                "T": pvalue(sims, "T", obs["T"]),
                "T_loci": pvalue(sims, "T_loci", obs["T_loci"]),
                "T_400_600": pvalue(sims, "T400_600", obs["T400_600"]),
            }
        verdict_h = verdict(*(models[k]["T"]["p_add_one"] for k in ("K1H", "K2H", "K3H")))
        verdict_h_loci = verdict(*(models[k]["T_loci"]["p_add_one"] for k in ("K1H", "K2H", "K3H")))
        saturation = []
        for label, extra in (("uniform", {}), ("heterogeneous", {"rates": rates})):
            for b in B_SATURATION:
                base = {"kind": "K4", "kappa": k3["kappa"], "lam": k3["lam"], "b": b, "tau": ctx.tau, "rho": RHO, **extra}
                spec = calibrate(runner, base, targets, seed=SEED_CAL, n=N_CAL, passes=2)
                sims = runner.run(spec, SEED_POST, N_REQUIRED)
                ge = sum(1 for r in sims if r["T"] >= obs["T"])
                saturation.append({
                    "variation": label, "b": b, "mean_T": _mean(sims, "T"), "max_T": max(r["T"] for r in sims),
                    "p_T_ge_observed": ge / len(sims), "mean_T_loci": _mean(sims, "T_loci"), "eps": spec["eps"],
                })
    finally:
        runner.close()
    bird_loci = [
        (members, tied) for members, tied in ctx.loci
        if any(hundred(t) in (4, 6) for t in tied)
    ]
    ceiling = {
        "loci_total": ctx.n_loci,
        "loci_with_4xx_or_6xx_ancestor": len(bird_loci),
        "mean_members_in_those_loci": sum(len(m) for m, _ in bird_loci) / max(1, len(bird_loci)),
        "member_tokens_in_those_loci": sum(len(m) for m, _ in bird_loci),
    }
    return {
        "label": "POST-HOC (Addendum A): written after the frozen run was read. Cannot change the frozen verdict.",
        "heterogeneity": het,
        "models": models,
        "verdict_rule_applied_to_H_models": {"primary_T": verdict_h, "T_loci": verdict_h_loci},
        "saturation": saturation,
        "hot_spot_ceiling": ceiling,
    }


def _p(x: float) -> str:
    return f"{x:.5f}" if x < 0.001 else f"{x:.4f}" if x < 0.1 else f"{x:.3f}"


def render(result: dict[str, Any]) -> str:
    m = result["models"]
    o = result["observed"]
    v = result["verdicts"]
    ph = result.get("posthoc")
    maxsim = max(m[k]["T"]["sim_max"] for k in ("K1", "K2", "K3"))
    lines = [
        "# Round 7B — a copy-process null for the bird-sign swaps",
        "",
        f"**Verdict (protocol rule, frozen first): {v['summary']}.** The Round 4A count of {o['T']} bird swaps "
        f"(a 400-series sign opposite a 600-series sign in the 99 parallel passages) was reached in "
        f"{m['K1']['T']['ge']}, {m['K2']['T']['ge']} and {m['K3']['T']['ge']} of {m['K1']['T']['n']:,} simulated "
        f"copy runs under the three nulls (add-one p {_p(m['K1']['T']['p_add_one'])} each, the floor for this many runs). "
        f"The simulated runs average {m['K1']['T']['sim_mean']:.2f}, {m['K2']['T']['sim_mean']:.2f} and "
        f"{m['K3']['T']['sim_mean']:.2f} such swaps and never exceed {maxsim}. "
        "Copying with ordinary variation, no message and no bird preference does not produce this, "
        "and neither does copying that prefers signs with nearby Barthel numbers.",
        "",
        "What the verdict does and does not say: it removes the weak spot in Round 4A (the old null only asked whether class labels are "
        "random). It does not say the bird signs are one semantic class. The excess is a property of the **400↔600 pair**: those two "
        "series are swapped far more often than any generic copy process predicts, which is what you would see if they are near-"
        "allographs (a scribe or transcriber treating them as one sign), or a real class. This test cannot separate those two. "
        "Nothing here is a reading. The earlier multiple-testing adjustment (Holm 0.7186 inside the Round 5 family) answers a different "
        "question and is not replaced.",
        "",
        f"Protocol (frozen in a local commit before the run, `{(result['protocol_commit'] or '')[:12]}`, a hash from before the branch was rebased onto the merged base; the file content is identical): "
        "[round7b_copy_null_protocol.md](round7b_copy_null_protocol.md). Code: `decipherment/round7b_copy_null.py`. "
        "Numbers: `data/decipherment/round7b_copy_null.json`. Provider calls: 0.",
        "",
        "## What was observed (same count as Round 4A)",
        "",
        f"- Source: `{result['source']}`, {result['passages']} passages, realigned with the Round 4A scorer: "
        f"{o['M']:,} match columns, {o['X']} mismatch columns, {o['G']} gap columns.",
        f"- **T = {o['T']}** bird swaps (both signs bird, different hundreds; every one is 400–409 opposite 600–699). "
        f"Exactly `400` opposite `600`: {o['T400_600']}. {o['cross_classified']} cross-hundred mismatch columns have a class on both sides, so {o['T']}/{o['cross_classified']} = {o['T']/o['cross_classified']:.3f}.",
        f"- **T_loci = {o['T_loci']}**: the same swaps after merging columns that share a token. H, P and Q are copies of one another, so "
        f"one real change is seen twice (H–P and H–Q). {o['T_loci']} is the independent count.",
        f"- {result['loci']:,} loci (sets of tokens aligned together); {result['structural_gap_tokens']} tokens that are only ever in gap columns were dropped so the simulation makes its own insertions and deletions.",
        "",
        "## The copy process",
        "",
        "For each locus the ancestor is the commonest real sign. Every copy keeps it or, with probability ε, takes a different sign drawn from a "
        "kernel. Each token also has a transcription error (probability τ = "
        f"{result['tau']['value']:.4f}, the share of CSV rows marked `?`: {result['tau']['flagged_rows']} of {result['tau']['rows']:,}), and an insertion, deletion, "
        "ligature-merge or ligature-split event (probability q). The simulated passages are realigned with the same scorer and counted by the same function as the real ones. "
        "No kernel mentions a pictured class.",
        "",
        "| Null | Substitution draws | Fitted without the bird cell |",
        "| --- | --- | --- |",
        "| K1 | by corpus frequency only | none |",
        f"| K2 | with probability π = {m['K2']['parameters']['pi']:.3f} from the same Barthel hundred, else by frequency | π matched to the share of same-hundred mismatches ({result['targets']['share']:.3f}) |",
        f"| K3 | by frequency × a weight that falls with the distance between hundreds | κ = {result['k3_fit']['kappa']}, λ = {result['k3_fit']['lam']} by pseudo-likelihood on {result['k3_fit']['pairs_used']} non-{{4,6}} mismatch pairs |",
        "",
        "## Calibration and check",
        "",
        "ε and q were tuned so the simulated count of mismatch columns outside the 4↔6 cell and the count of gap columns match the observed ones. "
        "The bird swaps themselves are never a target. Check on 400 fresh runs:",
        "",
        f"| Null | ε | q | non-{{4,6}} mismatches (target {result['targets']['Xn']:.0f}) | gap columns (target {result['targets']['G']:.0f}) | same-hundred share (target {result['targets']['share']:.2f}) | match columns (observed {o['M']:,}, not a target) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for k in ("K1", "K2", "K3"):
        val = m[k]["validation"]
        lines.append(
            f"| {k} | {m[k]['parameters']['eps']:.4f} | {m[k]['parameters']['q']:.4f} | {val['mean_non46_mismatch']:.1f} | {val['mean_gap_columns']:.1f} | "
            f"{val['mean_same_hundred_share']:.3f} | {val['mean_match_columns']:.0f} |"
        )
    lines += [
        "",
        "## Result",
        "",
        f"{m['K1']['T']['n']:,} simulated corpora per null. p = (runs at or above observed + 1) / (runs + 1).",
        "",
        "| Null | Statistic | Observed | Simulated mean | Simulated max | Runs ≥ observed | p |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for k in ("K1", "K2", "K3"):
        for key, label in (("T", "T (bird swaps)"), ("T_loci", "T_loci (independent loci)"), ("T_400_600", "400 opposite 600")):
            x = m[k][key]
            lines.append(f"| {k} | {label} | {x['observed']} | {x['sim_mean']:.3f} | {x['sim_max']} | {x['ge']} | {_p(x['p_add_one'])} |")
    lines += [
        "",
        "Verdict rule (frozen): copy noise if p(K1) > 0.05; else visual similarity if max(p(K2), p(K3)) > 0.05; else beyond copy noise. "
        f"T: **{v['primary_T']}**. T_loci: **{v['T_loci']}**.",
        "",
        "Sensitivity of K3 (1,000 runs each, recalibrated except where marked): "
        + "; ".join(f"{r['variant']} p {_p(r['p_add_one'])} (mean T {r['mean_T']:.2f})" for r in result["sensitivity_k3"]) + ".",
        "",
        "## How strongly would 400↔600 have to be preferred?",
        "",
        "K3 with the weight of every 4xx↔6xx swap multiplied by b (recalibrated each time; 600 runs):",
        "",
        "| b | mean T | share of runs with T ≥ 18 |",
        "| ---: | ---: | ---: |",
    ]
    for r in result["required_bird_preference"]:
        lines.append(f"| {r['b']} | {r['mean_T']:.2f} | {r['p_T_ge_observed']:.3f} |")
    lines += [
        "",
        "Even at b = 32 the process averages under two swaps. The limit is not the kernel but the number of chances: "
        "with a uniform copy-variation rate there are too few bird tokens varying at all.",
        "",
        "## Is the bird cell the only cross-hundred excess?",
        "",
        "Cells of Barthel hundreds with at least two observed mismatch columns, against the K3 runs. Several cells are looked at, so the p-values are descriptive.",
        "",
        "| Cell | Observed | K3 simulated mean | p |",
        "| --- | ---: | ---: | ---: |",
    ]
    for r in result["cell_scan"]:
        lines.append(f"| {r['cell']} | {r['observed']} | {r['k3_sim_mean']:.2f} | {_p(r['p_add_one'])} |")
    lines += [
        "",
        "The 4xx↔6xx cell has the largest excess (25 observed, including 7 columns with a non-bird 4xx sign; 0.76 expected). "
        "The 2xx↔3xx cell (human heads with and without the gaping mouth) is also far above K3, and 0xx↔1xx is above it. "
        "So signs that look alike swap across hundreds beyond what Barthel's numbering predicts, and that is the reading under which "
        "the bird swaps are least surprising. The bird cell is just the largest of them.",
    ]
    if ph:
        het = ph["heterogeneity"]
        lines += [
            "",
            "## Post-hoc check (Addendum A, written after the run above was read)",
            "",
            "Labelled post-hoc. It cannot change the verdict. It asks whether the uniform copy-variation rate made the null too weak.",
            "",
            "Per-hundred variation multipliers from the observed non-{4,6} mismatches (hundred: multiplier): "
            + ", ".join(f"{h}xx: {r:.2f}" for h, r in enumerate(het["rates"]) if het["columns_by_hundred"][str(h)] > 0) + ". "
            "The 4xx and 6xx signs vary at an ordinary rate outside their own swaps.",
            "",
            "| Null with these rates | T mean | T max | p (T) | p (T_loci) |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
        for k, mm in ph["models"].items():
            lines.append(f"| {k} | {mm['T']['sim_mean']:.3f} | {mm['T']['sim_max']} | {_p(mm['T']['p_add_one'])} | {_p(mm['T_loci']['p_add_one'])} |")
        c = ph["hot_spot_ceiling"]
        lines += [
            "",
            f"Frozen rule applied to these: T **{ph['verdict_rule_applied_to_H_models']['primary_T']}**, T_loci **{ph['verdict_rule_applied_to_H_models']['T_loci']}**.",
            "",
            "Saturation: K3 with the 4↔6 weight multiplied by b, up to 10,000 (every variation of a 4xx or 6xx sign becomes the other series). 600 runs each.",
            "",
            "| Variation | b | mean T | max T | share with T ≥ 18 |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
        for r in ph["saturation"]:
            lines.append(f"| {r['variation']} | {r['b']} | {r['mean_T']:.2f} | {r['max_T']} | {r['p_T_ge_observed']:.3f} |")
        lines += [
            "",
            f"Ceiling arithmetic: {c['loci_with_4xx_or_6xx_ancestor']} of {c['loci_total']:,} loci have a 4xx or 6xx ancestor "
            f"({c['member_tokens_in_those_loci']} member tokens, {c['mean_members_in_those_loci']:.1f} per locus). At the generic variation rate "
            "even a perfect 400↔600 preference averages about three swaps and never reached 18 in 600 runs. "
            "The real data need the 400/600 loci to vary far more often than other loci **and** to land on the other series. "
            "A near-allograph relation between 400 and 600 is exactly that, so it is the explanation this test leaves open.",
        ]
    lines += [
        "",
        "## Limits",
        "",
        "- Barthel's numbering is the only similarity information. There are no sign images in the pipeline, so a shape-specific similarity "
        "between 400 and 600 cannot be tested here. The sizes above are what such a similarity would have to explain.",
        "- The 99 passages were found with a weak null (within-side shuffle maximum 0), and 69 of them are H, P or Q against each other. "
        f"The loci handling removes the double counting, but the number of independent events is small ({o['T_loci']}).",
        "- The ancestor is a plurality vote, not a reconstructed stemma. The H–Q copy is the closest of the family; its swaps carry weight.",
        "- Ligature merges and splits cannot be separated from ordinary indels in stem encoding; they were modelled as the two kinds of indel "
        "with ρ = 0.5 and checked at ρ = 0 and 1.",
        "- The findings of Rounds 2–5 are unchanged. This round does not re-open the sound-value failures.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--posthoc", action="store_true", help="Addendum A; needs the frozen results JSON")
    parser.add_argument("--render-only", action="store_true")
    parser.add_argument("--processes", type=int, default=None)
    args = parser.parse_args(argv)
    if args.render_only:
        OUT_MD.write_text(render(json.loads(OUT_JSON.read_text(encoding="utf-8"))), encoding="utf-8")
        return 0
    if args.posthoc:
        frozen = json.loads(OUT_JSON.read_text(encoding="utf-8"))
        frozen["posthoc"] = run_posthoc(args.processes)
        OUT_JSON.write_text(json.dumps(frozen, indent=1) + "\n", encoding="utf-8")
        OUT_MD.write_text(render(frozen), encoding="utf-8")
        print(frozen["posthoc"]["verdict_rule_applied_to_H_models"])
        return 0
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
