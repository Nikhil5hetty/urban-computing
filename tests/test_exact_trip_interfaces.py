"""Exact-trip interface contract (UC-085, D-035): signatures, model fields, the hub-tracks
schema and the factory scenario that UC-086 to UC-089 build on in parallel.

If this test fails, someone changed a frozen exact-trip interface: that needs a decision
entry and an update here in the same PR (like tests/test_interfaces.py).
"""

from __future__ import annotations

import importlib
import inspect
from datetime import date
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from tests import factories
from urban_computing.assistant.trip_contract import (
    COUNTED_STATUSES,
    DayReplay,
    Itinerary,
    Leg,
    PlanB,
    TrackInfo,
    TripAnswer,
    TripQuestion,
    itinerary_key,
)
from urban_computing.data import schemas
from urban_computing.data.track_schema import HUB_TRACKS, HUB_TRACKS_KEY, HUB_TRACKS_NULLABLE

STUDY_YAML = Path(__file__).resolve().parents[1] / "config" / "study.yaml"

INTERFACE = {
    "urban_computing.assistant.itinerary": {
        "train_number": ["journey_id"],
        "find_stop": ["name", "arrivals"],
        "find_itineraries": ["question", "arrivals", "connections", "config"],
        "replay": ["itinerary", "question", "arrivals", "connections", "config", "hub_trips"],
        "plan_b": ["itinerary", "question", "arrivals", "connections", "config", "tracks"],
        "planned_tracks": ["itinerary", "days", "tracks"],
    },
    "urban_computing.assistant.trip_answer": {
        "trip_answer": ["question", "itinerary", "days", "vocab", "config", "plan_b", "tracks"],
        "verify_trip_answer": ["ans", "vocab", "config", "tol"],
        "trip_view_model": ["ans"],
    },
}
OWNER = {"urban_computing.assistant.itinerary": "UC-087",
         "urban_computing.assistant.trip_answer": "UC-088"}  # fmt: skip

FIELDS = {
    TripQuestion: ["origin", "destination", "change_at", "weekday_group", "depart_from",
                   "depart_to", "my_change_min", "question_id"],
    Leg: ["line", "train_no", "from_stop", "to_stop", "planned_dep", "planned_arr"],
    Itinerary: ["key", "legs", "change_at", "planned_change_min", "required_min", "offered",
                "planned_arrival", "n_days"],
    DayReplay: ["operating_day", "status", "cancelled", "required_min", "actual_change_min",
                "slack_min", "caught", "arrival_delay_min", "plan_b_source"],
    PlanB: ["leg", "wait_min", "extra_min", "planned_track", "source", "n_days"],
    TrackInfo: ["hub", "arrival_track", "departure_track", "varies", "n_days"],
    TripAnswer: ["question", "itinerary", "decision", "p_miss", "p_late", "explanations", "days",
                 "plan_b", "tracks", "judged_against", "provenance"],
}  # fmt: skip


@pytest.mark.parametrize("module_name", sorted(INTERFACE))
def test_module_exposes_frozen_signatures(module_name):
    mod = importlib.import_module(module_name)
    for fn_name, params in INTERFACE[module_name].items():
        fn = getattr(mod, fn_name, None)
        assert callable(fn), f"{module_name}.{fn_name} missing"
        actual = list(inspect.signature(fn).parameters)
        assert actual == params, f"{module_name}.{fn_name}: {actual} != {params}"


def _stub_args(fn) -> list:
    return [None] * len(inspect.signature(fn).parameters)


@pytest.mark.parametrize("module_name", sorted(INTERFACE))
def test_stubs_name_their_ticket(module_name):
    """Until the owner ticket merges, every stub raises NotImplementedError('UC-0xx')."""
    mod = importlib.import_module(module_name)
    for fn_name in INTERFACE[module_name]:
        fn = getattr(mod, fn_name)
        try:
            fn(*_stub_args(fn))
        except NotImplementedError as err:
            assert str(err) == OWNER[module_name], (fn_name, str(err))
        except Exception:  # noqa: BLE001 - implemented: real code may reject None inputs
            continue


@pytest.mark.parametrize("model", list(FIELDS), ids=lambda m: m.__name__)
def test_model_fields(model):
    assert list(model.model_fields) == FIELDS[model]


def test_contract_reuses_frozen_models():
    from urban_computing.assistant.contract import Explanation, Provenance

    assert TripAnswer.model_fields["provenance"].annotation is Provenance
    assert TripAnswer.model_fields["explanations"].annotation == list[Explanation]
    assert COUNTED_STATUSES == ("made", "missed_plan_b", "missed_no_plan_b")
    assert TripQuestion.model_fields["my_change_min"].default is None


