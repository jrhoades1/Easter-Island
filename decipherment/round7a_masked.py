"""Round 7A: masked-sign prediction on the Barthel/CEIPP transcription.

Hide one sign and predict it from its neighbours and its position inside the
hyphen-separated group.  The question is how much of the corpus is locally
predictable, and how much of that predictability is copying between the
parallel tablets H, P and Q.

Idea inspired by the "masked initials" study in the public notebook
https://github.com/alxbouchard/voynich-research (no licence stated there, so
no code was taken; this is an independent implementation).  No reading or
sound value is assigned.  Standard library only, no network, no API.

Two hold-out schemes:
  loto  leave one tablet out (a copy on another tablet can stay in training);
  lofo  leave the whole H/P/Q copy family out together (other tablets one at
        a time, as in loto).

Usage:
  python3 -m decipherment.round7a_masked            # writes the results JSON
  python3 -m decipherment.round7a_masked --no-write  # print only
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = REPO_ROOT / "data" / "decipherment" / "transcriptions" / "barthel_ceipp.csv"
OUTPUT_PATH = REPO_ROOT / "data" / "decipherment" / "round7a_masked.json"

FAMILY = frozenset({"H", "P", "Q"})
SKIP_TARGETS = frozenset({"000", "999"})  # illegible / bar marks are never targets
EM_SAMPLE = 4000
EM_SEED = 1
EM_ITERATIONS = 12
SHUFFLE_SEED = 0
BOOTSTRAP_DRAWS = 2000
BOOTSTRAP_SEED = 5
LABEL_SHUFFLE_DRAWS = 300
LABEL_SHUFFLE_SEED = 3

KEYS = ("U", "L", "R", "LR", "P", "LP", "RP")


def load_rows(path: Path = CSV_PATH) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def build_tokens(rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    """One token per sign, with left/right neighbour features and group position."""
    lines: dict[tuple[str, str, int], dict[int, list[tuple[int, str, str]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for r in rows:
        lines[(r["tablet"], r["side"], int(r["line"]))][int(r["position"])].append(
            (int(r["slot"] or 0), r["sign"], r.get("uncertainty", ""))
        )
    tokens: list[dict[str, Any]] = []
    for key in sorted(lines):
        tab, side, ln = key
        seq: list[dict[str, Any]] = []
        for pos in sorted(lines[key]):
            group = sorted(lines[key][pos])
            for i, (_slot, stem, unc) in enumerate(group):
                seq.append(
                    dict(tab=tab, side=side, line=ln, stem=stem, unc=unc,
                         g=pos, gi=i, glen=len(group))
                )
        for i, t in enumerate(seq):
            if i == 0:
                t["L"] = "BOL"
            else:
                prev = seq[i - 1]
                t["L"] = prev["stem"] + ("|" if prev["g"] != t["g"] else "")
            if i == len(seq) - 1:
                t["R"] = "EOL"
            else:
                nxt = seq[i + 1]
                t["R"] = nxt["stem"] + ("|" if nxt["g"] != t["g"] else "")
            gl = t["glen"]
            if gl == 1:
                p = "only"
            elif t["gi"] == 0:
                p = "first"
            elif t["gi"] == gl - 1:
                p = "last"
            else:
                p = "mid"
            t["P"] = p + str(min(gl, 4))
        tokens.extend(seq)
    return tokens


def _feat(k: str, t: dict[str, Any]) -> Any:
    if k == "U":
        return ""
    if k == "L":
        return t["L"]
    if k == "R":
        return t["R"]
    if k == "LR":
        return (t["L"], t["R"])
    if k == "P":
        return t["P"]
    if k == "LP":
        return (t["L"], t["P"])
    return (t["R"], t["P"])


def _count(train: list[dict[str, Any]]) -> dict[str, dict[Any, Counter]]:
    cnt: dict[str, dict[Any, Counter]] = {k: defaultdict(Counter) for k in KEYS}
    for t in train:
        for k in KEYS:
            cnt[k][_feat(k, t)][t["stem"]] += 1
    for k in KEYS:
        for d in cnt[k].values():
            d.n = sum(d.values())  # type: ignore[attr-defined]
    return cnt


def _component_prob(cnt, tot, V, t, k, x, leave_out: bool) -> float:
    if k == "U":
        c = tot[x] - (1 if leave_out else 0)
        n = sum(tot.values()) - (1 if leave_out else 0)
        return (c + 0.5) / (n + 0.5 * (V + 1))
    d = cnt[k].get(_feat(k, t))
    if d is None:
        return 0.0
    n = d.n - (1 if leave_out else 0)
    c = d.get(x, 0)
    if leave_out:
        c -= 1 if c > 0 and t["stem"] == x else 0
    if n <= 0:
        return 0.0
    return c / n


def _fit_weights(cnt, tot, V, train) -> list[float]:
    rnd = random.Random(EM_SEED)
    sub = rnd.sample(train, min(len(train), EM_SAMPLE))
    w = [1 / len(KEYS)] * len(KEYS)
    for _ in range(EM_ITERATIONS):
        acc = [0.0] * len(KEYS)
        for t in sub:
            ps = [_component_prob(cnt, tot, V, t, k, t["stem"], True) for k in KEYS]
            z = sum(wi * pi for wi, pi in zip(w, ps))
            if z <= 0:
                continue
            for i in range(len(KEYS)):
                acc[i] += w[i] * ps[i] / z
        s = sum(acc)
        w = [a / s for a in acc]
    return w


def _top(counter: Counter) -> str:
    """Most frequent key; ties go to the key inserted first (Counter.most_common)."""
    return counter.most_common(1)[0][0]


def run_scheme(tokens: list[dict[str, Any]], held_sets: Iterable[set[str]]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for held in held_sets:
        test = [t for t in tokens if t["tab"] in held]
        train = [t for t in tokens if t["tab"] not in held]
        cnt = _count(train)
        tot = cnt["U"][""]
        V = len(tot)
        w = _fit_weights(cnt, tot, V, train)
        n_train = sum(tot.values())
        for t in test:
            if t["stem"] in SKIP_TARGETS:
                continue
            cand: Counter = Counter()
            for wi, k in zip(w, KEYS):
                if k == "U":
                    continue
                d = cnt[k].get(_feat(k, t))
                if d is None:
                    continue
                for x, c in d.items():
                    cand[x] += wi * c / d.n
            for x, c in tot.most_common(5):
                cand[x] += w[0] * (c + 0.5) / (n_train + 0.5 * (V + 1))
            p_true = 0.0
            for wi, k in zip(w, KEYS):
                p_true += wi * _component_prob(cnt, tot, V, t, k, t["stem"], False)
            ubest = _top(tot)
            pu = (tot.get(t["stem"], 0) + 0.5) / (n_train + 0.5 * (V + 1))

            def single(k: str) -> str:
                d = cnt[k].get(_feat(k, t))
                return _top(d) if d else ubest

            results.append(
                dict(
                    tab=t["tab"],
                    stem=t["stem"],
                    unc=t["unc"],
                    full_hit=int(bool(cand) and max(cand, key=lambda x: cand[x]) == t["stem"]),
                    uni_hit=int(ubest == t["stem"]),
                    pos_hit=int(single("P") == t["stem"]),
                    left_hit=int(single("L") == t["stem"]),
                    right_hit=int(single("R") == t["stem"]),
                    bits=-math.log2(max(p_true, 1e-9)),
                    bits_uni=-math.log2(pu),
                )
            )
    return results


def held_schemes(tokens) -> dict[str, list[set[str]]]:
    tabs = sorted(set(t["tab"] for t in tokens))
    return {
        "loto": [{x} for x in tabs],
        "lofo": [set(FAMILY)] + [{x} for x in tabs if x not in FAMILY],
    }


def summarize(rs: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rs)
    m = lambda k: round(sum(r[k] for r in rs) / n, 4)
    return {
        "n": n,
        "top1_full": m("full_hit"),
        "top1_unigram": m("uni_hit"),
        "top1_position_only": m("pos_hit"),
        "top1_left_only": m("left_hit"),
        "top1_right_only": m("right_hit"),
        "bits_full": round(sum(r["bits"] for r in rs) / n, 3),
        "bits_unigram": round(sum(r["bits_uni"] for r in rs) / n, 3),
    }


def bootstrap_gain(rs: list[dict[str, Any]]) -> list[float]:
    """95% interval of top1_full - top1_unigram, resampling whole tablets."""
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rs:
        by[r["tab"]].append(r)
    tabs = list(by)
    rnd = random.Random(BOOTSTRAP_SEED)
    draws = []
    for _ in range(BOOTSTRAP_DRAWS):
        s = [r for t in (rnd.choice(tabs) for _ in tabs) for r in by[t]]
        draws.append(sum(r["full_hit"] - r["uni_hit"] for r in s) / len(s))
    draws.sort()
    return [round(draws[int(0.025 * BOOTSTRAP_DRAWS)], 4), round(draws[int(0.975 * BOOTSTRAP_DRAWS)], 4)]


def is_marked(r: dict[str, Any]) -> bool:
    return bool(r["unc"]) and any(c in r["unc"] for c in "?!")


def stratified_auc(rs: list[dict[str, Any]]) -> float:
    """Chance that a marked sign has higher surprise than an unmarked sign of the same tablet."""
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rs:
        by[r["tab"]].append(r)
    num = den = 0.0
    for v in by.values():
        a = [r["bits"] for r in v if is_marked(r)]
        b = [r["bits"] for r in v if not is_marked(r)]
        if not a or not b:
            continue
        for x in a:
            for y in b:
                num += 1 if x > y else (0.5 if x == y else 0)
        den += len(a) * len(b)
    return num / den


def marked_test(rs: list[dict[str, Any]]) -> dict[str, Any]:
    obs = stratified_auc(rs)
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rs:
        by[r["tab"]].append(r)
    rnd = random.Random(LABEL_SHUFFLE_SEED)
    nulls = []
    for _ in range(LABEL_SHUFFLE_DRAWS):
        c = []
        for t, v in by.items():
            labs = [is_marked(r) for r in v]
            rnd.shuffle(labs)
            for r, lab in zip(v, labs):
                c.append(dict(tab=t, bits=r["bits"], unc="?" if lab else ""))
        nulls.append(stratified_auc(c))
    return {
        "n_marked": sum(1 for r in rs if is_marked(r)),
        "n_unmarked": sum(1 for r in rs if not r["unc"]),
        "within_tablet_auc": round(obs, 4),
        "label_shuffle_null_mean": round(sum(nulls) / len(nulls), 4),
        "label_shuffle_null_max": round(max(nulls), 4),
        "label_shuffle_null_ge_observed": sum(1 for x in nulls if x >= obs),
        "label_shuffle_draws": LABEL_SHUFFLE_DRAWS,
    }


def shuffle_within_tablets(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Sanity null: permute sign numbers inside each tablet, keep the structure."""
    out = [dict(r) for r in rows]
    by: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in out:
        by[r["tablet"]].append(r)
    rnd = random.Random(SHUFFLE_SEED)
    for v in by.values():
        stems = [x["sign"] for x in v]
        rnd.shuffle(stems)
        for x, y in zip(v, stems):
            x["sign"] = y
    return out


