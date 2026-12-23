"""UC-101 (D-040): the timetable passengers travel on, from an HRDF release.

A hand-written mini HRDF in the real column layout (HaCon HRDF 5.40; the 2027 release of
11 Dec 2026 was checked for the *Z / *G / *L / route-line layout): an S52 Bümpliz Nord ->
Bern, an IR16 Bern -> Zürich HB (both daily), an IC1 Bern -> Zürich HB that runs only on the
second day, a bus with one rail stop (dropped) and a pass-through.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import pytest

from urban_computing.assistant import planner
from urban_computing.assistant.planner import (
    NEW_TIMETABLE_REASON,
    ConnectionCheck,
    PlannerQuery,
    planned_itineraries,
    search_planned,
)
from urban_computing.assistant.trip_contract import Itinerary, Leg, itinerary_key
from urban_computing.data import planned_trips as pt

BUMPLIZ, BERN, ZURICH, OLTEN, BUS = "8507010", "8507000", "8503000", "8500218", "8590001"
NAMES = {BUMPLIZ: "Bern Bümpliz Nord", BERN: "Bern", ZURICH: "Zürich HB", OLTEN: "Olten"}
RAIL = set(NAMES)
HUBS = {"Zürich HB": ZURICH, "Bern": BERN, "Olten": OLTEN}
CONFIG = {"connections": {"hubs": ["Zürich HB", "Bern", "Olten"], "planned_gap_minutes": [2, 15]}}


def _arrivals(s52_at_origin: bool = True) -> pd.DataFrame:
    """One ARRIVALS row per stop; the S52 (16223) has a row at Bern Bümpliz Nord unless it
    starts there (`s52_at_origin` False: ARRIVALS hold no times at a train's first stop)."""
    sjy = "ch:1:sjyid:100015:{}-001"
    return pd.DataFrame({"stop_id": list(NAMES), "stop_name": list(NAMES.values()),
                         "journey_id": [sjy.format("16223" if s52_at_origin else "99999")
                                        for _ in NAMES]})  # fmt: skip


def _stop(number: str, name: str, arr: str = "", dep: str = "") -> str:
    return f"{number} {name:<21}{arr:>6} {dep:>6}"


def _trip(no: str, admin: str, cat: str, line: str, ve_bits: str, stops: list[str]) -> list[str]:
    first, last = stops[0][:7], stops[-1][:7]
    out = [f"*Z {no} {admin}   101", f"*G {cat:<3} {first} {last}",
           f"*A VE {first} {last} {ve_bits}"]  # fmt: skip
    if line:
        out.append(f"*L {line:<8} {first} {last}")
    return out + stops


def _hrdf(path: Path) -> Path:
    fplan = (
        _trip("016223", "000033", "S", "52", "000000", [
            _stop(BUMPLIZ, "Bern Bümpliz Nord", "", "00719"),
            _stop("8507009", "Bern Stöckacker", "00721", "00721"),
            _stop(BERN, "Bern", "00726", "")])
        + _trip("002163", "000011", "IR", "16", "000000", [
            _stop(BERN, "Bern", "", "00736"),
            _stop("0000132", "Bahn-2000-Strecke", "-00800", "-00800"),
            _stop(OLTEN, "Olten", "-00800", "-00800"),
            _stop(ZURICH, "Zürich HB", "00854", "")])
        + _trip("000707", "000011", "IC", "1", "000002", [
            _stop(BERN, "Bern", "", "00732"), _stop(ZURICH, "Zürich HB", "00828", "")])
        + _trip("000099", "000801", "B", "", "000000", [
            _stop(BERN, "Bern", "", "00740"), _stop(BUS, "Bern, Bahnhof", "00745", "")])
    )  # fmt: skip
    with ZipFile(path, "w") as z:
        z.writestr("FPLAN", "\n".join(fplan) + "\n")
        # 2 padding bits + days; 000002 = only the second day (bit index 3): 0b0001 -> "1"
        z.writestr("BITFELD", "000002 D0\n")
        z.writestr("ECKDATEN", "13.12.2026\n11.12.2027\nFahrplan 2027$11.12.2026$5.40.41$INFO+\n")
        z.writestr("UMSTEIGB", f"9999999 05 05 Default\n{BERN} 06 06 Bern\n{ZURICH} 07 07 Zürich\n")
        z.writestr("UMSTEIGZ", f"{BERN} 016223 000033 000707 000011 004\n")
        zugart = [
            "IC   1 A  0 IC       0        #001",
            "IR   2 A  0 IR       0        #002",
            "S    5 A  0 S        0        #003",
            "B    6 A  0 B        0        #004",
        ]
        z.writestr("ZUGART", "\n".join(zugart) + "\n")
    return path


@pytest.fixture(scope="module")
def timetable(tmp_path_factory) -> pt.Timetable:
    base = tmp_path_factory.mktemp("hrdf")
    out = pt.build(_hrdf(base / "release_2027.zip"), RAIL, HUBS, base / "planned")
    return pt.Timetable.load(out)


def test_rail_trips_lines_and_stops(timetable):
    stops = timetable.stops
    assert set(stops["line"]) == {"S52", "IR16", "IC1"}  # the bus has one rail stop: dropped
    ir16 = stops.loc[stops["line"] == "IR16"]
    assert list(ir16["stop"]) == [BERN, ZURICH]  # pass-through Olten and non-rail point dropped
    assert list(stops.loc[stops["line"] == "S52", "trip_no"].unique()) == ["16223"]
    s52_bern = stops.loc[(stops["line"] == "S52") & (stops["stop"] == BERN)].iloc[0]
    assert (s52_bern["arr_min"], s52_bern["route_index"]) == (446, 2)
    assert timetable.meta["counts"]["rail_trips"] == 3
    assert (timetable.start, timetable.end) == (date(2026, 12, 13), date(2027, 12, 11))
    assert timetable.covers(date(2026, 12, 15)) and not timetable.covers(date(2026, 12, 12))


def test_operating_days_and_minimum(timetable):
    first, second = timetable.on(date(2026, 12, 13)), timetable.on(date(2026, 12, 14))
    assert "IC1" not in set(first["line"]) and "IC1" in set(second["line"])
    assert timetable.minimum("Bern", "16223", "000033", "S", "707", "000011", "IC") == 4.0  # pair
    assert timetable.minimum("Bern", "16223", "000033", "S", "2163", "000011", "IR") == 6.0
    assert timetable.minimum("Olten", "1", "x", "IC", "2", "y", "IC") == 5.0  # network default


def test_itineraries_direct_and_via_hub(timetable):
    q = PlannerQuery(origin="Bern Bümpliz Nord", destination="Zürich HB",
                     travel_date=date(2026, 12, 14), depart_after="07:00")  # fmt: skip
    its = planned_itineraries(q, timetable, "Bern Bümpliz Nord", "Zürich HB", NAMES, CONFIG)
    keys = [it.key for it in its]
    assert keys == [
        "S52#16223 07:19>07:26 | IC1#707 07:32>08:28",  # 6 min >= the pair's 4 min
        "S52#16223 07:19>07:26 | IR16#2163 07:36>08:54",  # 10 min >= Bern's 6 min
    ]
    assert its[1].planned_change_min == 10 and its[1].required_min == 6 and its[1].offered
    q13 = q.model_copy(update={"travel_date": date(2026, 12, 13)})  # IC1 does not run
    assert [it.legs[1].line for it in
            planned_itineraries(q13, timetable, "Bern Bümpliz Nord", "Zürich HB", NAMES, CONFIG)
            ] == ["IR16"]  # fmt: skip
    late = q.model_copy(update={"depart_after": "07:20"})
    assert planned_itineraries(late, timetable, "Bern Bümpliz Nord", "Zürich HB", NAMES,
                               CONFIG) == []  # fmt: skip
    direct = planned_itineraries(q.model_copy(update={"origin": "Bern"}), timetable, "Bern",
                                 "Zürich HB", NAMES, CONFIG)  # fmt: skip
    assert [it.key for it in direct] == ["IC1#707 07:32>08:28", "IR16#2163 07:36>08:54"]


def test_search_keeps_history_and_flags_new_connections(timetable, monkeypatch):
    """The IR16 combination has history (same trains, same times at Bern): its check is kept
    with the timetable's itinerary; the IC1 one is new."""
    legs = [Leg(line="S52", train_no="16223", from_stop="Bern Bümpliz Nord", to_stop="Bern",
                planned_dep="07:20", planned_arr="07:26"),
            Leg(line="IR16", train_no="2163", from_stop="Bern", to_stop="Zürich HB",
                planned_dep="07:36", planned_arr="08:54")]  # fmt: skip
    old = Itinerary(key=itinerary_key(legs), legs=legs, change_at="Bern", planned_change_min=10,
                    required_min=6, offered=True, planned_arrival="08:54", n_days=20)  # fmt: skip
    history = ConnectionCheck(itinerary=old, day_type="weekday", change_days=20, change_made=20,
                              change_missed=0, p_miss=0.0, verdict="safe")  # fmt: skip
    monkeypatch.setattr(planner, "search", lambda *a, **k: [history])
    monkeypatch.setattr(planner.itin, "find_stop", lambda name, arrivals: name)
    arrivals = _arrivals()
    q = PlannerQuery(origin="Bern Bümpliz Nord", destination="Zürich HB",
                     travel_date=date(2026, 12, 14), depart_after="07:00")  # fmt: skip
    checks = search_planned(q, timetable, arrivals, pd.DataFrame(), None, {**CONFIG,
                            "exact_trip": {"yardstick": "planned"}})  # fmt: skip
    by_line = {c.itinerary.legs[1].line: c for c in checks}
    assert by_line["IR16"].verdict == "safe" and by_line["IR16"].change_days == 20
    assert by_line["IR16"].itinerary.legs[0].planned_dep == "07:19"  # the timetable's own time
    assert by_line["IC1"].verdict is None
    assert by_line["IC1"].no_verdict_reason == NEW_TIMETABLE_REASON.format(year="2027")
    assert {c.timetable for c in checks} == {"timetable 2027"}
    note = planner.list_view_model(q, checks)["day_note"]
    assert note.startswith("Connections of the timetable 2027 on Mon 14 Dec 2026")


def _ir16_history(s52_dep: str, s52_arr: str, ir16_dep: str, ir16_arr: str) -> Itinerary:
    legs = [Leg(line="S52", train_no="16223", from_stop="Bern Bümpliz Nord", to_stop="Bern",
                planned_dep=s52_dep, planned_arr=s52_arr),
            Leg(line="IR16", train_no="2163", from_stop="Bern", to_stop="Zürich HB",
                planned_dep=ir16_dep, planned_arr=ir16_arr)]  # fmt: skip
    gap = planner.minutes_of(ir16_dep) - planner.minutes_of(s52_arr)
    return Itinerary(key=itinerary_key(legs), legs=legs, change_at="Bern", planned_change_min=gap,
                     required_min=6, offered=True, planned_arrival=ir16_arr, n_days=20)  # fmt: skip


@pytest.mark.parametrize(("times", "matched"), [
    (("07:17", "07:24", "07:36", "08:54"), True),   # moved by 2 min (D-042)
    (("07:04", "07:11", "07:21", "08:39"), True),   # moved by 15 min: the limit
    (("06:59", "07:06", "07:16", "08:34"), False),  # moved by 20 min: another train slot
])  # fmt: skip
def test_search_keeps_the_history_of_trains_whose_times_moved(timetable, monkeypatch, times,
                                                              matched):  # fmt: skip
    """D-042: same train numbers and change station, planned times at most MAX_SHIFT_MIN
    apart: the history is moved to the new times (`_moved`); further apart it is new."""
    old = _ir16_history(*times)
    history = ConnectionCheck(itinerary=old, day_type="weekday", change_days=20, change_made=20,
                              change_missed=0, p_miss=0.0, verdict="safe")  # fmt: skip
    seen: dict = {}
    monkeypatch.setattr(planner, "search", lambda q, *a, **k: seen.setdefault("q", q) and [history])
    monkeypatch.setattr(
        planner, "_moved", lambda found, it, *a: found.model_copy(update={"itinerary": it})
    )
    monkeypatch.setattr(planner.itin, "find_stop", lambda name, arrivals: name)
    arrivals = _arrivals()
    q = PlannerQuery(origin="Bern Bümpliz Nord", destination="Zürich HB",
                     travel_date=date(2026, 12, 14), depart_after="07:10")  # fmt: skip
    checks = search_planned(q, timetable, arrivals, pd.DataFrame(), None, CONFIG)
    assert seen["q"].depart_after == "06:55"  # history from MAX_SHIFT_MIN earlier
    ir16 = next(c for c in checks if c.itinerary.legs[1].line == "IR16")
    assert ir16.itinerary.legs[0].planned_dep == "07:19"
    assert (ir16.verdict == "safe") is matched
    if not matched:
        assert ir16.no_verdict_reason == NEW_TIMETABLE_REASON.format(year="2027")


def test_exact_history_wins_over_a_moved_one(timetable, monkeypatch):
    """Both an exact and a moved history of the same trains: the exact one is used."""
    exact = ConnectionCheck(itinerary=_ir16_history("07:20", "07:26", "07:36", "08:54"),
                            day_type="weekday", change_days=20, change_made=20, change_missed=0,
                            p_miss=0.0, verdict="safe")  # fmt: skip
    moved = exact.model_copy(
        update={"itinerary": _ir16_history("07:17", "07:24", "07:36", "08:54"), "verdict": "risky"}
    )
    monkeypatch.setattr(planner, "search", lambda *a, **k: [moved, exact])
    monkeypatch.setattr(planner.itin, "find_stop", lambda name, arrivals: name)
    arrivals = _arrivals()
    q = PlannerQuery(origin="Bern Bümpliz Nord", destination="Zürich HB",
                     travel_date=date(2026, 12, 14), depart_after="07:00")  # fmt: skip
    checks = search_planned(q, timetable, arrivals, pd.DataFrame(), None, CONFIG)
    assert next(c for c in checks if c.itinerary.legs[1].line == "IR16").verdict == "safe"


def test_moved_check_keeps_each_days_delays():
    """D-042, `_moved` with the real answer: the planned change goes from 12 to 10 min; every
    day's real change time moves by -2 min, so the minutes lost against the planned time and
    the verdict stay; the answer and the evidence describe the new times; plan B and tracks
    of the old timetable are dropped."""
    import yaml

    from urban_computing.assistant.trip_answer import trip_answer
    from urban_computing.assistant.trip_contract import DayReplay, PlanB, TripQuestion
    from urban_computing.fuzzy.vocabulary import load_vocabulary

    root = Path(__file__).resolve().parents[1]
    app = yaml.safe_load((root / "config" / "study.yaml").read_text())
    config = {**app, "exact_trip": {**app["exact_trip"], "yardstick": "planned"}}  # D-039
    vocab = load_vocabulary(root / "config" / "vocabulary.yaml")
    old = _ir16_history("07:17", "07:24", "07:36", "08:54")  # 12 min planned
    new = _ir16_history("07:19", "07:26", "07:36", "08:54")  # 10 min planned
    days = [DayReplay(operating_day=date(2026, 9, 14 + k + 2 * (k // 5)), status="made",
                      required_min=6, actual_change_min=12 - lost, slack_min=6 - lost,
                      caught=old.legs[1], arrival_delay_min=1.0)
            for k, lost in enumerate([0, 0, 0, 1, 0, 0, 2, 0, 0, 0, 0, 4])]  # fmt: skip
    q = TripQuestion(origin="Bern Bümpliz Nord", destination="Zürich HB", change_at="Bern",
                     weekday_group="weekday", depart_from="07:00", depart_to="23:59")  # fmt: skip
    answer = trip_answer(q, old, days, vocab, config)
    pb = PlanB(leg=old.legs[1], wait_min=30, extra_min=30)
    found = ConnectionCheck(itinerary=old, day_type="weekday", change_days=12, change_made=12,
                            change_missed=0, p_miss=answer.p_miss, verdict=answer.decision,
                            answer=answer, plan_b=pb)  # fmt: skip
    arrivals = pd.DataFrame(columns=["stop_name", "line", "operating_day", "journey_id",
                                     "delay_min"])  # fmt: skip
    connections = pd.DataFrame(
        columns=[
            "hub",
            "arr_line",
            "dep_line",
            "operating_day",
            "arr_journey_id",
            "dep_journey_id",
            "dep_delay_min",
        ]
    )
    moved = planner._moved(found, new, arrivals, connections, vocab, config)
    assert moved.itinerary == new and moved.answer is not None
    assert moved.answer.itinerary == new
    assert [d.actual_change_min for d in moved.answer.days] == [
        d.actual_change_min - 2 for d in days]  # fmt: skip
    assert moved.p_miss == pytest.approx(found.p_miss) and moved.verdict == found.verdict
    assert all(d.caught == new.legs[1] for d in moved.answer.days)
    assert moved.plan_b is None and moved.tracks is None
    assert moved.feeder is not None and moved.feeder.n_days == 12
    assert "planned 10 min" in " ".join(e.sentence for e in moved.answer.explanations)
    # D-045 (the app's setting): the moved days are judged again on the new anchors (P 10,
    # T 6), so p_miss may change; the moved answer is faithful and the strict count moves too.
    from urban_computing.assistant.trip_answer import verify_trip_answer

    found_c = found.model_copy(update={"answer": trip_answer(q, old, days, vocab, app),
                                       "strict_verdict": "safe", "strict_share": 0.0})  # fmt: skip
    moved_c = planner._moved(found_c, new, arrivals, connections, vocab, app)
    assert moved_c.answer is not None and verify_trip_answer(moved_c.answer, vocab, app) == []
    assert moved_c.strict_missed == 0  # worst day: 12 - 4 - 2 = 6 min real change, not < T 6
    assert moved_c.p_miss > found_c.answer.p_miss  # less spare above T: lost minutes weigh more


def test_moved_check_without_a_verdict_stays_without_one():
    """Too few days of history stay too few after the move (min_days, D-036)."""
    old = _ir16_history("07:17", "07:24", "07:36", "08:54")
    found = ConnectionCheck(itinerary=old, day_type="weekday", change_days=3, change_made=3,
                            change_missed=0, no_verdict_reason="only 3 weekdays of history "
                            "(minimum 10)")  # fmt: skip
    new = _ir16_history("07:19", "07:26", "07:36", "08:54")
    moved = planner._moved(found, new, pd.DataFrame(), pd.DataFrame(), None, {})
    assert moved.verdict is None and moved.no_verdict_reason == found.no_verdict_reason
    assert moved.itinerary == new and moved.change_days == 3


def test_unmatched_connections_say_why_they_have_no_verdict(timetable, monkeypatch):
    """No history: a direct train says so (never a verdict, D-037); a connection whose first
    train starts at the origin names that (no ARRIVALS row there); else it is new."""
    monkeypatch.setattr(planner, "search", lambda *a, **k: [])
    monkeypatch.setattr(planner.itin, "find_stop", lambda name, arrivals: name)
    q = PlannerQuery(origin="Bern", destination="Zürich HB", travel_date=date(2026, 12, 14),
                     depart_after="07:00")  # fmt: skip
    direct = search_planned(q, timetable, _arrivals(), pd.DataFrame(), None, CONFIG)
    assert direct and {c.no_verdict_reason for c in direct} == {planner.DIRECT_REASON}
    q = q.model_copy(update={"origin": "Bern Bümpliz Nord"})
    first = search_planned(q, timetable, _arrivals(False), pd.DataFrame(), None, CONFIG)
    assert {c.no_verdict_reason for c in first} == {
        planner.FIRST_STOP_REASON.format(line="S52", stop="Bern Bümpliz Nord")
    }
    new = search_planned(q, timetable, _arrivals(), pd.DataFrame(), None, CONFIG)
    assert {c.no_verdict_reason for c in new} == {NEW_TIMETABLE_REASON.format(year="2027")}
