"""Round 7E: second-calendar search. Reference passage, matchers, null mechanics, stored results."""

from __future__ import annotations

import json
import unittest

import numpy as np

from decipherment import round7e_second_calendar as m


class ReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sides = m.load_sides()
        cls.ref = m.reference_summary(cls.sides)

    def test_documented_calendar_values(self):
        self.assertEqual(self.ref["stems"], 101)
        self.assertEqual(self.ref["n040"], 28)
        self.assertEqual(self.ref["n040_before_152"], 13)
        self.assertEqual(self.ref["n040_after_152"], 13)
        self.assertEqual(self.ref["n143"], 1)
        self.assertEqual(self.ref["n152"], 1)
        self.assertEqual(self.ref["delimiter_hits"], 8)
        self.assertEqual(self.ref["blocks"], 7)

    def test_143_and_152_only_in_reference(self):
        split = m.split_reference(self.sides)
        for side in split:
            self.assertFalse(np.isin(side.stems, m.FULL_MOON).any(), side.name)

    def test_search_domain_excludes_the_calendar(self):
        names = {s.name for s in m.split_reference(self.sides)}
        self.assertNotIn("Ca", names)
        self.assertIn("Ca[pre]", names)
        self.assertIn("Ca[post]", names)


class MatcherTests(unittest.TestCase):
    def test_exact_and_tolerant_delimiter(self):
        exact = np.array([1, 2] + list(m.D8) + [3])
        self.assertEqual(m.delimiter_hits(exact), [2])
        two_off = np.array([1, 2, 390, 41, 315, 41, 670, 8, 99, 711, 3])
        self.assertEqual(m.delimiter_hits(two_off), [2])
        far = np.array([390, 41, 5, 6, 7, 8, 9, 10, 11, 12])
        self.assertEqual(m.delimiter_hits(far), [])

    def test_core_with_free_third_stem(self):
        self.assertEqual(list(m.core_starts(np.array([390, 41, 999, 41]))), [0])

    def test_window_maximum(self):
        flag = np.array([1, 1, 0, 0, 1, 1, 1, 0], dtype=bool)
        self.assertEqual(m.max_window(flag, 3), 3)
        self.assertEqual(m.max_window(flag, 20), -1)

    def test_planted_calendar_is_found_and_blank_stream_is_not(self):
        sides = m.load_sides()
        ca, start, end = m.reference_passage(sides)
        passage = ca.stems[start:end]
        stream = np.concatenate([np.full(40, 7), passage, np.full(40, 7)])
        stats = m.statistics(stream)
        self.assertEqual(stats["S5"], 7)
        self.assertEqual(stats["S1_w101"], 28)
        blank = m.statistics(np.full(300, 7))
        self.assertEqual((blank["S2"], blank["S5"], blank["S1_w40"]), (0, 0, 0))

    def test_holm(self):
        adj = m.holm([0.01, 0.04, 0.03])
        self.assertAlmostEqual(adj[0], 0.03)
        self.assertAlmostEqual(adj[2], 0.06)
        self.assertAlmostEqual(adj[1], 0.06)

    def test_shuffle_null_is_seeded(self):
        s = np.array([40] * 6 + [1] * 60)
        a = m.shuffle_null(s, np.random.default_rng(3), 50)
        b = m.shuffle_null(s, np.random.default_rng(3), 50)
        for key in a:
            self.assertTrue((a[key] == b[key]).all())


class StoredResultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = json.loads(m.OUT_JSON.read_text(encoding="utf-8"))

    def test_reference_block(self):
        ref = self.result["reference_passage"]
        self.assertEqual((ref["stems"], ref["n040"], ref["blocks"]), (101, 28, 7))

    def test_no_second_calendar_recorded(self):
        self.assertEqual(self.result["candidates"], [])
        self.assertEqual(self.result["full_moon_signs_outside_reference"], [])
        self.assertEqual(self.result["delimiter_hits_outside_reference"], [])

    def test_positive_control_present_and_monotone_enough(self):
        levels = self.result["positive_control"]["levels"]
        by = {(l["substitution"], l["deletion_10pct"]): l["rate_at_search_threshold"] for l in levels}
        self.assertGreater(by[(0.0, False)], by[(0.3, False)])


if __name__ == "__main__":
    unittest.main()