def test_hub_tracks_schema():
    assert list(HUB_TRACKS) == ["hub", "operating_day", "journey_id", "trip_no", "admin",
                                "hrdf_time", "track", "sectors", "platform_sloid", "lv95_e",
                                "lv95_n"]  # fmt: skip
    assert HUB_TRACKS["operating_day"] == "date"
    assert HUB_TRACKS["lv95_e"] == HUB_TRACKS["lv95_n"] == "float"
    assert HUB_TRACKS_NULLABLE == {"hrdf_time", "sectors", "platform_sloid", "lv95_e", "lv95_n"}
    assert HUB_TRACKS_KEY == ("hub", "operating_day", "journey_id", "hrdf_time")
    assert "HUB_TRACKS" not in vars(schemas)  # data/schemas.py stays frozen


# ---------------------------------------------------------------------------- models


def _leg(line="S52", no="15201", a="Bern Bümpliz Nord", b="Bern", dep="07:20", arr="07:29"):
    return Leg(line=line, train_no=no, from_stop=a, to_stop=b, planned_dep=dep, planned_arr=arr)


def _itinerary(required=6.0, dep="07:34", arr="08:28", **overrides):
    legs = [_leg(), _leg("IC1", "701", "Bern", "Zürich HB", dep, arr)]
    gap = (int(dep[:2]) * 60 + int(dep[3:])) - (7 * 60 + 29)
    base = {"key": itinerary_key(legs), "legs": legs, "change_at": "Bern",
            "planned_change_min": float(gap), "required_min": required,
            "offered": required <= gap, "planned_arrival": arr, "n_days": 6}  # fmt: skip
    return Itinerary(**{**base, **overrides})


def test_itinerary_key_and_offered_flag():
    it = _itinerary()
    assert it.key == "S52#15201 07:20>07:29 | IC1#701 07:34>08:28"
    assert it.planned_change_min == 5.0 and not it.offered  # 5 min < T_pair 6: not offered
    assert _itinerary(required=4.0).offered
    other = _itinerary(arr="08:43")  # same trains, other planned time: another itinerary
    assert other.key != it.key
    with pytest.raises(ValidationError):
        _itinerary(offered=True)  # inconsistent with required_min / planned gap
    with pytest.raises(ValidationError):
        _itinerary(key="wrong")
    with pytest.raises(ValidationError):
        _itinerary(planned_change_min=4.0)
    direct = [_leg("IC1", "701", "Bern", "Zürich HB", "07:34", "08:28")]
    one = Itinerary(key=itinerary_key(direct), legs=direct, planned_arrival="08:28", n_days=1)
    assert one.offered and one.required_min is None


def test_trip_question_validation():
    q = factories.trip_question()
    assert q.change_at == "Bern" and q.my_change_min is None
    assert factories.trip_question(change_at=None).change_at is None
    for bad in ({"change_at": "Basel SBB"}, {"depart_from": "09:00"}, {"depart_to": "25:00"},
                {"my_change_min": 0}, {"destination": "Bern Bümpliz Nord"}):  # fmt: skip
        with pytest.raises(ValidationError):
            factories.trip_question(**bad)


def test_day_replay_statuses():
    day = date(2026, 10, 7)
    ic1 = _leg("IC1", "701", "Bern", "Zürich HB", "07:34", "08:28")
    ir16 = _leg("IR16", "2001", "Bern", "Zürich HB", "07:39", "08:54")
    made = DayReplay(operating_day=day, status="made", required_min=4.0, actual_change_min=5.0,
                     slack_min=1.0, caught=ic1, arrival_delay_min=1.0)  # fmt: skip
    plan_b = DayReplay(operating_day=day, status="missed_plan_b", required_min=6.0,
                       actual_change_min=1.0, slack_min=-5.0, caught=ir16,
                       arrival_delay_min=29.0, plan_b_source="connections")  # fmt: skip
    skipped = DayReplay(operating_day=day, status="not_planned")
    assert made.counted and plan_b.counted and not skipped.counted
    assert not DayReplay(operating_day=day, status="timetable_changed").counted
    with pytest.raises(ValidationError):
        DayReplay(operating_day=day, status="not_planned", slack_min=-1.0)
    with pytest.raises(ValidationError):
        DayReplay(operating_day=day, status="missed_plan_b", caught=ir16)  # no source
    with pytest.raises(ValidationError):
        DayReplay(operating_day=day, status="missed_no_plan_b", caught=ir16)
    with pytest.raises(ValidationError):
        DayReplay(operating_day=day, status="late")


