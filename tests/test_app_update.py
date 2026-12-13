"""UC-101 (D-040): decisions of the nightly updater (scripts/app_update.py)."""

from __future__ import annotations

import importlib.util
import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("app_update", ROOT / "scripts" / "app_update.py")
upd = importlib.util.module_from_spec(spec)
sys.modules["app_update"] = upd
spec.loader.exec_module(upd)


def test_only_days_after_the_window_are_added():
    published = [date(2026, 12, d) for d in (9, 10, 11, 12, 13)]
    assert upd.days_to_add(date(2026, 12, 11), published) == [date(2026, 12, 12),
                                                               date(2026, 12, 13)]  # fmt: skip
    assert upd.days_to_add(date(2026, 12, 13), published) == []


def test_a_new_day_is_appended_and_the_oldest_drops_out():
    old = pd.DataFrame({"operating_day": pd.to_datetime(["2026-09-12", "2026-09-13", "2026-12-11"]),
                        "x": [1, 2, 3]})  # fmt: skip
    new = pd.DataFrame({"operating_day": pd.to_datetime(["2026-12-12"]), "x": [4]})
    merged = upd.merge_day(old, new, first_day=date(2026, 9, 13))
    assert list(merged["x"]) == [2, 3, 4]
    assert list(upd.merge_day(None, new, date(2026, 9, 13))["x"]) == [4]


def test_newer_release_by_file_name():
    built = "OeV_Sammlung_CH_HRDF_5_40_41_2027_20261211_212803.zip"
    assert upd.newer_release(None, built)
    assert upd.newer_release(built, "OeV_Sammlung_CH_HRDF_5_40_41_2027_20261215_211000.zip")
    assert not upd.newer_release(built, built)
    assert not upd.newer_release(built, "OeV_Sammlung_CH_HRDF_5_40_41_2027_20261208_214500.zip")
    import re

    assert re.search(upd.TIMETABLE_PATTERN, built)


def test_app_clears_its_caches_once_after_an_update(tmp_path):
    import app.data as app_data

    app_data._SEEN.clear()
    assert not app_data.updated_since_last_check(tmp_path)  # first look: no stamp, no clear
    stamp = tmp_path / app_data.UPDATE_STAMP
    stamp.parent.mkdir(parents=True)
    stamp.write_text("2026-12-13T03:20:00+00:00\n")
    assert app_data.updated_since_last_check(tmp_path)  # new stamp: clear once
    assert not app_data.updated_since_last_check(tmp_path)
    app_data._SEEN.clear()
