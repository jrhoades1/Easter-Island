"""Round 7D: dated-tablet drift. Feature definitions, null mechanics, stored results."""

from __future__ import annotations

import json
import unittest

import numpy as np

from decipherment import round7d_dated_drift as m
from decipherment.round7_common import load_rows


def _row(tablet, side, line, pos, slot, sign, variant="", unc="", join=""):
    return {
        "tablet": tablet, "side": side, "line": str(line), "position": str(pos), "slot": str(slot),
        "sign": sign, "variant": variant, "uncertainty": unc, "join": join, "raw": sign,
    }


class FeatureTests(unittest.TestCase):
    def test_scalar_features_on_hand_built_groups(self):
        groups = [
            [_row("X", "Xa", 1, 0, 0, "076")],
            [_row("X", "Xa", 1, 1, 0, "040", variant="a"), _row("X", "Xa", 1, 1, 1, "076", join=".")],
            [_row("X", "Xa", 1, 2, 0, "001", variant="V", unc="?"), _row("X", "Xa", 1, 2, 1, "002", join=":")],
        ]
        f = m.scalar_features(groups)
        self.assertAlmostEqual(f["lig_rate"], 2 / 3)
        self.assertAlmostEqual(f["mean_group_len"], 5 / 3)
        self.assertAlmostEqual(f["r076"], 2 / 5)
        self.assertAlmostEqual(f["final076"], 2 / 3)
        self.assertAlmostEqual(f["variant_rate"], 1 / 5)
        self.assertAlmostEqual(f["inv_rate"], 1 / 5)
        self.assertAlmostEqual(f["colon_join"], 1.5 / 3)
        self.assertAlmostEqual(f["ttr"], 4 / 5)
        self.assertAlmostEqual(f["unc_rate"], 1 / 5)

    def test_jsd_zero_for_identical_and_positive_otherwise(self):
        pool = np.array([5.0, 3.0, 2.0])
        self.assertAlmostEqual(float(m.jsd_matrix(pool[None, :], pool)[0]), 0.0, places=9)
        self.assertGreater(float(m.jsd_matrix(np.array([[10.0, 0.0, 0.0]]), pool)[0]), 0.0)

    def test_novel_share(self):
        counts = np.array([[1.0, 1.0, 0.0, 1.0]])
        pool = np.array([4.0, 0.0, 9.0, 0.0])
        self.assertAlmostEqual(float(m.novel_share(counts, pool)[0]), 2 / 3)

    def test_holm_is_monotone_and_capped(self):
        adj = m.holm({"a": 0.01, "b": 0.02, "c": 0.5})
        self.assertAlmostEqual(adj["a"], 0.03)
        self.assertAlmostEqual(adj["b"], 0.04)
        self.assertAlmostEqual(adj["c"], 0.5)

    def test_sample_reaches_target_size(self):
        groups = m.build_groups(load_rows())["A"]
        import random

        sample = m.sample_groups(groups, random.Random(1))
        self.assertGreaterEqual(m.sign_count(sample), m.SAMPLE_SIGNS)


class StoredResultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = json.loads(m.OUT_JSON.read_text(encoding="utf-8"))

    def test_groups_frozen_in_protocol(self):
        prim = self.result["primary_D_vs_A_B_O_Q"]
        self.assertEqual(prim["old"], ["D"])
        self.assertEqual(prim["young"], ["A", "B", "O", "Q"])
        self.assertEqual(self.result["dated_only_rotation"]["minimum_possible_p"], 0.2)

    def test_tablet_features_reproduce(self):
        samples = m.TabletSamples(load_rows())
        stored = self.result["dated_tablet_features"]
        for tablet in ("D", "Q", "C"):
            for name in m.SCALAR_FEATURES:
                self.assertAlmostEqual(samples.scalar_means[tablet][name], stored[tablet][name], places=4)

    def test_small_rerun_is_deterministic_and_has_all_keys(self):
        samples = m.TabletSamples(load_rows())
        a = m.run_variant(samples, m.OLD, m.YOUNG, n_draws=100)
        b = m.run_variant(samples, m.OLD, m.YOUNG, n_draws=100)
        self.assertEqual(a["omnibus_p"], b["omnibus_p"])
        self.assertEqual(set(a["p_feature"]), set(m.FEATURES) | {m.CONTROL})

    def test_verdict_is_conservative(self):
        self.assertTrue(self.result["verdict"].startswith("no detectable drift") or self.result["verdict"] == "drift lead")
        self.assertIn("n(old) = 1", " ".join(self.result["caveats"]))


if __name__ == "__main__":
    unittest.main()
