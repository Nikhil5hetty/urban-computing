"""UC-087: exact trip finder, per-day replay, plan B and planned tracks (D-035).

All fixture tests run on `tests/factories.exact_trip_scenario()` with the connections
annotated by `with_official(..., trip_transfer_times())` (Bern T_pair = 6 min).
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from tests import factories as f
from urban_computing.assistant.itinerary import (
    find_itineraries,
    find_stop,
    plan_b,
    planned_tracks,
    replay,
    train_number,
)
from urban_computing.assistant.transfer import with_official

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
WEEKDAYS = [d for d in f.TRIP_DAYS if d.weekday() < 5]
IC1_KEY = "S52#15201 07:20>07:29 | IC1#701 07:34>08:28"
IR16_KEY = "S52#15201 07:20>07:29 | IR16#2001 07:39>08:54"
IR16_CHANGED_KEY = "S52#15201 07:20>07:29 | IR16#2001 07:39>09:09"


@pytest.fixture(scope="module")
def sc() -> dict:
    scenario = f.exact_trip_scenario()
    annotated, _ = with_official(scenario["connections"], CONFIG, scenario["transfer_times"])
    return {**scenario, "annotated": annotated}


def _its(sc, question=None, arrivals=None, connections=None):
    q = question or f.trip_question()
    a = sc["arrivals"] if arrivals is None else arrivals
    c = sc["annotated"] if connections is None else connections
    return {it.key: it for it in find_itineraries(q, a, c, CONFIG)}


def _by_day(days):
    return {d.operating_day: d for d in days}


# ---------------------------------------------------------------------------- names


def test_train_number():
    assert train_number("ch:1:sjyid:100015:16223-002") == "16223"
    assert train_number(f.TRIP_JOURNEYS["IC1"]) == "701"
    assert train_number("  80:800693:3040:000 ") == "80:800693:3040:000"
    assert train_number("J1") == "J1"


def test_find_stop(sc):
    a = sc["arrivals"]
    assert find_stop("Bern", a) == "Bern"  # exact, although a prefix of another stop
    assert find_stop("zurich hb", a) == "Zürich HB"  # case and accents
    assert find_stop("  BERN BUMPLIZ NORD ", a) == "Bern Bümpliz Nord"
    assert find_stop("Ried", a) == "Riedbach"  # unique prefix
    assert find_stop("Bumpliz Nord", a) == "Bern Bümpliz Nord"  # unique word start
    with pytest.raises(ValueError, match="no stop"):
        find_stop("Basel SBB", a)
    with pytest.raises(ValueError, match="ambiguous") as err:
        find_stop("Be", a)
    assert "Bern" in str(err.value) and "Bern Bümpliz Nord" in str(err.value)


# ---------------------------------------------------------------------------- finder


def test_find_itineraries_three_combinations(sc):
    its = find_itineraries(f.trip_question(), sc["arrivals"], sc["annotated"], CONFIG)
    assert [it.key for it in its] == [IC1_KEY, IR16_KEY, IR16_CHANGED_KEY]
    ic1, ir16, changed = its
    assert ic1.planned_change_min == 5.0 and ic1.required_min == 6.0 and not ic1.offered
    assert ic1.n_days == 6 and ic1.planned_arrival == "08:28" and ic1.change_at == "Bern"
    assert [(g.line, g.train_no, g.from_stop, g.to_stop) for g in ic1.legs] == [
        ("S52", "15201", "Bern Bümpliz Nord", "Bern"),
        ("IC1", "701", "Bern", "Zürich HB"),
    ]
    assert ir16.offered and ir16.n_days == 5 and ir16.planned_change_min == 10.0
    assert changed.offered and changed.n_days == 1 and changed.planned_arrival == "09:09"


def test_find_itineraries_weekday_group_and_window(sc):
    every = _its(sc, f.trip_question(weekday_group="all"))
    assert every[IC1_KEY].n_days == 7  # the Saturday counts only for "all"
    assert _its(sc, f.trip_question(weekday_group="weekend"))[IC1_KEY].n_days == 1
    assert _its(sc, f.trip_question(depart_from="07:30", depart_to="08:00")) == {}
    assert set(_its(sc, f.trip_question(depart_from="07:20", depart_to="07:20"))) == {
        IC1_KEY, IR16_KEY, IR16_CHANGED_KEY}  # fmt: skip
    with pytest.raises(ValueError, match="t_pair"):
        find_itineraries(f.trip_question(), sc["arrivals"], sc["connections"], CONFIG)


def test_find_itineraries_resolves_typed_names(sc):
    q = f.trip_question(origin="bumpliz nord", destination="zurich")
    assert list(_its(sc, q)) == [IC1_KEY, IR16_KEY, IR16_CHANGED_KEY]


def test_direct_trip_and_first_stop_cut(sc):
    q = f.trip_question(origin="Bern", change_at=None)
    its = _its(sc, q)
    assert list(its) == ["IC1#701 07:32>08:28", "IR16#2001 07:37>08:54", "IR16#2001 07:37>09:09"]
    ic1 = its["IC1#701 07:32>08:28"]
    assert len(ic1.legs) == 1 and ic1.required_min is None and ic1.offered and ic1.n_days == 6
    # A train starting at the origin has no arrival row there: not found (D-035 cut).
    a = sc["arrivals"]
    first_stop = a.loc[~((a["line"] == "IC1") & (a["stop_name"] == "Bern"))]
    assert not any(k.startswith("IC1") for k in _its(sc, q, arrivals=first_stop))


# ---------------------------------------------------------------------------- replay


def test_replay_ic1_official(sc):
    it = _its(sc)[IC1_KEY]
    days = replay(it, f.trip_question(), sc["arrivals"], sc["annotated"], CONFIG)
    assert [d.operating_day for d in days] == WEEKDAYS
    by = _by_day(days)
    assert all(d.required_min == 6.0 for d in days)
    for day in WEEKDAYS:
        if day == f.TRIP_THU:
            continue
        d = by[day]
        assert d.status == "missed_plan_b" and d.plan_b_source == "connections"
        assert (d.caught.line, d.caught.train_no) == ("IR16", "2001") and not d.cancelled
    assert by[f.TRIP_DAYS[0]].arrival_delay_min == 26.0
    assert by[f.TRIP_DAYS[0]].slack_min == -1.0 and by[f.TRIP_DAYS[0]].actual_change_min == 5.0
    assert by[f.TRIP_WED].arrival_delay_min == 29.0 and by[f.TRIP_WED].slack_min == -5.0
    assert by[f.TRIP_CHANGED].arrival_delay_min == 41.5  # IR16 at 09:09 + 0.5 that day
    thu = by[f.TRIP_THU]
    assert thu.status == "missed_no_plan_b" and thu.caught is None and not thu.cancelled
    # Same result with the HRDF hub trips: S52 and IC1 are planned every day.
    with_trips = replay(it, f.trip_question(), sc["arrivals"], sc["annotated"], CONFIG,
                        sc["hub_trips"])  # fmt: skip
    assert with_trips == days


def test_replay_ic1_own_change_time(sc):
    it = _its(sc)[IC1_KEY]
    q = f.trip_question(my_change_min=4)
    by = _by_day(replay(it, q, sc["arrivals"], sc["annotated"], CONFIG))
    assert all(d.required_min == 4.0 for d in by.values())
    for day, d in by.items():
        if day == f.TRIP_WED:
            assert d.status == "missed_plan_b" and d.slack_min == -3.0
            assert d.caught.line == "IR16" and d.arrival_delay_min == 29.0
        else:
            assert d.status == "made" and d.caught == it.legs[1] and d.slack_min >= 0
    assert by[f.TRIP_FRI].arrival_delay_min == 6.0 and by[f.TRIP_FRI].slack_min == 0.0


def test_replay_ir16_hub_trips(sc):
    it = _its(sc)[IR16_KEY]
    q = f.trip_question()
    by = _by_day(replay(it, q, sc["arrivals"], sc["annotated"], CONFIG, sc["hub_trips"]))
    assert by[f.TRIP_THU].status == "not_planned"
    assert by[f.TRIP_CHANGED].status == "timetable_changed"
    made = [d for day, d in by.items() if day not in (f.TRIP_THU, f.TRIP_CHANGED)]
    assert len(made) == 4 and all(d.status == "made" and d.caught == it.legs[1] for d in made)
    assert by[f.TRIP_WED].slack_min == 0.0 and by[f.TRIP_WED].arrival_delay_min == 3.0
    # Without the HRDF hub trips the cancelled IR16 is a miss on a planned day.
    by = _by_day(replay(it, q, sc["arrivals"], sc["annotated"], CONFIG))
    thu = by[f.TRIP_THU]
    assert thu.status == "missed_no_plan_b" and thu.cancelled and thu.slack_min is None
    assert by[f.TRIP_CHANGED].status == "timetable_changed"


def test_replay_changed_itinerary_sees_the_normal_days_as_changed(sc):
    it = _its(sc)[IR16_CHANGED_KEY]
    by = _by_day(replay(it, f.trip_question(), sc["arrivals"], sc["annotated"], CONFIG,
                        sc["hub_trips"]))  # fmt: skip
    assert by[f.TRIP_CHANGED].status == "made" and by[f.TRIP_CHANGED].arrival_delay_min == 0.5
    assert {d.status for day, d in by.items() if day != f.TRIP_CHANGED} == {"timetable_changed"}


def test_replay_no_data_when_actual_gap_missing(sc):
    c = sc["annotated"].copy()
    row = (c["operating_day"] == f.TRIP_TUE) & (c["dep_line"] == "IC1")
    c.loc[row, "actual_gap_min"] = np.nan
    it = _its(sc)[IC1_KEY]
    by = _by_day(replay(it, f.trip_question(), sc["arrivals"], c, CONFIG))
    assert by[f.TRIP_TUE].status == "no_data" and not by[f.TRIP_TUE].counted
    assert by[f.TRIP_DAYS[0]].status == "missed_plan_b"


def test_replay_cancelled_feeder(sc):
    a = sc["arrivals"].copy()
    sel = (a["operating_day"] == f.TRIP_TUE) & (a["line"] == "S52")
    a.loc[sel, "cancelled"] = True
    a.loc[sel, ["actual_arrival"]] = pd.NaT
    c = sc["annotated"]
    c = c.loc[~((c["operating_day"] == f.TRIP_TUE) & (c["arr_line"] == "S52"))]  # D-009
    it = _its(sc)[IC1_KEY]
    tue = _by_day(replay(it, f.trip_question(), a, c, CONFIG))[f.TRIP_TUE]
    assert tue.status == "missed_no_plan_b" and tue.cancelled and tue.caught is None


def test_plan_b_falls_back_to_arrivals(sc):
    c = sc["annotated"]
    no_ir16 = c.loc[c["dep_line"] != "IR16"]
    it = _its(sc)[IC1_KEY]
    by = _by_day(replay(it, f.trip_question(), sc["arrivals"], no_ir16, CONFIG))
    mon = by[f.TRIP_DAYS[0]]
    assert mon.status == "missed_plan_b" and mon.plan_b_source == "arrivals_fallback"
    assert mon.caught.line == "IR16" and mon.arrival_delay_min == 26.0
    # The IR16's hub arrival (07:37) stands in for its departure: 07:33 + 6 > 07:37.
    assert by[f.TRIP_WED].status == "missed_no_plan_b"
    pb = plan_b(it, f.trip_question(), sc["arrivals"], no_ir16, CONFIG, sc["hub_tracks"])
    assert pb.source == "arrivals_fallback" and pb.leg.train_no == "2001"
    assert pb.leg.planned_dep == "07:37" and pb.wait_min == 3.0 and pb.extra_min == 26.0


# ---------------------------------------------------------------------------- plan B, tracks


def test_plan_b_ic1(sc):
    it = _its(sc)[IC1_KEY]
    pb = plan_b(it, f.trip_question(), sc["arrivals"], sc["annotated"], CONFIG, sc["hub_tracks"])
    assert (pb.leg.line, pb.leg.train_no) == ("IR16", "2001")
    assert (pb.leg.from_stop, pb.leg.to_stop) == ("Bern", "Zürich HB")
    assert (pb.leg.planned_dep, pb.leg.planned_arr) == ("07:39", "08:54")
    assert pb.wait_min == 5.0 and pb.extra_min == 26.0 and pb.planned_track == "6"
    assert pb.source == "connections" and pb.n_days == 4  # Mon, Tue, Wed, Fri (not cancelled)
    no_tracks = plan_b(it, f.trip_question(), sc["arrivals"], sc["annotated"], CONFIG)
    assert no_tracks.planned_track is None
    direct_q = f.trip_question(origin="Bern", change_at=None)
    direct = _its(sc, direct_q)["IC1#701 07:32>08:28"]
    assert plan_b(direct, direct_q, sc["arrivals"], sc["annotated"], CONFIG) is None
    # The last train of the scenario has no later train.
    ir16 = _its(sc)[IR16_KEY]
    assert plan_b(ir16, f.trip_question(), sc["arrivals"], sc["annotated"], CONFIG) is None


def test_planned_tracks(sc):
    it = _its(sc)[IC1_KEY]
    days = replay(it, f.trip_question(), sc["arrivals"], sc["annotated"], CONFIG)
    info = planned_tracks(it, days, sc["hub_tracks"])
    assert info.hub == "Bern" and info.arrival_track == "4" and info.departure_track == "7"
    assert info.varies and info.n_days == 6  # IC1 on track 8 on TRIP_FRI
    steady = [d for d in days if d.operating_day != f.TRIP_FRI]
    assert not planned_tracks(it, steady, sc["hub_tracks"]).varies
    other_hub = sc["hub_tracks"].assign(hub="Olten")
    assert planned_tracks(it, days, other_hub) is None
    assert planned_tracks(it, days, sc["hub_tracks"].iloc[0:0]) is None
    direct_q = f.trip_question(origin="Bern", change_at=None)
    direct = _its(sc, direct_q)["IC1#701 07:32>08:28"]
    assert planned_tracks(direct, days, sc["hub_tracks"]) is None


def test_planned_tracks_hrdf_time_and_padded_trip_numbers(sc):
    """HRDF trip numbers are zero-padded ('000701'); a train with an arrival and a
    departure row at the hub gets the row at the leg's planned time."""
    it = _its(sc)[IC1_KEY]
    days = replay(it, f.trip_question(), sc["arrivals"], sc["annotated"], CONFIG)
    t = sc["hub_tracks"].copy()
    t["trip_no"] = t["trip_no"].str.zfill(6)
    t["journey_id"] = "other"
    extra = t.loc[t["trip_no"] == "000701"].assign(hrdf_time="0732", track="9")
    info = planned_tracks(it, days, pd.concat([extra, t], ignore_index=True))
    assert info.departure_track == "7" and info.arrival_track == "4"