def analyze(rows: list[dict[str, str]]) -> dict[str, Any]:
    tokens = build_tokens(rows)
    schemes = held_schemes(tokens)
    runs = {name: run_scheme(tokens, sets) for name, sets in schemes.items()}
    out: dict[str, Any] = {}
    for name, rs in runs.items():
        fam = [r for r in rs if r["tab"] in FAMILY]
        other = [r for r in rs if r["tab"] not in FAMILY]
        out[name] = {
            "all": summarize(rs),
            "tablets_HPQ": summarize(fam),
            "other_tablets": summarize(other),
            "by_tablet": {t: summarize([r for r in rs if r["tab"] == t]) for t in sorted(set(r["tab"] for r in rs))},
            "bootstrap_gain_ci95": bootstrap_gain(rs),
            "barthel_marks": marked_test(rs),
        }
    shuffled = run_scheme(build_tokens(shuffle_within_tablets(rows)), schemes["loto"])
    out["shuffled_corpus_sanity_loto"] = summarize(shuffled)
    return out


def build_report(rows: list[dict[str, str]] | None = None) -> dict[str, Any]:
    rows = load_rows() if rows is None else rows
    return {
        "round": "7A",
        "title": "Masked-sign prediction (limited finding)",
        "input": "data/decipherment/transcriptions/barthel_ceipp.csv",
        "sign_rows": len(rows),
        "tablets": len(set(r["tablet"] for r in rows)),
        "idea_credit": "inspired by the masked-initials study in https://github.com/alxbouchard/voynich-research; no code reused (no licence stated there)",
        "readings_assigned": False,
        "results": analyze(rows),
    }


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--transcription", type=Path, default=CSV_PATH)
    ap.add_argument("--out", type=Path, default=OUTPUT_PATH)
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args(argv)
    report = build_report(load_rows(a.transcription))
    if not a.no_write:
        a.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for name in ("loto", "lofo"):
        for part in ("all", "tablets_HPQ", "other_tablets"):
            s = report["results"][name][part]
            print(name, part, s)
        print(name, "bootstrap", report["results"][name]["bootstrap_gain_ci95"])
        print(name, "marks", report["results"][name]["barthel_marks"])
    print("shuffled", report["results"]["shuffled_corpus_sanity_loto"])


if __name__ == "__main__":
    main()
