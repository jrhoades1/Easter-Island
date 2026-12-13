"""Round 7A: masked-sign prediction is a limited finding and assigns no reading."""

from __future__ import annotations

import json
import unittest

from decipherment.round7a_masked import (
    OUTPUT_PATH,
    build_tokens,
    is_marked,
    load_rows,
    shuffle_within_tablets,
)


class TestRound7aMasked(unittest.TestCase):
    def setUp(self) -> None:
        self.report = json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))
        self.res = self.report["results"]

    def test_no_reading_is_assigned_and_credit_is_recorded(self) -> None:
        self.assertFalse(self.report["readings_assigned"])
        self.assertIn("voynich-research", self.report["idea_credit"])
        self.assertIn("no code reused", self.report["idea_credit"])
        self.assertEqual(self.report["sign_rows"], 15024)

    def test_copying_drives_hpq_predictability(self) -> None:
        loto = self.res["loto"]["tablets_HPQ"]
        lofo = self.res["lofo"]["tablets_HPQ"]
        self.assertEqual(loto["n"], 4141)
        self.assertAlmostEqual(loto["top1_full"], 0.313, places=3)
        self.assertAlmostEqual(lofo["top1_full"], 0.088, places=3)
        self.assertGreater(loto["top1_full"], lofo["top1_full"])

    def test_non_copy_structure_beats_baseline(self) -> None:
        for name in ("loto", "lofo"):
            s = self.res[name]["other_tablets"]
            self.assertAlmostEqual(s["top1_full"], 0.129, places=3)
            self.assertGreater(s["top1_full"], s["top1_unigram"])

    def test_shuffled_corpus_shows_no_gain(self) -> None:
        s = self.res["shuffled_corpus_sanity_loto"]
        self.assertLessEqual(s["top1_full"], s["top1_unigram"] + 0.005)

    def test_barthel_marks_are_weakly_more_surprising(self) -> None:
        for name in ("loto", "lofo"):
            m = self.res[name]["barthel_marks"]
            self.assertEqual(m["n_marked"], 788)
            self.assertTrue(0.53 < m["within_tablet_auc"] < 0.60)
            self.assertEqual(m["label_shuffle_null_ge_observed"], 0)

    def test_token_features_and_marks(self) -> None:
        rows = load_rows()
        tokens = build_tokens(rows)
        self.assertEqual(len(tokens), len(rows))
        self.assertEqual(tokens[0]["L"], "BOL")
        self.assertTrue(is_marked({"unc": "!*"}))
        self.assertFalse(is_marked({"unc": "*"}))
        shuffled = shuffle_within_tablets(rows)
        self.assertEqual(len(shuffled), len(rows))
        self.assertEqual(
            sorted(r["sign"] for r in shuffled if r["tablet"] == "I"),
            sorted(r["sign"] for r in rows if r["tablet"] == "I"),
        )


if __name__ == "__main__":
    unittest.main()