def test_determinism(sc):
    q = f.trip_question()
    a, c = sc["arrivals"], sc["annotated"]
    first = find_itineraries(q, a, c, CONFIG)
    shuffled_a = a.sample(frac=1.0, random_state=CONFIG["study"]["seed"])
    shuffled_c = c.sample(frac=1.0, random_state=CONFIG["study"]["seed"])
    second = find_itineraries(q, shuffled_a, shuffled_c, CONFIG)
    assert first == second
    for it in first:
        assert replay(it, q, a, c, CONFIG, sc["hub_trips"]) == replay(
            it, q, shuffled_a, shuffled_c, CONFIG, sc["hub_trips"]
        )


# ---------------------------------------------------------------------------- real data


def _processed() -> Path:
    override = os.environ.get("UC_PROCESSED_DIR")
    return Path(override) if override else ROOT / CONFIG["data"]["processed_dir"]


@pytest.mark.realdata
def test_spike_cases_on_october_data():
    """D-035 spike cases (Bern Bümpliz Nord -> Bern -> Zürich HB, weekdays 07:00-08:00).
    Command: `uv run pytest -m realdata tests/test_itinerary.py` (UC_PROCESSED_DIR may point
    at another data/processed)."""
    from urban_computing.data.transfer_times import load_transfer_times

    p = _processed()
    names = ["arrivals", "connections", "hub_journeys", "hrdf_hub_trips"]
    if (
        not all((p / f"{n}.parquet").exists() for n in names)
        or not (p / "transfer_times.json").exists()
    ):
        pytest.skip(f"processed October data not under {p}")
    arrivals = pd.read_parquet(p / "arrivals.parquet")
    connections, _ = with_official(
        pd.read_parquet(p / "connections.parquet"),
        CONFIG,
        load_transfer_times(p / "transfer_times.json"),
        pd.read_parquet(p / "hub_journeys.parquet"),
    )
    hub_trips = pd.read_parquet(p / "hrdf_hub_trips.parquet")
    q = f.trip_question(origin="Bumpliz Nord", question_id=None)
    its = find_itineraries(q, arrivals, connections, CONFIG)
    by_key = {it.key: it for it in its}
    ic1 = [it for it in its if it.legs[0].line == "S52" and it.legs[1].line == "IC1"]
    assert ic1 and ic1[0].legs[0].planned_dep == "07:19" and ic1[0].legs[1].planned_dep == "07:31"
    assert not ic1[0].offered and ic1[0].required_min == 6.0
    ir16 = [k for k in by_key if "IR16#2163" in k]
    assert len(ir16) >= 2  # 08:54 and the construction-timetable variants
    normal = by_key[next(k for k in ir16 if k.endswith("08:54"))]
    days = replay(normal, q, arrivals, connections, CONFIG, hub_trips)
    changed = {d.operating_day for d in days if d.status == "timetable_changed"}
    assert {date(2026, 10, d) for d in (12, 13, 14, 15, 16)} <= changed
    ic81 = next(it for it in its if it.legs[-1].line == "IC81" and it.legs[-1].train_no == "809")
    days = replay(ic81, q, arrivals, connections, CONFIG, hub_trips)
    late = [d for d in days if d.operating_day >= date(2026, 10, 19)]
    assert late and all(d.status == "not_planned" for d in late)  # observed from 19 Oct
