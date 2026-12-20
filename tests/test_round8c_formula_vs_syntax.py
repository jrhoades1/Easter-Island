"""Round 8C: formula-vs-syntax decomposition of the Round 7A masked-sign lift."""

from __future__ import annotations

import json
import subprocess
import unittest
from collections import Counter
from pathlib import Path

from decipherment import round8c_formula_vs_syntax as c

REPO = Path(__file__).resolve().parents[1]


def toy_rows():
    # two units, groups of 1-3 signs, with markers and ligatures
    spec = {
        "A": [["380", "001"], ["076"], ["004", "064"], ["200", "003"], ["999"], ["001", "003"], ["090", "076"]],
        "B": [["380", "001"], ["071"], ["004", "064"], ["005"], ["430", "076"], ["001", "006"], ["002"]],
        "C": [["380", "001"], ["073", "006"], ["010"], ["004", "064"], ["076"], ["022"], ["001", "003"]],
    }
    rows = []
    for tab, groups in spec.items():
        for pos, g in enumerate(groups):
            for slot, s in enumerate(g):
                rows.append(dict(tablet=tab, side=tab, line="1", position=str(pos), slot=str(slot),
                                 sign=s, variant="", uncertainty="", join=""))
    return rows


class TestHelpers(unittest.TestCase):
    def test_length_match_keeps_whole_units_and_picks_closest(self):
        rows = [dict(tablet=u) for u, n in (("a", 5), ("b", 5), ("c", 5)) for _ in range(n)]
        self.assertEqual(len(c.length_match(rows, 9)), 10)
        self.assertEqual(len(c.length_match(rows, 8)), 10)
        self.assertEqual(len(c.length_match(rows, 7)), 5)
        self.assertEqual(len(c.length_match(rows, 100)), 15)

    def test_top_k_ties_broken_by_text(self):
        cnt = Counter({("b", "b"): 3, ("a", "a"): 3, ("c", "c"): 1})
        self.assertEqual(c.top_k(cnt, 1), {("a", "a")})

    def test_neighbour_boundary_marks_are_stripped(self):
        self.assertIsNone(c._nb("BOL"))
        self.assertEqual(c._nb("076|"), "076")
        self.assertEqual(c._nb("076"), "076")

    def test_marker_involved_uses_target_and_neighbours(self):
        self.assertTrue(c.marker_involved({"stem": "076", "L": "BOL", "R": "EOL"}, c.MARKERS))
        self.assertTrue(c.marker_involved({"stem": "001", "L": "999|", "R": "EOL"}, c.MARKERS))
        self.assertFalse(c.marker_involved({"stem": "001", "L": "002", "R": "003|"}, c.MARKERS))

    def test_shuffle_within_lines_keeps_line_inventory_and_layout(self):
        rows = toy_rows()
        sh = c.shuffle_within_lines(rows, 1)
        self.assertEqual(len(sh), len(rows))
        for tab in "ABC":
            a = Counter(r["sign"] for r in rows if r["tablet"] == tab)
            b = Counter(r["sign"] for r in sh if r["tablet"] == tab)
            self.assertEqual(a, b)
        self.assertEqual([r["position"] for r in sh], [r["position"] for r in rows])
        self.assertEqual(sh, c.shuffle_within_lines(rows, 1))

    def test_decision_rule(self):
        self.assertEqual(c.decide(0.5, [0.6, 0.7], 0.2), "mostly formula-concentrated")
        self.assertEqual(c.decide(0.80, [0.6, 0.6], 0.001), "mostly formula-concentrated")
        self.assertEqual(c.decide(0.60, [0.68, 0.74], 0.001), "spread diffusely like natural language")
        self.assertEqual(c.decide(0.30, [0.6, 0.7], 0.001), "mixed")

    def test_scored_targets_match_round7a(self):
        rows = toy_rows()
        ds = c.score(rows, "loto")
        from decipherment import round7a_masked as r7a
        toks = r7a.build_tokens(rows)
        res = r7a.run_scheme(toks, r7a.held_schemes(toks)["loto"])
        self.assertEqual(len(ds), len(res))
        self.assertEqual([d["full_hit"] for d in ds], [r["full_hit"] for r in res])

    def test_decomposition_partitions_targets(self):
        d = c.decompose(toy_rows(), "loto", c.MARKERS)
        n = d["all"]["n"]
        self.assertEqual(d["marker_involved"]["n"] + d["not_marker_involved"]["n"], n)
        self.assertEqual(d["ligature_internal"]["n"] + d["cross_group_only"]["n"], n)
        self.assertEqual(sum(v["n"] for v in d["overlap"].values()), n)
        self.assertLessEqual(d["residual"]["n"], d["cross_group_only"]["n"])


class TestStoredResults(unittest.TestCase):
    def setUp(self):
        self.rep = json.loads(c.OUTPUT_PATH.read_text(encoding="utf-8"))

    def test_protocol_was_committed_before_results(self):
        proto = REPO / "docs" / "decipherment" / "round8c_formula_vs_syntax_protocol.md"
        self.assertTrue(proto.exists())
        try:
            log = subprocess.run(["git", "log", "--format=%H", "--diff-filter=A", "--",
                                  "docs/decipherment/round8c_formula_vs_syntax_protocol.md"],
                                 cwd=REPO, capture_output=True, text=True, timeout=20).stdout.split()
            res = subprocess.run(["git", "log", "--format=%H", "--diff-filter=A", "--",
                                  "data/decipherment/round8c_formula_vs_syntax.json"],
                                 cwd=REPO, capture_output=True, text=True, timeout=20).stdout.split()
        except (OSError, subprocess.SubprocessError):
            self.skipTest("git unavailable")
        if log and res:
            anc = subprocess.run(["git", "merge-base", "--is-ancestor", log[-1], res[-1]], cwd=REPO)
            self.assertEqual(anc.returncode, 0)

    def test_no_reading_and_registered_null(self):
        self.assertFalse(self.rep["readings_assigned"])
        self.assertEqual(self.rep["null_draws"], 200)

    def test_reproduces_round7a_lofo(self):
        a = self.rep["rongorongo"]["decomposition"]["all"]
        self.assertEqual(a["n"], 14541)
        self.assertAlmostEqual(a["top1_full"], 0.118, places=3)
        self.assertAlmostEqual(a["top1_unigram"], 0.035, places=3)
        self.assertEqual(self.rep["rongorongo"]["decomposition"]["scheme"], "lofo")

    def test_controls_are_length_matched(self):
        for k in ("rapanui_words", "rapanui_syllables"):
            self.assertTrue(13000 <= self.rep[k]["tokens"] <= 16000, k)

    def test_shares_add_up(self):
        for k in ("rongorongo", "rapanui_words", "rapanui_syllables"):
            d = self.rep[k]["decomposition"]
            s = d["ligature_internal"].get("share_of_excess_hits", 0) or 0
            s += d["cross_group_only"]["share_of_excess_hits"]
            self.assertAlmostEqual(s, 1.0, places=3)
            shares = [d["top_k_pairs"][str(x)]["share_of_excess_hits"] for x in (10, 25, 50, 100)]
            self.assertEqual(shares, sorted(shares))

    def test_decision_matches_rule(self):
        dec = self.rep["decision"]
        self.assertEqual(dec["verdict_excess_hits"], c.decide(
            dec["s50_rongorongo"], [dec["s50_rapanui_words"], dec["s50_rapanui_syllables"]],
            dec["residual_p_accuracy"]))
