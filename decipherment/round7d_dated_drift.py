"""Round 7D: do the radiocarbon-old and radiocarbon-young tablets differ?

Frozen protocol: docs/decipherment/round7d_dated_drift_protocol.md.
Long shot, n(old) = 1, old-wood caveat applies. Stdlib plus numpy only; no network.

    python -m decipherment.round7d_dated_drift
"""

from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from decipherment.round7_common import REPO_ROOT, load_rows

OUT_JSON = REPO_ROOT / "data" / "decipherment" / "round7d_dated_drift.json"

SAMPLE_SIGNS = 100
N_SAMPLES = 30
N_DRAWS = 10_000
SEED = 20261213
MIN_POOL_SIGNS = 100

OLD = ("D",)
YOUNG = ("A", "B", "O", "Q")
MIDDLE = "C"
DATED_ROTATION = ("D", "A", "B", "O", "Q")

SCALAR_FEATURES = (
    "lig_rate",
    "mean_group_len",
    "r076",
    "final076",
    "variant_rate",
    "inv_rate",
    "colon_join",
    "ttr",
)
POOL_FEATURES = ("jsd", "novel")
FEATURES = SCALAR_FEATURES + POOL_FEATURES
CONTROL = "unc_rate"

KEPT_RANGES = {
    "D": "1493-1509 (Ferrara et al. 2024)",
    "A": "1862-1887 (Ferrara et al. 2024)",
    "B": "1832-1857 (Ferrara et al. 2024)",
    "O": "window 1706-1870, most likely 1830-1870 (Wieczorek et al. 2021, via round 4D catalog)",
    "Q": "1812-1836 (Horley 2021 recalibration quoted by Ferrara et al. 2024)",
    "C": "1694-1840, most probable slice 1694-1727 (Ferrara et al. 2024)",
}


