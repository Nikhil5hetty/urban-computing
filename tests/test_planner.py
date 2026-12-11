"""UC-090: exact trip as a journey planner (D-036): search, change verdict, late-feeder
evidence and the two view models.

The fixture is a synthetic October week-and-a-half built here (`planner_scenario`):
Bern Bümpliz Nord -> Bern -> Zürich HB with an S52 feeder (planned at Bern 07:29) and the
connecting IC1 (07:34, 5 min < official 6: not offered), IR16 (07:39, 10 min) and IR35
(07:44, 15 min), plus a direct RE (07:35 -> 08:59). 12 weekdays 1-16 Oct, Saturdays 3 and
10 Oct, Sunday 4 Oct.
"""

from __future__ import annotations

import os
import re
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from tests import factories as f
from tests import planner_samples as samples
from urban_computing.assistant import itinerary as itin
from urban_computing.assistant import planner
from urban_computing.assistant.engine import decide, decision_sets
from urban_computing.assistant.planner import (
    ConnectionCheck,
    PlannerQuery,
    day_type_of,
    detail_view_model,
    line_kind,
    list_view_model,
    search,
)
from urban_computing.assistant.render import percent_bound
from urban_computing.assistant.transfer import with_official
from urban_computing.assistant.trip_answer import trip_view_model, verify_trip_answer
from urban_computing.assistant.trip_contract import (
    Itinerary,
    Leg,
    TripQuestion,
    itinerary_key,
    minutes_of,
)
from urban_computing.data import schemas
from urban_computing.fuzzy.vocabulary import load_vocabulary

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
VOCAB = load_vocabulary(ROOT / "config" / "vocabulary.yaml")
FRIDAY = date(2026, 12, 11)  # the travel date of the design board
SATURDAY = date(2026, 12, 12)

# ---------------------------------------------------------------------------- scenario

WEEKDAYS = [date(2026, 10, d) for d in (1, 2, 5, 6, 7, 8, 9, 12, 13, 14, 15, 16)]
SATURDAYS = [date(2026, 10, 3), date(2026, 10, 10)]
SUNDAY = date(2026, 10, 4)
VARIANT_DAYS = {date(2026, 10, 12), date(2026, 10, 13)}  # IR16 reaches Zürich HB at 09:09
JOURNEYS = {
    "S52": "ch:1:sjyid:900001:15201-001",
    "IC1": "ch:1:sjyid:900002:701-001",
    "IR16": "ch:1:sjyid:900003:2001-001",
    "IR35": "ch:1:sjyid:900004:2361-001",
    "RE": "ch:1:sjyid:900005:4001-001",
}
NUMBERS = {"S52": "15201", "IC1": "701", "IR16": "2001", "IR35": "2361", "RE": "4001"}
DEP_AT_BERN = {"IC1": "07:34", "IR16": "07:39", "IR35": "07:44"}
FEEDER_DELAY = {date(2026, 10, 5): 3.0, date(2026, 10, 7): 6.5, date(2026, 10, 8): 7.0}
FEEDER_DEFAULT = 0.5
IR16_DEP_DELAY = {date(2026, 10, 7): 9.0, date(2026, 10, 9): 3.0}  # else 1.0
IR16_ZH_DELAY = {date(2026, 10, 9): 4.6, date(2026, 10, 15): 8.2}  # else 0.5
IR16_CANCELLED = date(2026, 10, 14)
RE_CANCELLED = date(2026, 10, 6)
TRACKS = {"S52": ("0729", "4"), "IC1": ("0734", "8"), "IR16": ("0739", "6"), "IR35": ("0744", "7")}


def _runs(day: date) -> dict[str, list[tuple[str, str]]]:
    """Planned calls (stop, HH:MM) of each train running on `day`."""
    weekday = day.weekday() < 5
    runs: dict[str, list[tuple[str, str]]] = {}
    if weekday or day in SATURDAYS:
        runs["S52"] = [("Riedbach", "07:14"), ("Bern Bümpliz Nord", "07:20"), ("Bern", "07:29")]
        zh = "09:09" if day in VARIANT_DAYS else "08:54"
        runs["IR16"] = [("Bern", "07:37"), ("Zürich HB", zh)]
    if weekday:
        runs["IC1"] = [("Bern", "07:32"), ("Zürich HB", "08:28")]
        runs["RE"] = [("Riedbach", "07:30"), ("Bern Bümpliz Nord", "07:35"), ("Zürich HB", "08:59")]
    runs["IR35"] = [("Bern", "07:42"), ("Zürich HB", "09:06")]
    if day == SUNDAY:  # Sunday: the S52 runs, the IR16 does not
        runs["S52"] = [("Riedbach", "07:14"), ("Bern Bümpliz Nord", "07:20"), ("Bern", "07:29")]
    return runs


