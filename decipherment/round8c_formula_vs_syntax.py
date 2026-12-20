"""Round 8C: where does the non-copy local structure live, in formulas or spread like syntax?

Takes the Round 7A masked-sign model unchanged (leave-one-family-out, H/P/Q held out
together) and splits its above-baseline lift by structural markers (076, 200, 999),
ligature-internal vs cross-group targets, and the most frequent sign pairs.  The
residual is tested against a within-line shuffle null.  The same decomposition runs on
a length-matched Rapa Nui control (words and syllables).  Protocol:
docs/decipherment/round8c_formula_vs_syntax_protocol.md.  No reading or meaning is assigned.

Usage:
  python3 -m decipherment.round8c_formula_vs_syntax              # writes the results JSON
  python3 -m decipherment.round8c_formula_vs_syntax --draws 20   # quicker, not the registered run
"""

from __future__ import annotations

import argparse
import json
import os
import random
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path
from typing import Any, Callable

from decipherment import round7a_masked as r7a

REPO_ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = r7a.CSV_PATH
OUTPUT_PATH = REPO_ROOT / "data" / "decipherment" / "round8c_formula_vs_syntax.json"

MARKERS = frozenset({"076", "200", "999"})
WORD_FUNCTION_MARKERS = frozenset({"te", "he", "ki"})
KS = (10, 25, 50, 100)
NULL_DRAWS = 200
NULL_SEED_BASE = 8000
TARGET_TOKENS = 14541


# ---------------------------------------------------------------- corpora
def rongorongo_rows() -> list[dict[str, str]]:
    return r7a.load_rows(CSV_PATH)


def _control_rows(lines: list[tuple[str, list[list[str]]]]) -> list[dict[str, str]]:
    """Turn (unit, list of groups) into Round 7A CSV-style rows."""
    rows = []
    for unit, groups in lines:
        for pos, group in enumerate(groups):
            for slot, tok in enumerate(group):
                rows.append(dict(tablet=unit, side=unit, line="1", position=str(pos),
                                 slot=str(slot), sign=tok, variant="", uncertainty="", join=""))
    return rows


def rapanui_lines() -> list[tuple[str, list[str]]]:
    from decipherment import old_rapanui as o
    out = []
    for r in o.primary_running_lines():
        if r.words:
            out.append((f"{r.source}:{r.line_id}", list(r.words)))
    return out


def rapanui_word_rows() -> list[dict[str, str]]:
    return _control_rows([(u, [[w] for w in words]) for u, words in rapanui_lines()])


def rapanui_syllable_rows() -> list[dict[str, str]]:
    from decipherment import rapanui as rp
    lines = []
    for u, words in rapanui_lines():
        groups = []
        for w in words:
            s = rp.syllabify_word(w, "mapped")
            if s:
                groups.append(list(s))
        if groups:
            lines.append((u, groups))
    return _control_rows(lines)


def length_match(rows: list[dict[str, str]], target: int = TARGET_TOKENS) -> list[dict[str, str]]:
    """Keep whole units from the start until the count first reaches target; drop the last
    kept unit if that brings the count closer to target."""
    units: list[str] = []
    for r in rows:
        if r["tablet"] not in units:
            units.append(r["tablet"])
    counts = Counter(r["tablet"] for r in rows)
    kept: list[str] = []
    total = 0
    for u in units:
        kept.append(u)
        total += counts[u]
        if total >= target:
            break
    if len(kept) > 1:
        without = total - counts[kept[-1]]
        if abs(without - target) < abs(total - target):
            kept = kept[:-1]
    ks = set(kept)
    return [r for r in rows if r["tablet"] in ks]


# ---------------------------------------------------------------- scoring
def score(rows: list[dict[str, str]], scheme: str) -> list[dict[str, Any]]:
    """Run the Round 7A model and attach neighbour and group features to each scored target."""
    tokens = r7a.build_tokens(rows)
    held = r7a.held_schemes(tokens)[scheme]
    results = r7a.run_scheme(tokens, held)
    meta = []
    for h in held:
        for t in tokens:
            if t["tab"] in h and t["stem"] not in r7a.SKIP_TARGETS:
                meta.append(t)
    assert len(meta) == len(results)
    out = []
    for t, res in zip(meta, results):
        assert t["stem"] == res["stem"] and t["tab"] == res["tab"]
        d = dict(res)
        d["L"] = t["L"]
        d["R"] = t["R"]
        d["glen"] = t["glen"]
        d["line_key"] = (t["tab"], t["side"], t["line"])
        out.append(d)
    return out


