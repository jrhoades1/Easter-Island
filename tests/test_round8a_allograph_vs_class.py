"""Round 8A: allograph vs class. Locks the protocol numbers and the decision rule."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from decipherment import round8a_allograph_vs_class as M

ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "data" / "decipherment" / "round8a_allograph_vs_class.json"


@pytest.fixture(scope="module")
def corpus():
    return M.Corpus8A()


@pytest.fixture(scope="module")
def stored():
    return json.loads(JSON_PATH.read_text(encoding="utf-8"))


def test_ligature_mapping_matches_stem_text(corpus):
    assert corpus.mapping_ok
    assert sum(len(v) for v in corpus.signs.values()) == 14488
    assert len(corpus.passages) == 99


def test_swap_counts_match_earlier_rounds(corpus):
    assert len(M.swap_columns(corpus, *M.PRIMARY["400/600"])) == 9
    assert len(M.swap_columns(corpus, *M.SECONDARY["4xx/6xx"])) == 18
    assert len(M.swap_columns(corpus, *M.SECONDARY["2xx/3xx"])) == 13
    assert len(M.swap_columns(corpus, *M.PRIMARY["200/300"])) == 1


def test_similarity_helpers():
    a = Counter({"x": 3, "y": 1})
    assert M.cosine(a, a) == pytest.approx(1.0)
    assert M.cosine(a, Counter({"z": 2})) == 0.0
    assert M.jsd(a, a) == pytest.approx(0.0)
    assert M.tvd(Counter({"solo": 2}), Counter({"solo": 2})) == 0.0
    assert M.tvd(Counter({"solo": 2}), Counter({"final": 2})) == pytest.approx(1.0)
    assert M.binom_two_sided(0, 6) == pytest.approx(2 / 64)
    assert M.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])


def test_consistency_score():
    assert M.consistency({("A", "B"): [1, 1, -1]}) == (pytest.approx(2 / 3), 3)
    assert M.consistency({("A", "B"): [1, 1], ("C", "D"): [-1]}) == (pytest.approx(1.0), 3)


def test_decision_rule():
    def t1(label):
        return {"label": label}

    def t2(label, prefs=(), computable=True):
        return {"label": label, "distinct_preferences": list(prefs), "computable": computable}

    def t3(diff):
        return {"different_ligature_profile": diff}

    assert M.decide(t1("directional"), t2("mid overlap"), t3(False)) == "(a) scribal/tablet allograph"
    assert M.decide(t1("directional"), t2("mid overlap"), t3(True)) == "(d) mixed"
    assert M.decide(t1("bidirectional"), t2("low overlap"), t3(True)) == "(b) positional/ligature allograph"
    assert M.decide(t1("bidirectional"), t2("high overlap"), t3(False)) == "(c) free/functional"
    assert M.decide(t1("neutral"), t2("mid overlap", ["x"]), t3(False)) == "(c) free/functional, leaning class"
    assert M.decide(t1("neutral"), t2("mid overlap"), t3(False)) == "(c) free/functional"
    assert M.decide(t1("bidirectional"), t2("low overlap"), t3(False)) == "(d) mixed"
    assert M.decide(t1("underpowered"), t2("mid overlap", computable=False), t3(False)) == "(d) inconclusive"


def test_stored_results(stored):
    assert stored["protocol_commit"].startswith("a89241b")
    assert stored["adopted_readings"] == []
    p = stored["pairs"]
    assert p["400/600"]["test1"]["events"] == 9
    assert p["400/600"]["test1"]["label"] == "bidirectional"
    assert p["400/600"]["test2"]["label"] == "high overlap"
    assert p["200/300"]["test1"]["label"] == "underpowered"
    assert stored["overall"]["400/600"]["overall"].startswith("(c)")
    assert stored["overall"]["200/300"]["overall"].startswith("(c)")
    for name in p:
        assert M.decide(p[name]["test1"], p[name]["test2"], p[name]["test3"]) == p[name]["verdict"]


def test_small_rerun_reproduces_labels():
    res = M.run(300, quick=True)
    assert res["pairs"]["400/600"]["test2"]["label"] == "high overlap"
    assert res["overall"]["400/600"]["overall"].startswith("(c)")