def _delay(line: str, stop: str, day: date) -> float:
    if line == "S52":
        return FEEDER_DELAY.get(day, FEEDER_DEFAULT)
    if line == "IR16" and stop == "Zürich HB":
        return IR16_ZH_DELAY.get(day, 0.5)
    return 0.0


def _cancelled(line: str, day: date) -> bool:
    return (line == "IR16" and day == IR16_CANCELLED) or (line == "RE" and day == RE_CANCELLED)


def _arrivals() -> pd.DataFrame:
    recs = []
    for day in [*WEEKDAYS, *SATURDAYS, SUNDAY]:
        for line, calls in _runs(day).items():
            for stop, hhmm in calls:
                planned = f.ts(day, hhmm)
                cancelled = _cancelled(line, day)
                delay = _delay(line, stop, day)
                recs.append({
                    "operating_day": day, "journey_id": JOURNEYS[line], "operator_abbr": "SBB",
                    "product": "Zug", "line": line, "stop_id": f.TRIP_STOPS[stop][0],
                    "stop_name": stop, "canton": f.TRIP_STOPS[stop][1], "planned_arrival": planned,
                    "actual_arrival": pd.NaT if cancelled else planned + timedelta(minutes=delay),
                    "delay_min": np.nan if cancelled else delay, "cancelled": cancelled,
                    "time_band": "morning_peak", "weekday": day.weekday(), "half": f._half(day),
                })  # fmt: skip
    return f._coerce(pd.DataFrame(recs, columns=list(schemas.ARRIVALS)), schemas.ARRIVALS)


def _connections() -> pd.DataFrame:
    recs = []
    for day in [*WEEKDAYS, *SATURDAYS, SUNDAY]:
        runs = _runs(day)
        if "S52" not in runs:
            continue
        arr_delay = FEEDER_DELAY.get(day, FEEDER_DEFAULT)
        for line, dep in DEP_AT_BERN.items():
            if line not in runs:
                continue
            gap = (f.ts(day, dep) - f.ts(day, "07:29")).total_seconds() / 60
            dep_delay = IR16_DEP_DELAY.get(day, 1.0) if line == "IR16" else 0.0
            cancelled = _cancelled(line, day)
            recs.append({
                "hub": "Bern", "operating_day": day, "arr_journey_id": JOURNEYS["S52"],
                "dep_journey_id": JOURNEYS[line], "arr_product": "Zug", "dep_product": "Zug",
                "arr_line": "S52", "dep_line": line, "planned_gap_min": gap,
                "actual_gap_min": np.nan if cancelled else gap + dep_delay - arr_delay,
                "arr_delay_min": arr_delay, "dep_delay_min": np.nan if cancelled else dep_delay,
                "b_cancelled": cancelled, "time_band": "morning_peak", "weekday": day.weekday(),
                "half": f._half(day),
            })  # fmt: skip
    return f._coerce(pd.DataFrame(recs, columns=list(schemas.CONNECTIONS)), schemas.CONNECTIONS)


def _tracks() -> pd.DataFrame:
    from urban_computing.data.track_schema import HUB_TRACKS

    recs = [
        {"hub": "Bern", "operating_day": day, "journey_id": JOURNEYS[line],
         "trip_no": NUMBERS[line], "admin": "000000", "hrdf_time": TRACKS[line][0],
         "track": TRACKS[line][1], "sectors": None, "platform_sloid": None,
         "lv95_e": np.nan, "lv95_n": np.nan}
        for day in [*WEEKDAYS, *SATURDAYS, SUNDAY]
        for line in _runs(day)
        if line in TRACKS
    ]  # fmt: skip
    return f._coerce(pd.DataFrame(recs, columns=list(HUB_TRACKS)), HUB_TRACKS)


@pytest.fixture(scope="module")
def sc() -> dict:
    annotated, _ = with_official(_connections(), CONFIG, f.trip_transfer_times())
    return {"arrivals": _arrivals(), "connections": annotated, "tracks": _tracks()}


def _query(**overrides) -> PlannerQuery:
    base = {"origin": "Bumpliz Nord", "destination": "zurich hb", "travel_date": FRIDAY,
            "depart_after": "07:15"}  # fmt: skip
    return PlannerQuery(**{**base, **overrides})


def _search(sc, query=None, config=None) -> list[ConnectionCheck]:
    return search(query or _query(), sc["arrivals"], sc["connections"], VOCAB, config or CONFIG,
                  tracks=sc["tracks"])  # fmt: skip


def _cfg(**exact_trip) -> dict:
    return {**CONFIG, "exact_trip": {**CONFIG["exact_trip"], **exact_trip}}


def _by_line(checks: list[ConnectionCheck]) -> dict[str, ConnectionCheck]:
    return {c.itinerary.legs[-1].line: c for c in checks}


