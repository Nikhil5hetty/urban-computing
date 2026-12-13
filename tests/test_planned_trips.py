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
    arrivals = pd.DataFrame({"stop_id": list(NAMES), "stop_name": list(NAMES.values())})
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
