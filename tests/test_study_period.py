"""UC-103 (D-041): the study runs on 13 weeks, 12 Sep - 11 Dec 2026, split into two halves."""

from __future__ import annotations

import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DATA = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))["data"]


def test_period_is_thirteen_weeks_on_the_2026_timetable():
    start, end = DATA["period"]["start"], DATA["period"]["end"]
    assert (start, end) == (date(2026, 9, 12), date(2026, 12, 11))
    assert (end - start).days + 1 == 91
    assert end < date(2026, 12, 13)  # the 2027 timetable starts on 13 Dec 2026


def test_halves_are_disjoint_contiguous_and_cover_the_period():
    (a0, a1), (b0, b1) = DATA["halves"]["first"], DATA["halves"]["second"]
    assert a0 == DATA["period"]["start"] and b1 == DATA["period"]["end"]
    assert b0 - a1 == timedelta(days=1)
    assert abs((a1 - a0).days - (b1 - b0).days) <= 1


def test_download_period_comes_from_the_config():
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "study_period.py")],
                         check=True, capture_output=True, text=True).stdout  # fmt: skip
    assert out.strip() == "2026-09-12:2026-12-11"
    target = (ROOT / "Makefile").read_text().split("\ndata-download:")[1].split("\n\n")[0]
    assert "$(STUDY_PERIOD)" in target and "2026-10" not in target