def build_groups(rows: list[dict[str, str]]) -> dict[str, list[list[dict[str, str]]]]:
    """Per tablet, a list of groups; a group is the signed rows of one (side, line, position)."""
    keyed: dict[tuple[str, str, int, int], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        if row["sign"]:
            keyed[(row["tablet"], row["side"], int(row["line"]), int(row["position"]))].append(row)
    out: dict[str, list[list[dict[str, str]]]] = defaultdict(list)
    for (tablet, _side, _line, _pos), group in keyed.items():
        out[tablet].append(sorted(group, key=lambda r: int(r["slot"])))
    return out


def sign_count(groups: list[list[dict[str, str]]]) -> int:
    return sum(len(g) for g in groups)


def sample_groups(groups: list[list[dict[str, str]]], rng: random.Random) -> list[list[dict[str, str]]]:
    order = list(range(len(groups)))
    rng.shuffle(order)
    picked: list[list[dict[str, str]]] = []
    total = 0
    for idx in order:
        picked.append(groups[idx])
        total += len(groups[idx])
        if total >= SAMPLE_SIGNS:
            break
    return picked


def scalar_features(groups: list[list[dict[str, str]]]) -> dict[str, float]:
    signs = [r for g in groups for r in g]
    n = len(signs)
    joins = [r["join"] for r in signs if r["join"]]
    colons = sum(1 for j in joins if j == ":")
    return {
        "lig_rate": sum(1 for g in groups if len(g) >= 2) / len(groups),
        "mean_group_len": n / len(groups),
        "r076": sum(1 for r in signs if r["sign"] == "076") / n,
        "final076": sum(1 for g in groups if g[-1]["sign"] == "076") / len(groups),
        "variant_rate": sum(1 for r in signs if any(c.islower() for c in r["variant"])) / n,
        "inv_rate": sum(1 for r in signs if "V" in r["variant"]) / n,
        "colon_join": (colons + 0.5) / (len(joins) + 1),
        "ttr": len({r["sign"] for r in signs}) / n,
        CONTROL: sum(1 for r in signs if r["uncertainty"]) / n,
    }


def jsd_matrix(counts: np.ndarray, pool: np.ndarray) -> np.ndarray:
    """Base-2 Jensen-Shannon divergence of each row of counts against pool; both +0.5 smoothed."""
    p = counts + 0.5
    p = p / p.sum(axis=1, keepdims=True)
    q = pool + 0.5
    q = q / q.sum()
    m = 0.5 * (p + q)
    kl_p = (p * np.log2(p / m)).sum(axis=1)
    kl_q = (q * np.log2(q / m)).sum(axis=1)
    return 0.5 * (kl_p + kl_q)


def novel_share(counts: np.ndarray, pool: np.ndarray) -> np.ndarray:
    present = counts > 0
    unseen = present & (pool[None, :] == 0)
    return unseen.sum(axis=1) / present.sum(axis=1)


class TabletSamples:
    """Rarefied samples and full counts for every tablet with at least MIN_POOL_SIGNS signs."""

    def __init__(self, rows: list[dict[str, str]]):
        groups = build_groups(rows)
        self.vocab = sorted({r["sign"] for r in rows if r["sign"]})
        index = {s: i for i, s in enumerate(self.vocab)}
        self.sizes = {t: sign_count(g) for t, g in groups.items()}
        self.pool = sorted(t for t, n in self.sizes.items() if n >= MIN_POOL_SIGNS)
        self.scalar_means: dict[str, dict[str, float]] = {}
        self.counts: dict[str, np.ndarray] = {}
        self.full: dict[str, np.ndarray] = {}
        for tablet in self.pool:
            rng = random.Random(f"{SEED}-{tablet}")
            feats: dict[str, list[float]] = defaultdict(list)
            mat = np.zeros((N_SAMPLES, len(self.vocab)))
            for s in range(N_SAMPLES):
                sample = sample_groups(groups[tablet], rng)
                for name, value in scalar_features(sample).items():
                    feats[name].append(value)
                for g in sample:
                    for r in g:
                        mat[s, index[r["sign"]]] += 1
            self.scalar_means[tablet] = {k: float(np.mean(v)) for k, v in feats.items()}
            self.counts[tablet] = mat
            full = np.zeros(len(self.vocab))
            for g in groups[tablet]:
                for r in g:
                    full[index[r["sign"]]] += 1
            self.full[tablet] = full

    def pool_value(self, tablet: str, others: tuple[str, ...], name: str) -> float:
        pool = sum(self.full[o] for o in others)
        if name == "jsd":
            return float(jsd_matrix(self.counts[tablet], pool).mean())
        return float(novel_share(self.counts[tablet], pool).mean())

    def raw_diffs(self, old: tuple[str, ...], young: tuple[str, ...]) -> dict[str, float]:
        out: dict[str, float] = {}
        for name in SCALAR_FEATURES + (CONTROL,):
            out[name] = float(
                np.mean([self.scalar_means[t][name] for t in old])
                - np.mean([self.scalar_means[t][name] for t in young])
            )
        for name in POOL_FEATURES:
            old_val = np.mean([self.pool_value(t, young, name) for t in old])
            base = np.mean([self.pool_value(t, tuple(y for y in young if y != t), name) for t in young])
            out[name] = float(old_val - base)
        return out


def null_draws(samples: TabletSamples, n_old: int, n_young: int, n_draws: int = N_DRAWS) -> list[dict[str, float]]:
    rng = random.Random(f"{SEED}-null-{n_old}-{n_young}")
    pool = samples.pool
    draws: list[dict[str, float]] = []
    for _ in range(n_draws):
        pick = rng.sample(pool, n_old + n_young)
        draws.append(samples.raw_diffs(tuple(pick[:n_old]), tuple(pick[n_old:])))
    return draws


def holm(pvals: dict[str, float]) -> dict[str, float]:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(items)
    adj: dict[str, float] = {}
    running = 0.0
    for rank, (name, p) in enumerate(items):
        running = max(running, min(1.0, (m - rank) * p))
        adj[name] = running
    return adj


def omnibus(diffs: dict[str, float], sd: dict[str, float]) -> float:
    return float(sum((diffs[f] / sd[f]) ** 2 for f in FEATURES))


def run_variant(
    samples: TabletSamples, old: tuple[str, ...], young: tuple[str, ...], n_draws: int = N_DRAWS
) -> dict:
    null = null_draws(samples, len(old), len(young), n_draws)
    sd = {f: float(np.std([d[f] for d in null], ddof=1)) for f in FEATURES + (CONTROL,)}
    obs = samples.raw_diffs(old, young)
    t_obs = omnibus(obs, sd)
    t_null = np.array([omnibus(d, sd) for d in null])
    p_omni = (1 + int((t_null >= t_obs).sum())) / (len(null) + 1)
    p_feat = {
        f: (1 + sum(1 for d in null if abs(d[f]) >= abs(obs[f]))) / (len(null) + 1)
        for f in FEATURES + (CONTROL,)
    }
    adj = holm({f: p_feat[f] for f in FEATURES})
    return {
        "old": list(old),
        "young": list(young),
        "n_draws": len(null),
        "raw_diff": obs,
        "null_sd": sd,
        "standardised": {f: obs[f] / sd[f] for f in FEATURES + (CONTROL,)},
        "p_feature": p_feat,
        "p_feature_holm": adj,
        "omnibus_T": t_obs,
        "omnibus_p": p_omni,
        "null_T_mean": float(t_null.mean()),
        "null_T_95th": float(np.quantile(t_null, 0.95)),
        "_sd": sd,
    }


def dated_rotation(samples: TabletSamples, sd: dict[str, float]) -> dict:
    t_by: dict[str, float] = {}
    for x in DATED_ROTATION:
        others = tuple(t for t in DATED_ROTATION if t != x)
        t_by[x] = omnibus(samples.raw_diffs((x,), others), sd)
    p = sum(1 for v in t_by.values() if v >= t_by["D"]) / len(t_by)
    ranking = sorted(t_by, key=lambda t: -t_by[t])
    return {"T_by_tablet": t_by, "ranking": ranking, "p_dated_only": p, "minimum_possible_p": 1 / len(t_by)}


def verdict(primary: dict, rotation: dict) -> str:
    if primary["omnibus_p"] < 0.05 and rotation["ranking"][0] == "D":
        return "drift lead"
    return "no detectable drift (n(old) = 1; not evidence of absence)"


def run(n_draws: int = N_DRAWS) -> dict:
    rows = load_rows()
    samples = TabletSamples(rows)
    primary = run_variant(samples, OLD, YOUNG, n_draws)
    rotation = dated_rotation(samples, primary["_sd"])
    s1 = run_variant(samples, OLD, YOUNG + (MIDDLE,), n_draws)
    s2 = run_variant(samples, OLD + (MIDDLE,), YOUNG, n_draws)
    for block in (primary, s1, s2):
        block.pop("_sd")
    tablet_table = {
        t: {
            "signs": samples.sizes[t],
            "kept_range": KEPT_RANGES.get(t),
            **{k: round(v, 5) for k, v in samples.scalar_means[t].items()},
        }
        for t in sorted(KEPT_RANGES)
    }
    return {
        "round": "7D",
        "protocol": "docs/decipherment/round7d_dated_drift_protocol.md",
        "citation": (
            "Ferrara, Tassoni, Kromer, Wacker, Friedrich, Tonini, Lastilla, Ravanelli, and Talamo 2024, "
            "Scientific Reports 14:2794, doi:10.1038/s41598-024-53063-7"
        ),
        "settings": {
            "sample_signs": SAMPLE_SIGNS,
            "n_samples": N_SAMPLES,
            "n_draws": n_draws,
            "seed": SEED,
            "pool_tablets": samples.pool,
        },
        "dated_tablet_features": tablet_table,
        "primary_D_vs_A_B_O_Q": primary,
        "dated_only_rotation": rotation,
        "sensitivity_C_young": s1,
        "sensitivity_C_old": s2,
        "verdict": verdict(primary, rotation),
        "caveats": [
            "n(old) = 1 (tablet D).",
            "Old-wood caveat: every radiocarbon range is a terminus post quem for the wood, not a carving date; D is on non-native Podocarpus (driftwood or ship timber possible).",
            "Tablets differ in content and genre as well as age, so a difference could be genre.",
            "The dated-only permutation cannot go below p = 0.2.",
            "Rarefied to 100 signs per tablet, so only large differences are visible.",
        ],
        "deviations_from_protocol": [],
    }


def main(argv: list[str] | None = None) -> int:
    result = run()
    OUT_JSON.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    prim = result["primary_D_vs_A_B_O_Q"]
    print("verdict:", result["verdict"])
    print("omnibus T", round(prim["omnibus_T"], 2), "p", prim["omnibus_p"])
    print("rotation:", result["dated_only_rotation"]["ranking"], result["dated_only_rotation"]["p_dated_only"])
    for f in FEATURES + (CONTROL,):
        print(f, round(prim["raw_diff"][f], 4), round(prim["standardised"][f], 2), prim["p_feature"][f], round(prim["p_feature_holm"].get(f, float("nan")), 3))
    return 0


if __name__ == "__main__":
    sys.exit(main())
