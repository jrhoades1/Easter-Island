"""Round 7E: search every tablet side for a second Mamari-style lunar calendar.

Frozen protocol: docs/decipherment/round7e_second_calendar_protocol.md.
Stdlib plus numpy only; no network.

    python -m decipherment.round7e_second_calendar
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass

import numpy as np

from decipherment.round7_common import REPO_ROOT, load_rows

OUT_JSON = REPO_ROOT / "data" / "decipherment" / "round7e_second_calendar.json"

SEED = 20261213
N_DRAWS = 10_000
WINDOWS = (20, 40, 101)
CORE = (390, 41, None, 41)
D8 = (390, 41, 378, 41, 670, 8, 78, 711)
HAM_MIN = 6
MERGE_WITHIN = 7
BLOCK_MAX_GAP = 30
BLOCK_MIN_040 = 2
NEAR = 10
CRESCENT = 40
FAMILY = (40, 41)
FULL_MOON = (143, 152)

CONTROL_DRAWS = 3000
CONTROL_PLANTS = 30
CONTROL_HOSTS = 5


@dataclass
class Side:
    tablet: str
    name: str
    stems: np.ndarray
    lines: np.ndarray
    positions: np.ndarray
    same_tablet_as_reference: bool = False


def load_sides() -> list[Side]:
    rows = load_rows()
    keyed: dict[tuple[str, str], list[tuple[int, int, int, int]]] = {}
    for row in rows:
        if not row["sign"]:
            continue
        keyed.setdefault((row["tablet"], row["side"]), []).append(
            (int(row["line"]), int(row["position"]), int(row["slot"]), int(row["sign"]))
        )
    sides: list[Side] = []
    for (tablet, name), entries in sorted(keyed.items()):
        entries.sort(key=lambda e: (e[0], e[1], e[2]))
        arr = np.array(entries, dtype=np.int64)
        sides.append(Side(tablet, name, arr[:, 3], arr[:, 0], arr[:, 1]))
    return sides


def core_starts(s: np.ndarray) -> np.ndarray:
    if len(s) < 4:
        return np.zeros(0, dtype=np.int64)
    ok = (s[:-3] == CORE[0]) & (s[1:-2] == CORE[1]) & (s[3:] == CORE[3])
    return np.flatnonzero(ok)


def ham_starts(s: np.ndarray) -> np.ndarray:
    n = len(s) - len(D8) + 1
    if n <= 0:
        return np.zeros(0, dtype=np.int64)
    score = np.zeros(n, dtype=np.int64)
    for k, want in enumerate(D8):
        score += s[k : k + n] == want
    return np.flatnonzero(score >= HAM_MIN)


def delimiter_hits(s: np.ndarray) -> list[int]:
    starts = np.union1d(core_starts(s), ham_starts(s))
    kept: list[int] = []
    for pos in starts.tolist():
        if not kept or pos - kept[-1] > MERGE_WITHIN:
            kept.append(pos)
    return kept


def calendar_blocks(s: np.ndarray, hits: list[int]) -> list[tuple[int, int]]:
    prefix = np.concatenate(([0], np.cumsum(s == CRESCENT)))
    blocks = []
    for a, b in zip(hits, hits[1:]):
        if b - a <= BLOCK_MAX_GAP and prefix[b] - prefix[a + 1] >= BLOCK_MIN_040:
            blocks.append((a, b))
    return blocks


def max_window(flag: np.ndarray, width: int) -> int:
    if len(flag) < width:
        return -1
    c = np.concatenate(([0], np.cumsum(flag)))
    return int((c[width:] - c[:-width]).max())


def best_window_start(flag: np.ndarray, width: int) -> int:
    c = np.concatenate(([0], np.cumsum(flag)))
    return int(np.argmax(c[width:] - c[:-width]))


def statistics(s: np.ndarray) -> dict:
    out: dict = {}
    f040 = s == CRESCENT
    ffam = np.isin(s, FAMILY)
    for w in WINDOWS:
        out[f"S1_w{w}"] = max_window(f040, w)
        out[f"S1f_w{w}"] = max_window(ffam, w)
    hits = delimiter_hits(s)
    out["S2"] = len(hits)
    out["S5"] = len(calendar_blocks(s, hits))
    return out


def stat_keys() -> list[str]:
    return [f"S1_w{w}" for w in WINDOWS] + [f"S1f_w{w}" for w in WINDOWS] + ["S2", "S5"]


def shuffle_null(s: np.ndarray, rng: np.random.Generator, n_draws: int) -> dict[str, np.ndarray]:
    keys = [k for k in stat_keys() if not (k.endswith("w101") and len(s) < 101) and not (k.endswith("w40") and len(s) < 40) and not (k.endswith("w20") and len(s) < 20)]
    acc = {k: np.zeros(n_draws, dtype=np.int64) for k in keys}
    for i in range(n_draws):
        stats = statistics(rng.permutation(s))
        for k in keys:
            acc[k][i] = stats[k]
    return acc


def holm(pvals: list[float]) -> list[float]:
    order = np.argsort(pvals)
    m = len(pvals)
    adj = [0.0] * m
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[idx]))
        adj[idx] = running
    return adj


def locate(side: Side, start: int, width: int) -> dict:
    end = min(start + width, len(side.stems)) - 1
    return {
        "from": f"{side.name}{int(side.lines[start])} group {int(side.positions[start])}",
        "to": f"{side.name}{int(side.lines[end])} group {int(side.positions[end])}",
        "stem_index": start,
    }


def reference_passage(sides: list[Side]) -> tuple[Side, int, int]:
    ca = next(sd for sd in sides if sd.tablet == "C" and sd.name == "Ca")
    s = ca.stems
    starts = [int(p) for p in core_starts(s) if ca.lines[p] == 6 and s[p + 2] == 315]
    if len(starts) != 1:
        raise RuntimeError("could not find the opening Ca6 delimiter")
    start = starts[0]
    nine = np.flatnonzero(ca.lines == 9)
    end = int(nine[1]) + 1
    return ca, start, end


def split_reference(sides: list[Side]) -> list[Side]:
    """Replace Ca by its non-calendar remainder (two segments) so the reference never searches itself."""
    ca, start, end = reference_passage(sides)
    out = [sd for sd in sides if sd is not ca]
    for label, lo, hi in (("Ca[pre]", 0, start), ("Ca[post]", end, len(ca.stems))):
        out.append(
            Side("C", label, ca.stems[lo:hi], ca.lines[lo:hi], ca.positions[lo:hi], same_tablet_as_reference=True)
        )
    for sd in out:
        if sd.tablet == "C" and sd.name == "Cb":
            sd.same_tablet_as_reference = True
    return out


def reference_summary(sides: list[Side]) -> dict:
    ca, start, end = reference_passage(sides)
    seg = ca.stems[start:end]
    i152 = int(np.flatnonzero(seg == 152)[0])
    stats = statistics(seg)
    hits = delimiter_hits(seg)
    return {
        "stems": len(seg),
        "n040": int((seg == 40).sum()),
        "n040_before_152": int((seg[:i152] == 40).sum()),
        # Guy 1990 and track 1 count the "after" side up to the last delimiter; the two
        # crescents that close the passage on Ca9 are outside both counts.
        "n040_after_152": int((seg[i152 : hits[-1]] == 40).sum()),
        "n040_after_last_delimiter": int((seg[hits[-1] + len(D8) :] == 40).sum()),
        "n143": int((seg == 143).sum()),
        "n152": int((seg == 152).sum()),
        "delimiter_hits": len(hits),
        "blocks": len(calendar_blocks(seg, hits)),
        "max040_in_window": {str(w): max_window(seg == 40, w) for w in WINDOWS},
        "statistics_on_passage": stats,
        "from": f"Ca{int(ca.lines[start])} group {int(ca.positions[start])}",
        "to": f"Ca{int(ca.lines[end - 1])} group {int(ca.positions[end - 1])}",
    }


def full_moon_hits(side: Side) -> list[dict]:
    hits = []
    s = side.stems
    for i in np.flatnonzero(np.isin(s, FULL_MOON)).tolist():
        lo, hi = max(0, i - NEAR), min(len(s), i + NEAR + 1)
        near = int((s[lo:hi] == CRESCENT).sum())
        hits.append({"sign": int(s[i]), "where": locate(side, i, 1)["from"], "n040_within_10": near})
    return hits


def analyse_side(side: Side, rng: np.random.Generator, n_draws: int) -> dict:
    s = side.stems
    obs = statistics(s)
    null = shuffle_null(s, rng, n_draws)
    row: dict = {
        "tablet": side.tablet,
        "side": side.name,
        "stems": int(len(s)),
        "n040": int((s == 40).sum()),
        "same_tablet_as_reference": side.same_tablet_as_reference,
        "observed": {k: obs[k] for k in null},
        "p": {k: (1 + int((null[k] >= obs[k]).sum())) / (n_draws + 1) for k in null},
        "null_mean": {k: float(null[k].mean()) for k in null},
        "full_moon_signs": full_moon_hits(side),
    }
    f040 = s == CRESCENT
    if len(s) >= 40:
        start = best_window_start(f040, 40)
        row["best_w40"] = {**locate(side, start, 40), "n040": int(f040[start : start + 40].sum())}
    hits = delimiter_hits(s)
    row["delimiter_hits_at"] = [locate(side, h, len(D8))["from"] for h in hits]
    row["block_pairs_at"] = [
        [locate(side, a, 1)["from"], locate(side, b, 1)["from"]] for a, b in calendar_blocks(s, hits)
    ]
    return row


def positive_control(sides: list[Side], reference: np.ndarray, holm_n: int) -> dict:
    rng = np.random.default_rng(SEED + 7)
    hosts = [sd for sd in sides if sd.tablet != "C" and len(sd.stems) >= 300]
    hosts = [hosts[i] for i in rng.choice(len(hosts), size=CONTROL_HOSTS, replace=False)]
    levels = [(0.0, False), (0.1, False), (0.2, False), (0.3, False), (0.1, True), (0.2, True), (0.3, True)]
    table = []
    for sub, drop in levels:
        detected = 0
        matched = 0
        total = 0
        per_host: dict[str, int] = {}
        for host in hosts:
            for _ in range(CONTROL_PLANTS):
                base = rng.permutation(host.stems)
                plant = reference.copy()
                mask = rng.random(len(plant)) < sub
                plant[mask] = rng.choice(host.stems, size=int(mask.sum()))
                if drop:
                    plant = plant[rng.random(len(plant)) >= 0.1]
                at = int(rng.integers(0, len(base) - len(plant)))
                stream = np.concatenate([base[:at], plant, base[at + len(plant) :]])
                obs = statistics(stream)
                f040 = np.zeros(CONTROL_DRAWS, dtype=np.int64)
                for i in range(CONTROL_DRAWS):
                    f040[i] = max_window(rng.permutation(stream) == CRESCENT, 40)
                sig = obs["S1_w40"] > f040.max()
                p_obs = (1 + int((f040 >= obs["S1_w40"]).sum())) / (CONTROL_DRAWS + 1)
                extra = obs["S5"] >= 1 or bool(np.isin(stream, FULL_MOON).any())
                detected += int(sig and extra)
                matched += int(p_obs < 0.05 / holm_n and extra)
                key = f"{host.tablet}:{host.name} ({len(host.stems)} stems, {int((host.stems == 40).sum())} x 040)"
                per_host[key] = per_host.get(key, 0) + int(sig and extra)
                total += 1
        table.append(
            {
                "substitution": sub,
                "deletion_10pct": drop,
                "planted": total,
                "detected": detected,
                "rate": detected / total,
                "detected_at_search_threshold": matched,
                "rate_at_search_threshold": matched / total,
                "detected_per_host_of_30": per_host,
            }
        )
    return {
        "hosts": [f"{h.tablet}:{h.name}" for h in hosts],
        "search_threshold": f"p < 0.05 / {holm_n} (Holm over the independent sides tested with at least 40 stems), one-sided shuffle p from 3000 draws; added after freezing, because the frozen rule below is stricter than the real search",
        "rule": "S1 w40 above every one of 3000 shuffle draws of the planted stream (p <= 1/3001) and (S5 >= 1 or 143/152 present)",
        "levels": table,
    }


def run(n_draws: int = N_DRAWS, control: bool = True) -> dict:
    raw_sides = load_sides()
    reference = reference_summary(raw_sides)
    ca, start, end = reference_passage(raw_sides)
    sides = split_reference(raw_sides)
    sides = [sd for sd in sides if len(sd.stems) >= 20]
    rng = np.random.default_rng(SEED)
    rows = [analyse_side(sd, rng, n_draws) for sd in sides]
    # Holm over independent-tablet sides, per statistic.
    independent = [r for r in rows if not r["same_tablet_as_reference"]]
    for key in stat_keys():
        have = [r for r in independent if key in r["p"]]
        adj = holm([r["p"][key] for r in have])
        for r, a in zip(have, adj):
            r.setdefault("p_holm", {})[key] = a
    candidates, clusters = [], []
    for r in rows:
        sig = r.get("p_holm", {}).get("S1_w40", 1.0) < 0.05
        extra = r["observed"].get("S5", 0) >= 1 or len(r["full_moon_signs"]) >= 1
        if sig and extra:
            candidates.append(f"{r['tablet']}:{r['side']}")
        elif sig:
            clusters.append(f"{r['tablet']}:{r['side']}")
    out = {
        "round": "7E",
        "protocol": "docs/decipherment/round7e_second_calendar_protocol.md",
        "settings": {"seed": SEED, "n_draws": n_draws, "windows": list(WINDOWS), "delimiter": list(D8)},
        "reference_passage": reference,
        "sides": rows,
        "candidates": candidates,
        "crescent_clusters_without_calendar_structure": clusters,
        "full_moon_signs_outside_reference": [
            {"side": f"{r['tablet']}:{r['side']}", **h} for r in rows for h in r["full_moon_signs"]
        ],
        "delimiter_hits_outside_reference": [
            {"side": f"{r['tablet']}:{r['side']}", "at": r["delimiter_hits_at"]} for r in rows if r["delimiter_hits_at"]
        ],
        "caveats": [
            "The shuffle null treats a side as a bag of signs; real text repeats, so it is liberal.",
            "S2 models substitutions only, not insertions or deletions.",
            "Tablet W has two signs and several sides are short; a short side cannot show a long window.",
        ],
        "deviations_from_protocol": [
            "Positive control also reported at the real search threshold (added after freezing; the frozen rule is stricter than the search).",
            "Planting levels read as two series: substitution only, and substitution plus 10% deletion for the nonzero levels.",
            "'13 after 152' is counted up to the last delimiter, as in Guy 1990 and track 1; the two closing crescents on Ca9 are outside both counts.",
        ],
    }
    if control:
        out["positive_control"] = positive_control(sides, raw_sides_reference(raw_sides), len([r for r in independent if 'S1_w40' in r['p']]))
    return out


def raw_sides_reference(raw_sides: list[Side]) -> np.ndarray:
    ca, start, end = reference_passage(raw_sides)
    return ca.stems[start:end].copy()


def main(argv: list[str] | None = None) -> int:
    result = run()
    OUT_JSON.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("reference:", {k: result["reference_passage"][k] for k in ("stems", "n040", "n040_before_152", "n040_after_152", "delimiter_hits", "blocks")})
    print("candidates:", result["candidates"])
    print("clusters:", result["crescent_clusters_without_calendar_structure"])
    print("143/152 outside:", result["full_moon_signs_outside_reference"])
    print("delimiter hits outside:", result["delimiter_hits_outside_reference"])
    for lvl in result["positive_control"]["levels"]:
        print(lvl)
    return 0


if __name__ == "__main__":
    sys.exit(main())