IR16_KEY = "S52#15201 07:20>07:29 | IR16#2001 07:39>08:54"
IR35_KEY = "S52#15201 07:20>07:29 | IR35#2361 07:44>09:06"
RE_KEY = "RE#4001 07:35>08:59"


# ---------------------------------------------------------------------------- day type


def test_day_type_of():
    monday = date(2026, 12, 7)
    types = [day_type_of(monday + timedelta(days=i)) for i in range(7)]
    assert types == ["weekday"] * 5 + ["weekend"] * 2


def test_line_kind():
    assert [line_kind(x) for x in ("S52", "RE", "R3", "IR16", "IC", "IC81", "EC", "ICE")] == [
        "regional", "regional", "regional", "long", "long", "long", "long", "long"
    ]  # fmt: skip


# ---------------------------------------------------------------------------- search


def test_search_lists_offered_connections_sorted(sc):
    checks = _search(sc)
    assert [c.itinerary.key for c in checks] == [IR16_KEY, IR35_KEY, RE_KEY]
    assert all(c.itinerary.offered for c in checks)
    assert not any("IC1" in c.itinerary.key for c in checks)  # 5 min < official 6
    assert {c.day_type for c in checks} == {"weekday"}


def test_search_window_max_results_and_unknown_stop(sc):
    assert [c.itinerary.key for c in _search(sc, _query(depart_after="07:21"))] == [RE_KEY]
    assert [c.itinerary.key for c in _search(sc, _query(max_results=1))] == [IR16_KEY]
    assert _search(sc, _query(depart_after="07:35"))[0].itinerary.key == RE_KEY  # inclusive
    assert _search(sc, _query(depart_after="23:00")) == []
    with pytest.raises(ValueError, match="no stop"):
        _search(sc, _query(origin="Basel SBB"))


def test_change_pattern_merges_timetable_variants(sc):
    """IR16 08:54 (10 days) and 09:09 (12/13 Oct) are one change at Bern: shown variant =
    most days, counted days of both; days equal the replays on the full tables, without
    the day the IR16 was cancelled (14 Oct, D-037: listed in cancelled_days)."""
    ir16 = _by_line(_search(sc))["IR16"]
    assert ir16.itinerary.key == IR16_KEY and ir16.itinerary.n_days == 10
    assert (ir16.change_days, ir16.change_made, ir16.change_missed) == (11, 10, 1)
    q = TripQuestion(origin="Bern Bümpliz Nord", destination="Zürich HB", change_at="Bern",
                     depart_from="07:15", depart_to="23:59")  # fmt: skip
    its = {it.key: it for it in itin.find_itineraries(q, sc["arrivals"], sc["connections"], CONFIG)}
    variant = its["S52#15201 07:20>07:29 | IR16#2001 07:39>09:09"]
    days = {}
    for it in (its[IR16_KEY], variant):
        for d in itin.replay(it, q, sc["arrivals"], sc["connections"], CONFIG):
            if d.counted or d.operating_day not in days:
                days[d.operating_day] = d
    assert ir16.answer is not None
    assert ir16.answer.days == [days[k] for k in sorted(days) if k != IR16_CANCELLED]
    assert ir16.cancelled_days == [days[IR16_CANCELLED]]
    assert days[IR16_CANCELLED].cancelled and days[IR16_CANCELLED].status == "missed_plan_b"
    statuses = {d.operating_day: d.status for d in ir16.answer.days}
    assert statuses[date(2026, 10, 8)] == "missed_plan_b"  # S52 +7: plan B IR35
    assert all(statuses[d] == "made" for d in VARIANT_DAYS)


def test_change_verdict_is_decide_p_miss_and_faithful(sc):
    ir16 = _by_line(_search(sc))["IR16"]
    ans = ir16.answer
    assert ir16.p_miss == pytest.approx(1 / 11) and ans.p_miss == ir16.p_miss
    assert ir16.verdict == decide(ir16.p_miss, decision_sets(CONFIG)) == "at_risk"
    assert ans.decision == ir16.verdict and ir16.no_verdict_reason is None
    assert verify_trip_answer(ans, VOCAB, CONFIG) == []
    assert ans.explanations[0].summarizer.startswith("connection_slack")  # change first
    assert ir16.plan_b.leg.line == "IR35" and ir16.plan_b.planned_track == "7"
    assert (ir16.tracks.arrival_track, ir16.tracks.departure_track) == ("4", "6")


