"""Locks Round 8B: collapsed-inventory sound power."""

import json
from pathlib import Path

from decipherment import round8b_collapsed_power as r8

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data" / "decipherment" / "round8b_collapsed_power.json").read_text())


def test_protocol_is_committed_and_reading_is_none():
    assert (ROOT / "docs" / "decipherment" / "round8b_collapsed_power_protocol.md").exists()
    assert DATA["reading"] is None


def test_attach_map_keeps_core_and_assigns_every_type():
    lines = [["a", "b", "a", "c", "b", "a", "d", "b", "a", "c", "a", "b"]]
    mapping = r8.attach_map(lines, k=2, rounds=2)
    assert mapping["a"] == "a" and mapping["b"] == "b"
    assert set(mapping) == {"a", "b", "c", "d"}
    assert set(mapping.values()) <= {"a", "b"}


def test_freq_res_map_collapses_tail():
    lines = [["a"] * 5 + ["b"] * 3 + ["c"] * 2 + ["d"]]
    mapping = r8.freq_res_map(lines, k=2)
    assert mapping == {"a": "a", "b": "b", "c": "RES", "d": "RES"}


def test_frequency_shape_ignores_order():
    rows, ref = r8.source_rows()
    stats = r8.Stats(ref)
    lines = [["a", "b", "a", "c", "b", "a", "a", "b", "c", "a"]]
    shuffled = [["c", "a", "b", "a", "a", "b", "c", "a", "a", "b"]]
    assert stats(lines)["D"] == stats(shuffled)["D"]


def test_oracle_collapse_restores_syllabary_label_at_barthel_size():
    p = DATA["power"]
    assert p["oracle|track2|split"]["syllabary_pass"] == 10
    assert p["oracle|track2|split"]["logo_called_syllabic"] == 0
    assert p["stem|track2|split"]["syllabary_pass"] == 0


def test_attach_collapse_is_empowered_but_not_discriminating():
    cell = DATA["power"]["attach_52|track2|split"]
    assert cell["empowered"] is True
    assert cell["discriminating"] is False
    assert cell["logo_called_syllabic"] == 10


def test_frequency_shape_fails_shuffled_false_positive_gate():
    for collapse in r8.COLLAPSES:
        for noise in r8.NOISES:
            assert DATA["power"][f"{collapse}|freq|{noise}"]["empowered"] is False


def test_real_tablet_scores_recorded():
    real = DATA["real"]
    assert set(real) == set(r8.REAL_COLLAPSES)
    assert real["stem"]["track2"] == "mixed"
    assert real["attach_52"]["classes"] == 52
