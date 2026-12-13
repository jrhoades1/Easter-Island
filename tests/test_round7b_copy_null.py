"""Round 7B: copy-process null for the bird-sign swaps.

Observed counts must match Round 4A; the kernels must be proper distributions
that never return the ancestor; the simulator must be deterministic and must
produce no change when every noise rate is zero; the verdict rule is the one
frozen in the protocol; the stored results must agree with the recomputed
observed counts. MockProvider is not needed; no network.
"""

from __future__ import annotations

import json
import random
import unittest
from pathlib import Path

from decipherment import round7b_copy_null as m

ROOT = Path(__file__).resolve().parents[1]


class TestObserved(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ctx = m.Context()
        cls.obs = m.observed_stats(cls.ctx)

    def test_round_4a_counts_are_reproduced(self) -> None:
        self.assertEqual(len(self.ctx.passages), 99)
        self.assertEqual(self.obs["T"], 18)
        self.assertEqual(self.obs["cross_classified"], 34)
        self.assertEqual(self.obs["T400_600"], 9)
        self.assertEqual(self.obs["X"], 249)
        self.assertEqual(self.obs["G"], 123)
        self.assertEqual(self.obs["M"], 1753)
        self.assertLessEqual(self.obs["T_loci"], self.obs["T"])

    def test_kernels_are_distributions_without_the_ancestor(self) -> None:
        kernels = [
            m.Kernel(self.ctx, "K1"),
            m.Kernel(self.ctx, "K2", pi=0.4),
            m.Kernel(self.ctx, "K3", kappa=16, lam=0.25),
            m.Kernel(self.ctx, "K4", kappa=16, lam=0.25, b=8),
        ]
        for kernel in kernels:
            for ancestor in ("400", "600", "076", "200"):
                total = sum(kernel.prob(ancestor, s) for s in self.ctx.signs)
                self.assertAlmostEqual(total, 1.0, places=9, msg=f"{kernel.kind} {ancestor}")
                self.assertEqual(kernel.prob(ancestor, ancestor), 0.0)
                rng = random.Random(5)
                self.assertTrue(all(kernel.draw(ancestor, rng) != ancestor for _ in range(300)))

    def test_k1_has_no_class_preference(self) -> None:
        # Frequency only: the weight of a target does not depend on the ancestor except by exclusion.
        k = m.Kernel(self.ctx, "K1")
        ratio_a = k.prob("200", "600") / k.prob("200", "605")
        ratio_b = k.prob("400", "600") / k.prob("400", "605")
        self.assertAlmostEqual(ratio_a, ratio_b, places=9)

    def test_zero_noise_replicate_is_a_perfect_copy(self) -> None:
        kernel = m.Kernel(self.ctx, "K1")
        params = {"eps": 0.0, "q": 0.0, "tau": 0.0, "rho": 0.5}
        stats = m.replicate(self.ctx, kernel, params, random.Random(1))
        self.assertEqual(stats["X"], 0)
        self.assertEqual(stats["T"], 0)

    def test_replicate_is_deterministic(self) -> None:
        kernel = m.Kernel(self.ctx, "K3", kappa=16, lam=0.25)
        params = {"eps": 0.05, "q": 0.02, "tau": self.ctx.tau, "rho": 0.5}
        a = m.replicate(self.ctx, kernel, params, random.Random("7-1"))
        b = m.replicate(self.ctx, kernel, params, random.Random("7-1"))
        self.assertEqual(a, b)
        self.assertGreater(a["X"], 0)

    def test_k3_fit_leaves_out_the_bird_cell(self) -> None:
        pairs = m.observed_mismatch_pairs(self.ctx)
        fit = m.fit_k3(self.ctx, pairs)
        self.assertEqual(fit["pairs_used"], sum(1 for a, b in pairs if not m.is_46(a, b)))
        self.assertLess(fit["pairs_used"], len(pairs))


class TestVerdictRule(unittest.TestCase):
    def test_rule_matches_the_protocol(self) -> None:
        self.assertEqual(m.verdict(0.30, 0.01, 0.01), "explained by copy noise")
        self.assertEqual(m.verdict(0.01, 0.20, 0.01), "explained by visual similarity")
        self.assertEqual(m.verdict(0.01, 0.01, 0.20), "explained by visual similarity")
        self.assertEqual(m.verdict(0.01, 0.01, 0.01), "beyond copy noise")
        self.assertEqual(m.verdict(0.05, 0.05, 0.05), "beyond copy noise")


class TestStoredResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.path = ROOT / "data" / "decipherment" / "round7b_copy_null.json"
        cls.result = json.loads(cls.path.read_text(encoding="utf-8")) if cls.path.exists() else None

    def test_protocol_is_frozen_and_committed(self) -> None:
        text = (ROOT / "docs" / "decipherment" / "round7b_copy_null_protocol.md").read_text(encoding="utf-8")
        self.assertIn("FROZEN", text)
        self.assertIn("Verdict rule", text)

    def test_results_agree_with_recomputed_observed_counts(self) -> None:
        if self.result is None:
            self.skipTest("results not generated")
        self.assertFalse(self.result["quick"])
        self.assertEqual(self.result["provider_calls"], 0)
        self.assertEqual(self.result["adopted_readings"], [])
        self.assertTrue(self.result["protocol_commit"])
        obs = self.result["observed"]
        self.assertEqual((obs["T"], obs["X"], obs["G"], obs["M"]), (18, 249, 123, 1753))
        for name in ("K1", "K2", "K3"):
            model = self.result["models"][name]
            self.assertEqual(model["T"]["n"], m.N_TEST)
            self.assertEqual(model["T"]["observed"], 18)
            v = model["validation"]
            self.assertLess(abs(v["mean_non46_mismatch"] - v["target_non46_mismatch"]), 0.05 * v["target_non46_mismatch"])
            self.assertLess(abs(v["mean_gap_columns"] - v["target_gap_columns"]), 0.05 * v["target_gap_columns"])
        p = [self.result["models"][k]["T"]["p_add_one"] for k in ("K1", "K2", "K3")]
        self.assertEqual(self.result["verdicts"]["primary_T"], m.verdict(*p))

    def test_results_doc_states_the_verdict(self) -> None:
        if self.result is None:
            self.skipTest("results not generated")
        doc = (ROOT / "docs" / "decipherment" / "round7b_copy_null.md").read_text(encoding="utf-8")
        self.assertIn(self.result["verdicts"]["summary"], doc)


if __name__ == "__main__":
    unittest.main()