def test_arrival_rule_from_config(sc):
    cfg = _cfg(verdict="arrival")
    ir16 = _by_line(_search(sc, config=cfg))["IR16"]
    assert ir16.verdict == decide(ir16.answer.p_late, decision_sets(cfg))
    assert verify_trip_answer(ir16.answer, VOCAB, cfg) == []
    math_ = detail_view_model(_query(), ir16)["verdict_math"]  # UC-093: decided on p_late
    assert (math_["input"], math_["value"]) == ("p_late", ir16.answer.p_late)
    labels = {"safe": "Safe", "at_risk": "At risk", "risky": "Risky"}
    assert [r["label"] for r in math_["rows"] if r["chosen"]] == [labels[ir16.verdict]]
    # the change answer is not faithful under the other rule's explanation order
    change = _by_line(_search(sc))["IR16"]
    assert verify_trip_answer(change.answer, VOCAB, cfg)


def test_no_verdict_below_min_days(sc):
    sat = _by_line(_search(sc, _query(travel_date=SATURDAY)))
    ir16, ir35 = sat["IR16"], sat["IR35"]
    assert {c.day_type for c in sat.values()} == {"weekend"}
    assert ir16.change_days == 2 and ir16.verdict is None and ir16.answer is None
    assert ir16.no_verdict_reason == "only 2 Saturdays of history (minimum 10)"
    assert ir35.no_verdict_reason == "only 3 weekend days of history (minimum 10)"
    assert ir16.feeder is not None and ir16.feeder.n_days == 2  # evidence still shown
    weekday = _by_line(_search(sc, config=_cfg(min_days=13)))["IR16"]
    assert weekday.verdict is None
    assert weekday.no_verdict_reason == "only 11 weekdays of history (minimum 13)"
    exactly = _by_line(_search(sc, config=_cfg(min_days=11)))["IR16"]
    assert exactly.verdict == "at_risk"


def test_direct_trip_gets_no_verdict_and_cancelled_days_are_not_counted(sc):
    """D-037: a direct trip has no change to check; its cancelled day (6 Oct) is left out of
    the counts and listed separately; the answer (Why, arrival) is still shown."""
    re_ = _by_line(_search(sc))["RE"]
    assert re_.itinerary.change_at is None and re_.feeder is None and re_.what_if == []
    assert (re_.change_days, re_.change_made, re_.change_missed) == (11, 11, 0)
    assert re_.p_miss is None and re_.verdict is None
    assert re_.no_verdict_reason == "direct train, no change to check"
    assert [d.operating_day for d in re_.cancelled_days] == [RE_CANCELLED]
    assert re_.answer is not None and RE_CANCELLED not in [d.operating_day for d in re_.answer.days]
    assert re_.answer.explanations[0].sentence == "The RE ran on all 11 weekdays."
    assert verify_trip_answer(re_.answer, VOCAB, CONFIG) == []


def test_cancelled_days_do_not_change_the_verdict(sc):
    """D-037: cancelling the connecting train on more days leaves p_miss and the verdict as
    they are without those days; the days move to cancelled_days."""
    cfg = _cfg(min_days=5)  # 12 - 3 days stays above the minimum
    base = _by_line(_search(sc, config=cfg))["IR35"]
    days = [date(2026, 10, 1), date(2026, 10, 2), date(2026, 10, 5)]
    conns = sc["connections"].copy()
    arr = sc["arrivals"].copy()
    on = pd.to_datetime(conns["operating_day"]).dt.date.isin(days)
    hit = conns["dep_line"].eq("IR35") & on
    conns.loc[hit, "b_cancelled"] = True
    conns.loc[hit, ["actual_gap_min", "dep_delay_min"]] = np.nan
    hit = arr["line"].eq("IR35") & pd.to_datetime(arr["operating_day"]).dt.date.isin(days)
    arr.loc[hit, "cancelled"] = True
    arr.loc[hit, ["actual_arrival"]] = pd.NaT
    arr.loc[hit, ["delay_min"]] = np.nan
    ir35 = _by_line(_search({**sc, "arrivals": arr, "connections": conns}, config=cfg))["IR35"]
    assert [d.operating_day for d in ir35.cancelled_days] == days
    assert ir35.change_days == base.change_days - 3 and ir35.change_missed == base.change_missed
    assert ir35.p_miss == pytest.approx(base.p_miss) and ir35.verdict == base.verdict == "safe"


# ---------------------------------------------------------------------------- late feeder


def test_feeder_evidence(sc):
    fe = _by_line(_search(sc))["IR16"].feeder
    assert (fe.feeder_line, fe.hub, fe.n_days, fe.spare_min) == ("S52", "Bern", 11, 4.0)
    assert [(b.label, b.days, b.tone) for b in fe.buckets] == [
        ("on time or up to 2 min late", 8, "good"),
        ("2 to 4 min late", 1, "warn"),
        ("more than your 4 spare min", 2, "bad"),
    ]
    # 7 Oct: S52 +6.5, IR16 left +9 -> made; 8 Oct: S52 +7, IR16 +1 -> missed (not listed)
    assert fe.late_days_made == [(date(2026, 10, 7), 6.5, 9.0)]


