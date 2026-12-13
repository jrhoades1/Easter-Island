"""Round 7C positive control: harness sanity and the stored results."""

import json
from collections import Counter
from pathlib import Path

import pytest

from decipherment import round7c_positive_control as m

JSON = Path(__file__).resolve().parents[1] / "data" / "decipherment" / "round7c_positive_control.json"


@pytest.fixture(scope="module")
def source():
    src, ref = m.split_source()
    template = m.barthel_template()
    words = Counter(w for row in src for w in row)
    syllables = sorted({s for row in src for w in row for s in w})
    return src, ref, template, words, syllables


def test_template_matches_barthel_size(source):
    _src, _ref, template, _w, _s = source
    assert sum(n for _side, _num, n in template) == 14841


def test_clean_cipher_is_a_bijection_and_survives_the_stem_encoder(source):
    src, _ref, template, words, syllables = source
    cipher = m.Cipher("clean", syllables, words, 1, 0.0)
    corpus = m.encipher(cipher, src, template, "full", 1)
    assert corpus["tokens"] == 14841
    assert corpus["types"] == len(syllables)
    for code, counts in cipher.truth.items():
        assert len(counts) == 1


def test_noisy_corpus_drops_illegible_and_keeps_stem_encoding(source):
    src, _ref, template, words, syllables = source
    cipher = m.Cipher("light", syllables, words, 2, 0.0)
    corpus = m.encipher(cipher, src, template, "half", 2)
    assert corpus["tokens"] < sum(n for _s, _n, n in template[0::2])
    assert corpus["types"] > len(syllables)


def test_stored_results_have_every_cell():
    data = json.loads(JSON.read_text(encoding="utf-8"))
    assert data["reading"] is None
    cells = {(row["condition"], row["size"]) for row in data["summary"]}
    assert cells == {(c, s) for c in m.CONDITIONS for s in m.SIZES}
    for row in data["summary"]:
        assert row["track2_syllabic"]["n"] == m.REPLICATES