def _nb(x: str) -> str | None:
    if x in ("BOL", "EOL"):
        return None
    return x[:-1] if x.endswith("|") else x


def pair_counts(rows: list[dict[str, str]]) -> tuple[Counter, Counter]:
    tokens = r7a.build_tokens(rows)
    pairs: Counter = Counter()
    tris: Counter = Counter()
    by_line: dict[tuple, list[str]] = defaultdict(list)
    for t in tokens:
        by_line[(t["tab"], t["side"], t["line"])].append(t["stem"])
    for seq in by_line.values():
        for a, b in zip(seq, seq[1:]):
            pairs[(a, b)] += 1
        for a, b, c in zip(seq, seq[1:], seq[2:]):
            tris[(a, b, c)] += 1
    return pairs, tris


def top_k(counter: Counter, k: int) -> set:
    items = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
    return {key for key, _ in items[:k]}


def target_pairs(d: dict[str, Any]) -> list[tuple[str, str]]:
    left, right = _nb(d["L"]), _nb(d["R"])
    out = []
    if left is not None:
        out.append((left, d["stem"]))
    if right is not None:
        out.append((d["stem"], right))
    return out


def target_trigram(d: dict[str, Any]) -> tuple[str, str, str] | None:
    left, right = _nb(d["L"]), _nb(d["R"])
    if left is None or right is None:
        return None
    return (left, d["stem"], right)


def marker_involved(d: dict[str, Any], markers: frozenset) -> bool:
    if d["stem"] in markers:
        return True
    return any(n in markers for n in (_nb(d["L"]), _nb(d["R"])) if n is not None)


# ---------------------------------------------------------------- summaries
def lift_stats(ds: list[dict[str, Any]], total_excess: float, total_bits: float) -> dict[str, Any]:
    n = len(ds)
    if n == 0:
        return {"n": 0}
    ex = sum(d["full_hit"] - d["uni_hit"] for d in ds)
    bl = sum(d["bits_uni"] - d["bits"] for d in ds)
    return {
        "n": n,
        "top1_full": round(sum(d["full_hit"] for d in ds) / n, 4),
        "top1_unigram": round(sum(d["uni_hit"] for d in ds) / n, 4),
        "accuracy_lift": round(ex / n, 4),
        "excess_hits": ex,
        "share_of_excess_hits": round(ex / total_excess, 4) if total_excess else None,
        "bits_lift_per_target": round(bl / n, 4),
        "bits_lift_total": round(bl, 2),
        "share_of_bits_lift": round(bl / total_bits, 4) if total_bits else None,
    }


def decompose(rows: list[dict[str, str]], scheme: str, markers: frozenset,
              extra_marker_sets: dict[str, frozenset] | None = None) -> dict[str, Any]:
    ds = score(rows, scheme)
    pairs, tris = pair_counts(rows)
    total_ex = sum(d["full_hit"] - d["uni_hit"] for d in ds)
    total_bits = sum(d["bits_uni"] - d["bits"] for d in ds)
    st = lambda sub: lift_stats(sub, total_ex, total_bits)

    mi = [d for d in ds if marker_involved(d, markers)]
    nmi = [d for d in ds if not marker_involved(d, markers)]
    lig = [d for d in ds if d["glen"] > 1]
    cross = [d for d in ds if d["glen"] == 1]
    residual = [d for d in cross if not marker_involved(d, markers)]

    curve = {}
    tri_curve = {}
    for k in KS:
        tk = top_k(pairs, k)
        curve[str(k)] = st([d for d in ds if any(p in tk for p in target_pairs(d))])
        curve[str(k)]["outside"] = st([d for d in ds if not any(p in tk for p in target_pairs(d))])
        tt = top_k(tris, k)
        tri_curve[str(k)] = st([d for d in ds if target_trigram(d) in tt])
    t50 = top_k(pairs, 50)
    res_no_top = [d for d in residual if not any(p in t50 for p in target_pairs(d))]

    overlap = {}
    for m_flag in (True, False):
        for l_flag in (True, False):
            key = ("marker" if m_flag else "no_marker") + "_" + ("ligature" if l_flag else "cross_group")
            overlap[key] = st([d for d in ds if marker_involved(d, markers) == m_flag and (d["glen"] > 1) == l_flag])

    out = {
        "scheme": scheme,
        "markers": sorted(markers),
        "all": st(ds),
        "marker_involved": st(mi),
        "not_marker_involved": st(nmi),
        "ligature_internal": st(lig),
        "cross_group_only": st(cross),
        "top_k_pairs": curve,
        "top_k_trigrams": tri_curve,
        "residual": st(residual),
        "residual_without_top50_pairs": st(res_no_top),
        "overlap": overlap,
        "distinct_pairs": len(pairs),
        "top10_pairs": [[list(p), c] for p, c in sorted(pairs.items(), key=lambda kv: (-kv[1], kv[0]))[:10]],
    }
    if extra_marker_sets:
        out["marker_analogues"] = {}
        for name, ms in extra_marker_sets.items():
            res2 = [d for d in cross if not marker_involved(d, ms)]
            out["marker_analogues"][name] = {
                "markers": sorted(ms),
                "marker_involved": st([d for d in ds if marker_involved(d, ms)]),
                "residual": st(res2),
            }
    return out