def test_what_if(sc):
    rows = _by_line(_search(sc))["IR16"].what_if
    # 11 days with a known IR16 departure delay (cancelled 14 Oct left out); made iff
    # 10 + dep delay - feeder delay >= 6; dep delays 1.0, 9.0 (7 Oct), 3.0 (9 Oct)
    assert [(r.feeder_delay_min, r.made_days, r.n_days) for r in rows] == [
        (0.0, 11, 11), (4.0, 11, 11), (5.0, 11, 11), (6.0, 2, 11), (8.0, 1, 11), (10.0, 1, 11)
    ]  # fmt: skip


def test_what_if_steps_are_whole_deduplicated_minutes(sc):
    legs = [
        Leg(line="S52", train_no="15201", from_stop="Bern Bümpliz Nord", to_stop="Bern",
            planned_dep="07:20", planned_arr="07:29"),
        Leg(line="IC1", train_no="701", from_stop="Bern", to_stop="Zürich HB",
            planned_dep="07:35", planned_arr="08:28"),
    ]  # fmt: skip
    it = Itinerary(key=itinerary_key(legs), legs=legs, change_at="Bern", planned_change_min=6.0,
                   required_min=5.5, planned_arrival="08:28", n_days=1)  # fmt: skip
    feeder, rows = planner._late_feeder(it, [], sc["arrivals"], sc["connections"])
    assert [r.feeder_delay_min for r in rows] == [0.0, 1.0, 2.0, 3.0, 5.0, 7.0]  # 0.5 -> 0/1
    assert feeder.n_days == 0 and [b.label for b in feeder.buckets] == [
        "on time or up to 0.5 min late", "more than your 0.5 spare min"
    ]  # fmt: skip


# ---------------------------------------------------------------------------- view models


def _same_shape(got, want, path="vm"):
    """Every key of the sample is present with the same nesting, and no extra key."""
    if isinstance(want, dict):
        assert isinstance(got, dict), path
        if path.endswith(".why[]"):  # render.answer_view_model entries: the sample's keys at least
            assert set(want) <= set(got), (path, set(want) - set(got))
            return
        assert set(got) == set(want), (path, set(got) ^ set(want))
        for k in want:
            if got[k] is not None and want[k] is not None:
                _same_shape(got[k], want[k], f"{path}.{k}")
    elif isinstance(want, list) and want and got:
        for item in got:
            _same_shape(item, want[0], f"{path}[]")


def test_list_view_model_matches_the_sample_shape(sc):
    checks = _search(sc)
    vm = list_view_model(_query(), checks)
    _same_shape(vm, samples.list_vm())
    _same_shape(vm["cards"][0], samples.no_verdict_card())
    assert vm["header"] == "Bern Bümpliz Nord → Zürich HB · Friday (weekday) · from 07:15"
    assert vm["day_note"] == (
        "Connections as they ran on October 2026 weekdays, not yet from the timetable of "
        "Fri 11 Dec 2026."
    )
    assert vm["empty_note"] is None and vm["footer"] == samples.FOOTER
    card = vm["cards"][0]
    assert card == {
        "key": IR16_KEY, "dep": "07:20", "arr": "08:54", "duration": "1 h 34",
        "changes": "1 change",
        "lines": [{"label": "S52", "kind": "regional"}, {"label": "IR16", "kind": "long"}],
        "change_text": "Change at Bern · 10 min (official minimum 6) · planned track 4 → 6",
        "verdict": samples.AT_RISK,
        "verdict_caption": (
            "missed on 1 of 11 weekdays; IR16 cancelled on 1 more weekday (not counted)"
        ),
    }  # fmt: skip
    assert vm["cards"][2]["changes"] == "direct" and vm["cards"][2]["change_text"] is None
    assert vm["cards"][2]["verdict"] is None
    assert vm["cards"][2]["verdict_caption"] == (
        "direct train, no change to check; ran on 11 weekdays; RE cancelled on 1 more weekday "
        "(not counted)"
    )
    assert vm["cards"][2]["lines"] == [{"label": "RE", "kind": "regional"}]


def test_list_view_model_no_verdict_and_empty(sc):
    q = _query(travel_date=SATURDAY)
    vm = list_view_model(q, _search(sc, q))
    card = vm["cards"][0]
    assert card["verdict"] is None
    assert card["verdict_caption"] == "only 2 Saturdays of history (minimum 10)"
    assert vm["header"].endswith("Saturday (weekend) · from 07:15")
    assert "October 2026 weekend days" in vm["day_note"]
    q = _query(depart_after="23:00")
    empty = list_view_model(q, [])
    assert empty["cards"] == [] and empty["header"].startswith("Bumpliz Nord → zurich hb")
    assert empty["empty_note"] == (
        "No offered connection from Bumpliz Nord to zurich hb from 23:00 on October 2026 "
        "weekdays, direct or with one change at Zürich HB, Bern or Olten."
    )