def test_trip_answer_roundtrip():
    from urban_computing.assistant.contract import Explanation, Provenance

    day = date(2026, 10, 5)
    it = _itinerary()
    ir16 = _leg("IR16", "2001", "Bern", "Zürich HB", "07:39", "08:54")
    ans = TripAnswer(
        question=factories.trip_question(),
        itinerary=it,
        decision="risky",
        p_miss=1.0,
        p_late=1.0,
        explanations=[
            Explanation(
                sentence="On most weekdays you miss the change at Bern.",
                quantifier="most",
                summarizer="connection_slack_minutes:missed",
                truth=1.0,
                n=1,
            )
        ],
        days=[
            DayReplay(
                operating_day=day,
                status="missed_plan_b",
                required_min=6.0,
                actual_change_min=5.0,
                slack_min=-1.0,
                caught=ir16,
                arrival_delay_min=26.0,
                plan_b_source="connections",
            ),
            DayReplay(operating_day=date(2026, 10, 8), status="not_planned"),
        ],
        plan_b=PlanB(leg=ir16, wait_min=5.0, extra_min=26.0, planned_track="6"),
        tracks=TrackInfo(hub="Bern", arrival_track="4", departure_track="7", varies=True),
        provenance=Provenance(period="2026-10-01..2026-10-28", config_hash="test"),
    )
    assert TripAnswer.model_validate_json(ans.model_dump_json()) == ans
    assert [d.status for d in ans.counted_days()] == ["missed_plan_b"]
    assert ans.status_counts() == {"missed_plan_b": 1, "not_planned": 1}


# ---------------------------------------------------------------------------- factory


def test_factory_scenario_shape():
    sc = factories.exact_trip_scenario()
    arrivals, connections = sc["arrivals"], sc["connections"]
    factories.assert_schema(arrivals, schemas.ARRIVALS)
    factories.assert_schema(connections, schemas.CONNECTIONS)
    factories.assert_schema(sc["hub_tracks"], HUB_TRACKS)
    assert sc["days"] == list(factories.TRIP_DAYS) and len(sc["days"]) == 7
    # Every call of the three runs on every day (3 + 2 + 2), same journey id along a run.
    assert len(arrivals) == 7 * 7
    s52 = arrivals.loc[arrivals["line"] == "S52"]
    assert s52.groupby("operating_day")["journey_id"].nunique().eq(1).all()
    assert list(s52.loc[s52["operating_day"] == factories.TRIP_DAYS[0], "stop_name"]) == [
        "Riedbach", "Bern Bümpliz Nord", "Bern"]  # fmt: skip
    # Two Zürich-bound departures from Bern, planned gaps 5 and 10 min.
    assert sorted(connections["planned_gap_min"].unique()) == [5.0, 10.0]
    # Late feeder day: the 5-min change is gone (actual gap 1 min), the 10-min one holds.
    wed = connections.loc[connections["operating_day"] == factories.TRIP_WED]
    assert sorted(wed["actual_gap_min"]) == [1.0, 6.0]
    # IR16 on TRIP_THU: in Ist-Daten as cancelled, absent from the HRDF timetable.
    thu = arrivals.loc[(arrivals["operating_day"] == factories.TRIP_THU)
                       & (arrivals["line"] == "IR16")]  # fmt: skip
    assert thu["cancelled"].all()
    trips = sc["hub_trips"]
    ir16 = trips.loc[trips["trip_no"] == factories.TRIP_TRAIN_NO["IR16"], "operating_day"]
    assert factories.TRIP_THU not in set(ir16) and len(ir16) == 6
    # Timetable change: IR16 reaches Zürich HB at 09:09 on TRIP_CHANGED, else 08:54.
    zh = arrivals.loc[(arrivals["line"] == "IR16") & (arrivals["stop_name"] == "Zürich HB")]
    times = zh.set_index("operating_day")["planned_arrival"].dt.strftime("%H:%M")
    assert times[factories.TRIP_CHANGED] == "09:09"
    assert set(times.drop(factories.TRIP_CHANGED)) == {"08:54"}
    # Planned track of the IC1 differs on one day.
    tracks = sc["hub_tracks"]
    assert set(tracks.loc[tracks["trip_no"] == "701", "track"]) == {"7", "8"}


def test_factory_scenario_official_rule():
    """Under Bern's official 6-min minimum the 5-min pair is not offered, the 10-min one is."""
    from urban_computing.assistant.transfer import with_official

    config = yaml.safe_load(STUDY_YAML.read_text(encoding="utf-8"))
    sc = factories.exact_trip_scenario()
    annotated, _ = with_official(sc["connections"], config, sc["transfer_times"])
    assert set(annotated["t_pair"]) == {factories.TRIP_MIN_TRANSFER_BERN}
    offered = annotated.groupby("dep_line")["offered"].agg(lambda s: set(s.astype(bool)))
    assert offered["IC1"] == {False} and offered["IR16"] == {True}
