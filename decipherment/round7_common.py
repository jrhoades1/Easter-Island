"""Shared loader for the round 7 drift and second-calendar tests (stdlib only)."""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = REPO_ROOT / "data" / "decipherment" / "transcriptions" / "barthel_ceipp.csv"


def load_rows(path: Path = CSV_PATH) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def side_streams(rows: list[dict[str, str]]) -> dict[tuple[str, str], list[dict[str, str]]]:
    """Signed rows (sign number present) per (tablet, side) in reading order."""
    out: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        if row["sign"]:
            out[(row["tablet"], row["side"])].append(row)
    return out


def tablet_streams(rows: list[dict[str, str]]) -> dict[str, list[dict[str, str]]]:
    out: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        if row["sign"]:
            out[row["tablet"]].append(row)
    return out