def test_detail_view_model(sc):
    ir16 = _by_line(_search(sc))["IR16"]
    vm = detail_view_model(_query(), ir16)
    _same_shape(vm, samples.detail_vm())
    assert vm["title"] == "07:20 → 08:54 · will I make the change at Bern?"
    assert vm["subtitle"] == "Bern Bümpliz Nord → Zürich HB · Fri 11 Dec 2026 · 1 h 34 · 1 change"
    assert vm["verdict"] == samples.AT_RISK
    assert vm["verdict_headline"] == (
        "You missed this change on 1 of 11 weekdays in October. The IR16 was cancelled on 1 "
        "more weekday (14 Oct); cancelled days are not counted."
    )
    assert vm["no_verdict_reason"] is None
    assert vm["plan_b_line"] == (
        "If you do miss it: the IR35 leaves 5 min later from planned track 7 and reaches "
        "Zürich HB at 09:06 (+12 min)."
    )
    assert [r["kind"] for r in vm["timeline"]] == ["start", "arrive", "depart", "end"]
    assert vm["timeline"][1]["detail"] == "arrive on planned track 4"
    assert vm["timeline"][2]["detail"] == "from planned track 6, to Zürich HB"
    assert vm["change_box"] == {
        "title": "Change at Bern · 10 min",
        "text": "Official minimum 6 min, so 4 min to spare. Planned track 4 → 6.",
    }
    assert vm["track_note"] == samples.detail_vm()["track_note"]
    fd = vm["feeder"]
    assert (fd["title"], fd["subtitle"]) == ("How late was your S52 at Bern?",
                                             "11 weekdays, October 2026")  # fmt: skip
    assert [(r["count_text"], r["share"], r["tone"]) for r in fd["rows"]] == [
        ("8 days", 8 / 11, "good"), ("1 day", 1 / 11, "warn"), ("2 days", 2 / 11, "bad")
    ]  # fmt: skip
    assert fd["note"] == (
        "On 7 Oct your S52 was 6.5 min late, and you still made the change: the IR16 left "
        "Bern 9 min late."
    )
    wi = vm["what_if"]
    assert [(r["label"], r["count_text"]) for r in wi["rows"]] == [
        ("up to 5 min late", "11 of 11 days"), ("6 min late", "2 of 11 days"),
        ("8 min late", "1 of 11 days"), ("10 min late", "1 of 11 days"),
    ]  # fmt: skip
    assert wi["subtitle"] == (
        "Would you still have caught the IR16, given how late it really left Bern on the same "
        "11 weekdays?"
    )
    assert wi["note"] == (
        "You have 4 spare minutes; beyond that, it depends on how late the IR16 itself leaves Bern."
    )
    assert vm["arrival"] == {
        "title": "Arrival in Zürich HB",
        "text": "On 6 of the 8 weekdays you made this change with this timetable, you arrived "
        "at most 3 min late; almost 5 min late on 1 day, 8 min late on 1 day.",
        "note": "Shown for information; the verdict is about the change.",
    }
    trip = trip_view_model(ir16.answer)
    assert vm["why"] == trip["explanations"]
    assert [d["day"] for d in vm["days"]] == sorted(
        [d["day"] for d in trip["days"]] + ["Wed 2026-10-14"], key=lambda x: x[4:]
    )
    assert next(d for d in vm["days"] if d["day"] == "Wed 2026-10-14")["status"] == (
        "IR16 cancelled (not counted)"
    )
    assert set(vm["days"][0]) == {"day", "status", "slack", "delay", "caught"}
    assert vm["footer"] == samples.FOOTER
    math_ = vm["verdict_math"]  # UC-093: p_miss = 1/11 = 0.09 -> safe 0.18, at risk 0.82
    assert (math_["input"], math_["value"]) == ("p_miss", ir16.p_miss)
    assert math_["share_text"].startswith(
        "Share of the 11 counted weekdays on which you missed the change: p_miss = 0.09 "
        "(missed on 1 of 11;"
    )
    sets = decision_sets(CONFIG)
    assert [(r["label"], r["share"], r["chosen"]) for r in math_["rows"]] == [
        (lab, pytest.approx(float(sets[w](np.asarray(ir16.p_miss)))), w == "at_risk")
        for w, lab in (("safe", "Safe"), ("at_risk", "At risk"), ("risky", "Risky"))
    ]
    assert [r["count_text"] for r in math_["rows"]] == [
        "membership 0.18", "membership 0.82", "membership 0.00"
    ]  # fmt: skip
    best = max(math_["rows"], key=lambda r: r["share"])
    assert best["chosen"] and best["label"] == vm["verdict"]["label"]