def top_types(rows: list[dict[str, str]], n: int = 3) -> frozenset:
    c = Counter(r["sign"] for r in rows)
    return frozenset(k for k, _ in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[:n])


# ---------------------------------------------------------------- null
def shuffle_within_lines(rows: list[dict[str, str]], seed: int) -> list[dict[str, str]]:
    out = [dict(r) for r in rows]
    by: dict[tuple, list[dict[str, str]]] = defaultdict(list)
    for r in out:
        by[(r["tablet"], r["side"], r["line"])].append(r)
    rnd = random.Random(seed)
    for key in sorted(by, key=str):
        v = by[key]
        signs = [x["sign"] for x in v]
        rnd.shuffle(signs)
        for x, s in zip(v, signs):
            x["sign"] = s
    return out


def null_stats(rows: list[dict[str, str]], scheme: str, markers: frozenset) -> dict[str, float]:
    d = decompose(rows, scheme, markers)
    def g(part, key):
        return d[part].get(key, 0.0) if d[part].get("n", 0) else 0.0
    return {
        "total_excess_hits": d["all"]["excess_hits"],
        "total_bits_lift": d["all"]["bits_lift_total"],
        "residual_accuracy_lift": g("residual", "accuracy_lift"),
        "residual_bits_lift": g("residual", "bits_lift_per_target"),
        "residual_excess_hits": g("residual", "excess_hits"),
        "residual_n": d["residual"].get("n", 0),
        "residual_no_top50_accuracy_lift": g("residual_without_top50_pairs", "accuracy_lift"),
        "residual_no_top50_bits_lift": g("residual_without_top50_pairs", "bits_lift_per_target"),
    }


_JOB: dict[str, Any] = {}


def _null_job(seed: int) -> dict[str, float]:
    rows = shuffle_within_lines(_JOB["rows"], seed)
    return null_stats(rows, _JOB["scheme"], _JOB["markers"])


def run_null(rows, scheme, markers, draws: int, jobs: int) -> dict[str, Any]:
    obs = null_stats(rows, scheme, markers)
    _JOB.update(rows=rows, scheme=scheme, markers=markers)
    seeds = list(range(NULL_SEED_BASE, NULL_SEED_BASE + draws))
    if jobs > 1 and draws > 1:
        with Pool(jobs) as pool:
            nulls = pool.map(_null_job, seeds)
    else:
        nulls = [_null_job(s) for s in seeds]
    summary: dict[str, Any] = {"draws": draws, "seeds": [seeds[0], seeds[-1]] if seeds else []}
    for key in ("total_excess_hits", "residual_accuracy_lift", "residual_bits_lift",
                "residual_no_top50_accuracy_lift", "residual_no_top50_bits_lift"):
        vals = [x[key] for x in nulls]
        ge = sum(1 for v in vals if v >= obs[key])
        summary[key] = {
            "observed": obs[key],
            "null_mean": round(sum(vals) / len(vals), 4) if vals else None,
            "null_max": round(max(vals), 4) if vals else None,
            "null_ge_observed": ge,
            "p": round((1 + ge) / (1 + draws), 5) if vals else None,
        }
    return summary


