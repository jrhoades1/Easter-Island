"""Round 8A: are 400/600 and 200/300 allographs or a class?

The protocol is frozen in docs/decipherment/round8a_allograph_vs_class_protocol.md
(committed before any Round 8A statistic was computed). This module implements it.
Standard library only; no network, no paid API.

    python3 -m decipherment.round8a_allograph_vs_class           # full run, writes JSON
    python3 -m decipherment.round8a_allograph_vs_class --quick   # 500 null draws, writes nothing
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from decipherment import retest as R
from decipherment.inventories import encode_token
from decipherment.round7b_copy_null import align_indices
from decipherment.transcription import BASELINE_CSV, read_csv

REPO_ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_PATH = REPO_ROOT / "docs" / "decipherment" / "round8a_allograph_vs_class_protocol.md"
OUT_JSON = REPO_ROOT / "data" / "decipherment" / "round8a_allograph_vs_class.json"

N_NULL = 10000
SEED_DIR, SEED_TAB, SEED_LIG, SEED_MARK = 8001, 8002, 8003, 8004
GATE = 0.05
EDGE = "<EDGE>"
MARKERS = ("076", "200", "999")
POSITIONS = ("solo", "initial", "medial", "final")


def _rng_range(lo: int, hi: int) -> frozenset[str]:
    return frozenset(f"{n:03d}" for n in range(lo, hi + 1))


PRIMARY = {
    "400/600": (frozenset({"400"}), frozenset({"600"})),
    "200/300": (frozenset({"200"}), frozenset({"300"})),
}
SECONDARY = {
    "4xx/6xx": (_rng_range(400, 409), _rng_range(600, 699)),
    "2xx/3xx": (_rng_range(200, 299), _rng_range(300, 399)),
}
CONTROLS = [("002", "021"), ("001", "011"), ("056", "084"), ("254", "256"), ("280", "290")]


# ------------------------------------------------------------------ corpus


class Corpus8A:
    """Stem tokens per side with line id and ligature position, plus passages."""

    def __init__(self) -> None:
        corpus = read_csv(BASELINE_CSV)
        self.texts = {t.side: t for t in R.side_texts(corpus)}
        run = R._parallel_run(corpus, True)
        self.passages = [p for p in run["passages"] if p["significant"]]
        rows = list(csv.DictReader(Path(BASELINE_CSV).open(encoding="utf-8", newline="")))
        located = {raw.side: [n for n, _ in raw.lines] for raw in corpus.located_sides()}
        by: dict[str, dict[int, dict[int, list[tuple[int, dict[str, str]]]]]] = defaultdict(
            lambda: defaultdict(lambda: defaultdict(list))
        )
        for row in rows:
            by[row["side"]][int(row["line"])][int(row["position"])].append((int(row["slot"]), row))
        self.signs: dict[str, list[str]] = {}
        self.lines: dict[str, list[int]] = {}
        self.ligpos: dict[str, list[str]] = {}
        self.mapping_ok = True
        for side, text in self.texts.items():
            signs: list[str] = []
            lines: list[int] = []
            lig: list[str] = []
            for ln in located[side]:
                for pos in sorted(by[side][ln]):
                    kept = []
                    for _slot, row in sorted(by[side][ln][pos], key=lambda item: item[0]):
                        enc = encode_token(row["raw"], "stem")
                        if enc:
                            kept.append(enc[0])
                    n = len(kept)
                    for k, st in enumerate(kept):
                        posn = "solo" if n == 1 else ("initial" if k == 0 else ("final" if k == n - 1 else "medial"))
                        signs.append(st)
                        lines.append(ln)
                        lig.append(posn)
            if signs != list(text.signs):
                self.mapping_ok = False
                raise RuntimeError(f"ligature mapping disagrees with stem text on side {side}")
            self.signs[side], self.lines[side], self.ligpos[side] = signs, lines, lig
        self.tablet = {side: side[0] for side in self.texts}
        self.covered: set[tuple[str, int]] = set()
        for p in self.passages:
            for key in ("left", "right"):
                s = p[key]["side"]
                end = min(p[key]["end"] + 1, len(self.signs[s]))
                for i in range(p[key]["start"], end):
                    self.covered.add((s, i))
        self.freq: Counter[str] = Counter(s for seq in self.signs.values() for s in seq)

    def tokens(self):
        for side in sorted(self.signs):
            for i, s in enumerate(self.signs[side]):
                yield side, i, s

    def neighbours(self, side: str, i: int) -> tuple[str, str]:
        seq, lns = self.signs[side], self.lines[side]
        left = seq[i - 1] if i > 0 and lns[i - 1] == lns[i] else EDGE
        right = seq[i + 1] if i + 1 < len(seq) and lns[i + 1] == lns[i] else EDGE
        return left, right


# ------------------------------------------------------------------ helpers


def cosine(a: Counter, b: Counter) -> float:
    keys = set(a) | set(b)
    dot = sum(a[k] * b[k] for k in keys)
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def jsd(a: Counter, b: Counter) -> float:
    ta, tb = sum(a.values()), sum(b.values())
    if not ta or not tb:
        return 1.0
    out = 0.0
    for k in set(a) | set(b):
        p, q = a[k] / ta, b[k] / tb
        m = (p + q) / 2
        if p:
            out += 0.5 * p * math.log2(p / m)
        if q:
            out += 0.5 * q * math.log2(q / m)
    return out


def tvd(a: Counter, b: Counter, keys=POSITIONS) -> float:
    ta, tb = sum(a.values()), sum(b.values())
    if not ta or not tb:
        return 0.0
    return 0.5 * sum(abs(a[k] / ta - b[k] / tb) for k in keys)


def binom_two_sided(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    probs = [math.comb(n, i) for i in range(n + 1)]
    pk = probs[k]
    return min(1.0, sum(p for p in probs if p <= pk * (1 + 1e-9)) / 2 ** n)


def holm(ps: list[float]) -> list[float]:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    out = [0.0] * len(ps)
    running = 0.0
    m = len(ps)
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * ps[i]))
        out[i] = running
    return out


# ------------------------------------------------------------------ alignment columns and loci


def swap_columns(c: Corpus8A, xs: frozenset[str], ys: frozenset[str]) -> list[dict[str, Any]]:
    cols = []
    for p in c.passages:
        ls, rs = p["left"]["side"], p["right"]["side"]
        l0, l1 = p["left"]["start"], min(p["left"]["end"] + 1, len(c.signs[ls]))
        r0, r1 = p["right"]["start"], min(p["right"]["end"] + 1, len(c.signs[rs]))
        for a, b, li, ri in align_indices(c.signs[ls][l0:l1], c.signs[rs][r0:r1], ls, l0, rs, r0):
            if a is None or b is None or a == b:
                continue
            if (a in xs and b in ys) or (a in ys and b in xs):
                cols.append({"passage": p["id"], "left": (ls, li), "right": (rs, ri), "a": a, "b": b})
    return cols


def loci_of(columns: list[dict[str, Any]]) -> list[list[int]]:
    parent = list(range(len(columns)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    owner: dict[tuple[str, int], int] = {}
    for k, col in enumerate(columns):
        for tok in (col["left"], col["right"]):
            if tok in owner:
                parent[find(k)] = find(owner[tok])
            else:
                owner[tok] = k
    groups: dict[int, list[int]] = defaultdict(list)
    for k in range(len(columns)):
        groups[find(k)].append(k)
    return list(groups.values())


# ------------------------------------------------------------------ test 1


def direction_events(c: Corpus8A, columns: list[dict[str, Any]], xs: frozenset[str]) -> dict[str, Any]:
    """Reduce swap columns to locus-level directional events."""
    same_tablet = 0
    events: dict[tuple[str, str], list[int]] = defaultdict(list)
    ties = 0
    locus_rows = []
    groups = loci_of(columns)
    for group in groups:
        per_pair: dict[tuple[str, str], set[int]] = defaultdict(set)
        for k in group:
            col = columns[k]
            tl, tr = c.tablet[col["left"][0]], c.tablet[col["right"][0]]
            if tl == tr:
                same_tablet += 1
                continue
            if tl < tr:
                lo_sign = col["a"]
                pair = (tl, tr)
            else:
                lo_sign = col["b"]
                pair = (tr, tl)
            per_pair[pair].add(1 if lo_sign in xs else -1)
        for pair, dirs in per_pair.items():
            if len(dirs) > 1:
                ties += 1
                continue
            d = next(iter(dirs))
            events[pair].append(d)
            locus_rows.append({"pair": "-".join(pair), "direction": d, "columns": len(group)})
    return {"events": dict(events), "same_tablet_columns": same_tablet, "ties": ties, "rows": locus_rows,
            "columns": len(columns), "loci": len(groups)}


def consistency(events: dict[tuple[str, str], list[int]]) -> tuple[float, int]:
    num = den = 0
    for dirs in events.values():
        k = sum(1 for d in dirs if d > 0)
        num += max(k, len(dirs) - k)
        den += len(dirs)
    return (num / den if den else 0.0), den


def test1(c: Corpus8A, xs: frozenset[str], ys: frozenset[str], n_null: int) -> dict[str, Any]:
    cols = swap_columns(c, xs, ys)
    ev = direction_events(c, cols, xs)
    events = ev["events"]
    C, n = consistency(events)
    rng = random.Random(SEED_DIR)
    ge = 0
    null_vals = []
    for _ in range(n_null):
        num = 0
        for dirs in events.values():
            m = len(dirs)
            k = sum(1 for _d in range(m) if rng.random() < 0.5)
            num += max(k, m - k)
        cn = num / n if n else 0.0
        null_vals.append(cn)
        if cn >= C - 1e-12:
            ge += 1
    p = (1 + ge) / (1 + n_null) if n else 1.0
    table = []
    both = False
    for pair in sorted(events):
        dirs = events[pair]
        k = sum(1 for d in dirs if d > 0)
        if 0 < k < len(dirs):
            both = True
        table.append({"pair": "-".join(pair), "n": len(dirs), "lo_tablet_has_X": k,
                      "binom_two_sided": round(binom_two_sided(k, len(dirs)), 4)})
    if n < 6:
        label = "underpowered"
    elif p <= GATE and C >= 0.85:
        label = "directional"
    elif p > GATE and both:
        label = "bidirectional"
    else:
        label = "neutral"
    return {
        "swap_columns": ev["columns"], "loci": ev["loci"], "events": n,
        "same_tablet_columns": ev["same_tablet_columns"], "ties": ev["ties"],
        "C": round(C, 4), "p_dir": p, "null_mean_C": round(sum(null_vals) / len(null_vals), 4) if null_vals else None,
        "pair_table": table, "some_pair_bidirectional": both, "label": label,
        "event_rows": ev["rows"],
    }


def test1b(c: Corpus8A, xs: frozenset[str], ys: frozenset[str], n_null: int) -> dict[str, Any]:
    per: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for side, _i, s in c.tokens():
        t = side[0]
        if s in xs:
            per[t][0] += 1
        elif s in ys:
            per[t][1] += 1
    keep = {t: v for t, v in per.items() if sum(v) >= 5}
    labels: list[int] = []
    tabs: list[str] = []
    for t, (a, b) in sorted(keep.items()):
        labels += [1] * a + [0] * b
        tabs += [t] * (a + b)

    def chi2(lab: list[int]) -> float:
        cnt: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for t, l in zip(tabs, lab):
            cnt[t][l] += 1
        tot1 = sum(lab)
        tot0 = len(lab) - tot1
        N = len(lab)
        if not tot1 or not tot0:
            return 0.0
        out = 0.0
        for _t, (b, a) in cnt.items():
            n = a + b
            for o, e in ((a, n * tot1 / N), (b, n * tot0 / N)):
                out += (o - e) ** 2 / e
        return out

    obs = chi2(labels)
    rng = random.Random(SEED_TAB)
    ge = 0
    lab = list(labels)
    for _ in range(n_null):
        rng.shuffle(lab)
        if chi2(lab) >= obs - 1e-9:
            ge += 1
    p = (1 + ge) / (1 + n_null)
    return {
        "chi2": round(obs, 3), "p_tab": p, "tablets_kept": len(keep),
        "per_tablet": {t: {"X": a, "Y": b, "share_X": round(a / (a + b), 3)} for t, (a, b) in sorted(per.items())},
        "label": "tablet-conditioned" if p <= GATE else "not tablet-conditioned",
    }


# ------------------------------------------------------------------ test 2


def context_vectors(c: Corpus8A, nonparallel_only: bool) -> dict[str, Counter]:
    vec: dict[str, Counter] = defaultdict(Counter)
    for side, i, s in c.tokens():
        if nonparallel_only and (side, i) in c.covered:
            continue
        left, right = c.neighbours(side, i)
        vec[s]["L:" + left] += 1
        vec[s]["R:" + right] += 1
    return vec


def pooled(vec, members: frozenset[str]) -> Counter:
    out: Counter = Counter()
    for m in members:
        out.update(vec.get(m, Counter()))
    return out


def reference_pairs(c: Corpus8A, fx: int, fy: int) -> tuple[list[tuple[str, str]], float]:
    excl = {"400", "600", "200", "300"} | set(_rng_range(400, 409))
    elig = sorted(s for s, f in c.freq.items() if s.isdigit() and f >= 8 and s not in excl)
    tx, ty = sorted((fx, fy))
    out: list[tuple[str, str]] = []
    factor = 4.0
    for factor in (2.0, 3.0, 4.0):
        out = []
        for i, a in enumerate(elig):
            for b in elig[i + 1:]:
                ra, rb = sorted((c.freq[a], c.freq[b]))
                if tx / factor <= ra <= tx * factor and ty / factor <= rb <= ty * factor:
                    out.append((a, b))
        if len(out) >= 30:
            break
    return out, factor


def test2(c: Corpus8A, xs: frozenset[str], ys: frozenset[str], nonparallel_only: bool = True) -> dict[str, Any]:
    vec = context_vectors(c, nonparallel_only)
    vx, vy = pooled(vec, xs), pooled(vec, ys)
    nx, ny = sum(vx.values()) // 2, sum(vy.values()) // 2
    obs = cosine(vx, vy)
    fx = sum(c.freq[s] for s in xs)
    fy = sum(c.freq[s] for s in ys)
    refs, factor = reference_pairs(c, fx, fy)
    sims = [cosine(pooled(vec, frozenset({a})), pooled(vec, frozenset({b}))) for a, b in refs]
    p_high = (1 + sum(1 for s in sims if s >= obs - 1e-12)) / (1 + len(sims))
    p_low = (1 + sum(1 for s in sims if s <= obs + 1e-12)) / (1 + len(sims))
    pct = sum(1 for s in sims if s < obs - 1e-12) / len(sims) if sims else 0.0
    if pct >= 0.75:
        label = "high overlap"
    elif p_low <= GATE:
        label = "low overlap"
    else:
        label = "mid overlap"
    prefs = []
    tx, ty = sum(vx.values()), sum(vy.values())
    for k in sorted(set(vx) | set(vy)):
        cx, cy = vx[k], vy[k]
        if max(cx, cy) < 5:
            continue
        sx = cx / tx if tx else 0
        sy = cy / ty if ty else 0
        if cx == 0 or cy == 0 or max(sx / sy, sy / sx) >= 3:
            prefs.append({"context": k, "X": cx, "Y": cy})
    srt = sorted(sims)
    return {
        "tokens_X": nx, "tokens_Y": ny, "cosine": round(obs, 4), "jsd": round(jsd(vx, vy), 4),
        "reference_pairs": len(refs), "factor": factor,
        "reference_cosine_median": round(srt[len(srt) // 2], 4) if srt else None,
        "reference_cosine_q75": round(srt[int(0.75 * len(srt))], 4) if srt else None,
        "p_high": p_high, "p_low": p_low, "percentile": round(pct, 4), "label": label,
        "distinct_preferences": prefs,
        "computable": nx >= 10 and ny >= 10,
    }


# ------------------------------------------------------------------ test 3


def test3(c: Corpus8A, xs: frozenset[str], ys: frozenset[str], n_null: int, nonparallel_only: bool = False) -> dict[str, Any]:
    px: Counter = Counter()
    py: Counter = Counter()
    mx = {m: 0 for m in MARKERS}
    my = {m: 0 for m in MARKERS}
    pos_pool: list[tuple[int, str]] = []
    mark_pool: list[tuple[int, tuple[str, str]]] = []
    for side, i, s in c.tokens():
        if nonparallel_only and (side, i) in c.covered:
            continue
        if s in xs:
            lab = 0
        elif s in ys:
            lab = 1
        else:
            continue
        pos_pool.append((lab, c.ligpos[side][i]))
        mark_pool.append((lab, c.neighbours(side, i)))
    for lab, posn in pos_pool:
        (px if lab == 0 else py)[posn] += 1
    for lab, (l, r) in mark_pool:
        for m in MARKERS:
            if m in (l, r):
                (mx if lab == 0 else my)[m] += 1
    nx, ny = sum(px.values()), sum(py.values())
    obs = tvd(px, py)
    rng = random.Random(SEED_LIG)
    labs = [l for l, _ in pos_pool]
    ge = 0
    for _ in range(n_null):
        rng.shuffle(labs)
        a: Counter = Counter()
        b: Counter = Counter()
        for l, (_o, posn) in zip(labs, pos_pool):
            (a if l == 0 else b)[posn] += 1
        if tvd(a, b) >= obs - 1e-12:
            ge += 1
    p_lig = (1 + ge) / (1 + n_null)
    rng = random.Random(SEED_MARK)
    obs_m = {m: abs((mx[m] / nx if nx else 0) - (my[m] / ny if ny else 0)) for m in MARKERS}
    ge_m = {m: 0 for m in MARKERS}
    labs = [l for l, _ in mark_pool]
    for _ in range(n_null):
        rng.shuffle(labs)
        cnt = {m: [0, 0] for m in MARKERS}
        tot = [0, 0]
        for l, (_o, (lf, rt)) in zip(labs, mark_pool):
            tot[l] += 1
            for m in MARKERS:
                if m in (lf, rt):
                    cnt[m][l] += 1
        for m in MARKERS:
            d = abs((cnt[m][0] / tot[0] if tot[0] else 0) - (cnt[m][1] / tot[1] if tot[1] else 0))
            if d >= obs_m[m] - 1e-12:
                ge_m[m] += 1
    p_m = [(1 + ge_m[m]) / (1 + n_null) for m in MARKERS]
    adj = holm(p_m)
    return {
        "tokens_X": nx, "tokens_Y": ny,
        "profile_X": {k: px[k] for k in POSITIONS}, "profile_Y": {k: py[k] for k in POSITIONS},
        "tvd": round(obs, 4), "p_lig": p_lig,
        "different_ligature_profile": p_lig <= GATE and obs >= 0.20,
        "markers": {m: {"rate_X": round(mx[m] / nx, 4) if nx else None, "rate_Y": round(my[m] / ny, 4) if ny else None,
                        "count_X": mx[m], "count_Y": my[m], "p": p_m[j], "p_holm": adj[j]} for j, m in enumerate(MARKERS)},
        "different_marker_adjacency": min(adj) <= GATE,
    }


# ------------------------------------------------------------------ decision


def decide(t1: dict, t2: dict, t3: dict) -> str:
    if t1["label"] == "underpowered" and not t2["computable"]:
        return "(d) inconclusive"
    D = t1["label"] == "directional"
    L = t3["different_ligature_profile"]
    lab = t2["label"]
    if D and not L:
        return "(a) scribal/tablet allograph"
    if D and L:
        return "(d) mixed"
    if L and lab == "low overlap":
        return "(b) positional/ligature allograph"
    if not L and lab == "high overlap":
        return "(c) free/functional"
    if not L and lab == "mid overlap":
        return "(c) free/functional, leaning class" if t2["distinct_preferences"] else "(c) free/functional"
    return "(d) mixed"


def letter(verdict: str) -> str:
    return verdict[:3]


def run(n_null: int = N_NULL, quick: bool = False) -> dict[str, Any]:
    c = Corpus8A()
    try:
        protocol_commit = subprocess.run(
            ["git", "log", "--format=%H", "-1", "--", str(PROTOCOL_PATH.relative_to(REPO_ROOT))],
            cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except Exception:  # pragma: no cover
        protocol_commit = ""
    out: dict[str, Any] = {
        "round": "8A", "protocol": str(PROTOCOL_PATH.relative_to(REPO_ROOT)), "protocol_commit": protocol_commit,
        "quick": quick, "n_null": n_null, "provider_calls": 0, "source": "data/decipherment/transcriptions/barthel_ceipp.csv",
        "passages": len(c.passages), "mapping_ok": c.mapping_ok,
        "nonparallel_tokens": sum(len(v) for v in c.signs.values()) - len(c.covered),
        "pairs": {}, "controls": {}, "adopted_readings": [],
    }
    for kind, group in (("primary", PRIMARY), ("secondary", SECONDARY)):
        for name, (xs, ys) in group.items():
            t1 = test1(c, xs, ys, n_null)
            t1b = test1b(c, xs, ys, n_null)
            t2 = test2(c, xs, ys, True)
            t2s = test2(c, xs, ys, False)
            t3 = test3(c, xs, ys, n_null)
            t3s = test3(c, xs, ys, n_null, nonparallel_only=True)
            out["pairs"][name] = {"kind": kind, "test1": t1, "test1b": t1b, "test2": t2,
                                  "test2_all_text": t2s, "test3": t3, "test3a_nonparallel": t3s,
                                  "verdict": decide(t1, t2, t3)}
    for a, b in CONTROLS:
        out["controls"][f"{a}/{b}"] = test1(c, frozenset({a}), frozenset({b}), n_null)
    overall = {}
    for prim, sec in (("400/600", "4xx/6xx"), ("200/300", "2xx/3xx")):
        vp, vs = out["pairs"][prim]["verdict"], out["pairs"][sec]["verdict"]
        lab = vp
        if letter(vp) != letter(vs) and {letter(vp), letter(vs)} & {"(a)", "(b)"} and "(c)" in {letter(vp), letter(vs)}:
            lab = "(d) mixed"
        overall[prim] = {"primary": vp, "series": vs, "overall": lab}
    out["overall"] = overall
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args(argv)
    res = run(500 if args.quick else N_NULL, quick=args.quick)
    if not args.quick:
        OUT_JSON.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(res["overall"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