def test_detail_view_model_without_verdict_and_direct(sc):
    q = _query(travel_date=SATURDAY)
    ir16 = _by_line(_search(sc, q))["IR16"]
    vm = detail_view_model(q, ir16)
    assert vm["verdict"] is None and vm["why"] == [] and vm["days"] == []
    assert vm["verdict_math"] is None
    assert vm["no_verdict_reason"] == "only 2 Saturdays of history (minimum 10)"
    assert vm["arrival"] is None and vm["feeder"]["subtitle"] == "2 weekend days, October 2026"
    re_ = _by_line(_search(sc))["RE"]
    vm = detail_view_model(_query(), re_)
    assert vm["title"] == "07:35 → 08:59 · direct RE, no change"
    assert vm["verdict"] is None and vm["no_verdict_reason"] == "direct train, no change to check"
    assert vm["verdict_headline"] == (
        "No change on this trip. The RE ran on 11 weekdays in October. The RE was cancelled on "
        "1 more weekday (6 Oct); cancelled days are not counted."
    )
    assert [r["kind"] for r in vm["timeline"]] == ["start", "end"]
    assert vm["change_box"] is vm["feeder"] is vm["what_if"] is vm["plan_b_line"] is None
    assert vm["arrival"]["text"] == (
        "On all 11 weekdays the RE ran, you arrived at most 3 min late."
    )
    assert vm["arrival"]["note"] == "Shown for information; a direct trip gets no verdict."


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def _strings(obj) -> list[str]:
    if isinstance(obj, dict):  # bar_html is styling (CSS sizes / colours), not shown numbers
        return [s for k, v in obj.items() if k != "bar_html" for s in _strings(v)]
    if isinstance(obj, list):
        return [s for v in obj for s in _strings(v)]
    return [obj] if isinstance(obj, str) else []


def _floats(obj) -> list[float]:
    if isinstance(obj, dict):
        return [x for v in obj.values() for x in _floats(v)]
    if isinstance(obj, list):
        return [x for v in obj for x in _floats(v)]
    return [obj] if isinstance(obj, float) else []