# ---------------------------------------------------------------- verdict
def decide(s50: float, s50_controls: list[float], residual_p: float) -> str:
    if residual_p >= 0.05 or (s50 >= 0.75 and all(s50 >= c + 0.15 for c in s50_controls)):
        return "mostly formula-concentrated"
    if residual_p < 0.05 and any(abs(s50 - c) <= 0.15 for c in s50_controls):
        return "spread diffusely like natural language"
    return "mixed"


def build_report(draws: int = NULL_DRAWS, jobs: int | None = None) -> dict[str, Any]:
    jobs = jobs or max(1, min(8, (os.cpu_count() or 2) - 1))
    rr = rongorongo_rows()
    words = length_match(rapanui_word_rows())
    sylls = length_match(rapanui_syllable_rows())

    res_rr = decompose(rr, "lofo", MARKERS)
    w_markers = top_types(words)
    s_markers = top_types(sylls)
    res_w = decompose(words, "loto", w_markers, {"function_words_te_he_ki": WORD_FUNCTION_MARKERS})
    res_s = decompose(sylls, "loto", s_markers)

    null_rr = run_null(rr, "lofo", MARKERS, draws, jobs)
    null_w = run_null(words, "loto", w_markers, draws, jobs)
    null_s = run_null(sylls, "loto", s_markers, draws, jobs)

    s50 = res_rr["top_k_pairs"]["50"]["share_of_excess_hits"]
    s50b = res_rr["top_k_pairs"]["50"]["share_of_bits_lift"]
    cw = res_w["top_k_pairs"]["50"]["share_of_excess_hits"]
    cs = res_s["top_k_pairs"]["50"]["share_of_excess_hits"]
    p_res = null_rr["residual_accuracy_lift"]["p"]
    verdict = decide(s50, [cw, cs], p_res)
    verdict_bits = decide(s50b, [res_w["top_k_pairs"]["50"]["share_of_bits_lift"],
                                 res_s["top_k_pairs"]["50"]["share_of_bits_lift"]],
                          null_rr["residual_bits_lift"]["p"])
    return {
        "round": "8C",
        "title": "Where the non-copy local structure lives: formulas vs syntax-like spread",
        "protocol": "docs/decipherment/round8c_formula_vs_syntax_protocol.md",
        "readings_assigned": False,
        "null_draws": draws,
        "rongorongo": {"input": "data/decipherment/transcriptions/barthel_ceipp.csv",
                       "tokens": len(rr), "decomposition": res_rr, "null": null_rr},
        "rapanui_words": {"tokens": len(words), "units": len(set(r["tablet"] for r in words)),
                          "decomposition": res_w, "null": null_w},
        "rapanui_syllables": {"tokens": len(sylls), "units": len(set(r["tablet"] for r in sylls)),
                              "decomposition": res_s, "null": null_s},
        "decision": {"s50_rongorongo": s50, "s50_rapanui_words": cw, "s50_rapanui_syllables": cs,
                     "residual_p_accuracy": p_res, "verdict_excess_hits": verdict,
                     "verdict_bits_check": verdict_bits},
    }


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUTPUT_PATH)
    ap.add_argument("--draws", type=int, default=NULL_DRAWS)
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args(argv)
    rep = build_report(a.draws, a.jobs)
    if not a.no_write:
        a.out.write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for name in ("rongorongo", "rapanui_words", "rapanui_syllables"):
        d = rep[name]["decomposition"]
        print("==", name, "tokens", rep[name].get("tokens"))
        for part in ("all", "marker_involved", "not_marker_involved", "ligature_internal",
                     "cross_group_only", "residual", "residual_without_top50_pairs"):
            print(" ", part, d[part])
        for k in KS:
            print("  top", k, "pairs", d["top_k_pairs"][str(k)])
            print("  top", k, "trigrams", d["top_k_trigrams"][str(k)])
        for k, v in d["overlap"].items():
            print("  overlap", k, v)
        if "marker_analogues" in d:
            print("  analogues", json.dumps(d["marker_analogues"]))
        print("  null", json.dumps(rep[name]["null"]))
    print("decision", rep["decision"])


if __name__ == "__main__":
    main()