def _allowed(query: PlannerQuery, checks: list[ConnectionCheck]) -> set[str]:
    """Numbers a view may show: fields of the checks / answers (also rounded), counts of
    their day lists and buckets, the query, the data period, the minimum change days, the
    vocabulary's `late` bounds and durations of the shown itineraries."""
    allowed = _numbers(query.model_dump_json()) | {"2026", "10"}
    allowed |= {str(query.travel_date.day), "1.1"}  # "1.1": the H1.1 check's name
    late = VOCAB.summarizers["arrival_delay_minutes"]["late"]
    allowed |= {f"{late.a:g}", f"{late.b:g}", f"{planner.ON_TIME_MIN:g}"}
    for c in checks:
        dump = c.model_dump(mode="json")
        allowed |= _numbers(c.model_dump_json())
        for x in _floats(dump):
            allowed |= {f"{x:g}", f"{abs(round(x, 1)):g}", f"{x:.2f}", f"{np.floor(x + 0.5):g}",
                        f"{np.ceil(x):g}"}  # fmt: skip
        it = c.itinerary
        total = minutes_of(it.planned_arrival) - minutes_of(it.legs[0].planned_dep)
        allowed |= {str(total // 60), f"{total % 60:02d}", str(total % 60)}
        if c.answer is not None:
            ans = c.answer
            allowed |= {str(k) for k in ans.status_counts().values()}
            allowed |= {str(len(ans.counted_days())), str(len(ans.days))}
            made = [d for d in ans.counted_days() if d.status == "made"]
            allowed |= {str(k) for k in range(len(made) + 1)}  # arrival-box day counts
            sets = decision_sets(CONFIG)  # verdict math: memberships of the decided share
            for x in (c.p_miss, ans.p_late):
                if x is not None:
                    allowed |= {f"{float(sets[w](np.asarray(x))):.2f}" for w in sets}
            for e in ans.explanations:
                if e.evidence is not None:
                    allowed |= {percent_bound(e.evidence.lo), percent_bound(e.evidence.hi),
                                f"{100 * e.evidence.level:.0f}"}  # fmt: skip
        allowed |= {str(len(c.cancelled_days))}
        for d, _, _ in c.feeder.late_days_made if c.feeder else []:
            allowed |= {str(d.day)}
    return allowed


@pytest.mark.parametrize("travel", [FRIDAY, SATURDAY])
def test_every_number_shown_is_a_field(sc, travel):
    q = _query(travel_date=travel)
    checks = _search(sc, q)
    allowed = _allowed(q, checks)
    views = [list_view_model(q, checks), *(detail_view_model(q, c) for c in checks)]
    for vm in views:
        shown = set().union(*(_numbers(s) for s in _strings(vm)))
        assert shown <= allowed, shown - allowed
    for c in checks:  # shares are the checks' counts divided, in [0, 1]
        vm = detail_view_model(q, c)
        if c.feeder is not None:
            for row, b in zip(vm["feeder"]["rows"], c.feeder.buckets, strict=True):
                assert row["share"] == pytest.approx(b.days / c.feeder.n_days)
                assert 0.0 <= row["share"] <= 1.0
        if vm["what_if"] is not None:
            assert all(0.0 <= r["share"] <= 1.0 for r in vm["what_if"]["rows"])


def test_search_is_deterministic(sc):
    a = _search(sc)
    shuffled = {
        "arrivals": sc["arrivals"].sample(frac=1.0, random_state=CONFIG["study"]["seed"]),
        "connections": sc["connections"].sample(frac=1.0, random_state=CONFIG["study"]["seed"]),
        "tracks": sc["tracks"],
    }
    b = _search(shuffled)
    assert [c.model_dump() for c in a] == [c.model_dump() for c in b]


# ---------------------------------------------------------------------------- real data


def _processed() -> Path:
    override = os.environ.get("UC_PROCESSED_DIR")
    return Path(override) if override else ROOT / CONFIG["data"]["processed_dir"]


@pytest.mark.realdata
def test_design_board_on_october_data():
    """D-036 design board: Bern Bümpliz Nord -> Zürich HB, Fri 11 Dec 2026, from 07:15.
    Command: `uv run pytest -m realdata tests/test_planner.py` (UC_PROCESSED_DIR may point
    at another data/processed)."""
    from urban_computing.data.transfer_times import load_transfer_times

    p = _processed()
    names = ["arrivals", "connections", "hub_journeys", "hrdf_hub_trips", "hub_tracks"]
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
    tracks = pd.read_parquet(p / "hub_tracks.parquet")
    q = PlannerQuery(origin="Bumpliz Nord", destination="Zürich HB", travel_date=FRIDAY,
                     depart_after="07:15")  # fmt: skip
    checks = search(q, arrivals, connections, VOCAB, CONFIG, hub_trips, tracks)
    cards = {c["key"]: c for c in list_view_model(q, checks)["cards"]}
    ir16 = "S52#16223 07:19>07:26 | IR16#2163 07:36>08:54"
    ir35 = "S52#16223 07:19>07:26 | IR35#2361 07:38>09:06"
    ic81 = "S5#15525 07:46>07:52 | IC81#809 08:02>08:58"
    assert list(cards)[:3] == [ir16, ir35, ic81]
    assert not any("IC1#707" in k for k in cards)  # 5 min < official 6: not offered
    for key, word, caption in [
        (ir16, "safe", "made the change on 20 of 20 weekdays"),
        (ir35, "safe", "made the change on 20 of 20 weekdays"),
        (
            ic81,
            "safe",
            "made the change on 11 of 11 weekdays; IC81 cancelled on 1 more weekday (not counted)",
        ),  # D-037: 13 Oct (IC81 cancelled) is not counted
    ]:
        assert cards[key]["verdict"]["word"] == word and cards[key]["verdict_caption"] == caption
    assert cards[ir16]["change_text"] == samples.list_vm()["cards"][0]["change_text"]
    detail = detail_view_model(q, next(c for c in checks if c.itinerary.key == ir16))
    board = samples.detail_vm()
    for k in ("title", "subtitle", "verdict", "verdict_headline", "plan_b_line", "change_box",
              "track_note", "footer"):  # fmt: skip
        assert detail[k] == board[k], k
    assert [(r["label"], r["count_text"]) for r in detail["feeder"]["rows"]] == [
        (r["label"], r["count_text"]) for r in board["feeder"]["rows"]
    ]
    assert detail["feeder"]["note"] == board["feeder"]["note"]
    assert [(r["label"], r["count_text"]) for r in detail["what_if"]["rows"]] == [
        (r["label"], r["count_text"]) for r in board["what_if"]["rows"]
    ]
    assert detail["arrival"]["text"] == board["arrival"]["text"]
    for c in checks:
        if c.answer is not None:
            assert verify_trip_answer(c.answer, VOCAB, CONFIG) == []
    sat = PlannerQuery(origin="Bumpliz Nord", destination="Zürich HB", travel_date=SATURDAY,
                       depart_after="07:15")  # fmt: skip
    weekend = {c.itinerary.key: c for c in search(sat, arrivals, connections, VOCAB, CONFIG,
                                                  hub_trips, tracks)}  # fmt: skip
    assert weekend[ir16].verdict is None
    assert re.fullmatch(r"only \d \w[\w ]* of history \(minimum 10\)",
                        weekend[ir16].no_verdict_reason)  # fmt: skip
