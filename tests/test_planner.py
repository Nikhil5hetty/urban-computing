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
from urban_computing.assistant.trip_answer import (
    GRACE_SLACK,
    OFFICIAL_SLACK,
    trip_view_model,
    verify_trip_answer,
)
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
APP = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))  # the app
# The synthetic tests run unweighted (half_life_days None, D-040 weights tested separately).
CONFIG = {**APP, "exact_trip": {**APP["exact_trip"], "half_life_days": None}}
# The synthetic scenario tests the UC-090 / UC-094 mechanics with the pre-registered slack
# words; the app's D-038 grace words (CONFIG) are tested in test_grace_words_* and on the
# real data (UC-095).
OFFICIAL = {
    **CONFIG,
    "exact_trip": {**CONFIG["exact_trip"], "slack_words": OFFICIAL_SLACK, "yardstick": "official"},
}
GRACE_OFFICIAL = {**CONFIG, "exact_trip": {**CONFIG["exact_trip"], "yardstick": "official"}}
# D-039 (the planned yardstick) stays available; the app's setting is D-045 (CONFIG, change).
PLANNED = {**CONFIG, "exact_trip": {**CONFIG["exact_trip"], "yardstick": "planned"}}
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
    return search(query or _query(), sc["arrivals"], sc["connections"], VOCAB, config or OFFICIAL,
                  tracks=sc["tracks"])  # fmt: skip


def _cfg(**exact_trip) -> dict:
    return {**OFFICIAL, "exact_trip": {**OFFICIAL["exact_trip"], **exact_trip}}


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
    assert verify_trip_answer(ans, VOCAB, OFFICIAL) == []
    assert ans.explanations[0].summarizer.startswith("connection_slack")  # change first
    assert ir16.plan_b.leg.line == "IR35" and ir16.plan_b.planned_track == "7"
    assert (ir16.tracks.arrival_track, ir16.tracks.departure_track) == ("4", "6")


def test_grace_words_make_the_ir16_change_safe(sc):
    """D-038 (the app's setting): 8 Oct had a real change of 4 min, 2 min short of the
    official 6 -> mu_missed 0.5 instead of 1, p_miss 0.5 / 11 -> safe (was at risk)."""
    assert CONFIG["exact_trip"]["slack_words"] == GRACE_SLACK
    ir16 = _by_line(_search(sc, config=GRACE_OFFICIAL))["IR16"]
    assert ir16.p_miss == pytest.approx(0.5 / 11) and ir16.verdict == "safe"
    assert verify_trip_answer(ir16.answer, VOCAB, GRACE_OFFICIAL) == []
    assert ir16.change_missed == 1  # the crisp count is unchanged
    change = [e for e in ir16.answer.explanations if e.summarizer == f"{GRACE_SLACK}:missed"]
    assert [e.sentence for e in change][0] == (
        "On few weekdays you are more than 1 minute short of the official change time at Bern."
    )
    count = change[-1]
    assert count.sentence.startswith(
        "On 1 of 11 weekdays you had less than the official 6 minutes at Bern, 1 of them by "
        "more than 1 minute."
    )
    vm = detail_view_model(_query(), ir16)
    assert vm["verdict_note"] == (
        "Judged by the official minimum change time with 1 min grace: up to 1 min short counts "
        "as made, 3 or more min short as missed, in between partly. The data shows how much "
        "time you had, not whether you made it."
    )
    assert [(r["label"], r["tone"]) for r in vm["change_time"]["rows"]] == [
        ("6 min or more (official minimum)", "good"), ("5 to 6 min", "good"),
        ("4 to 5 min", "warn"), ("3 to 4 min", "warn"), ("under 3 min", "bad"),
    ]  # fmt: skip
    assert vm["verdict_math"]["share_text"] == (
        "Share of the 11 counted weekdays counted as missed at Bern: p_miss = 0.05. A day up "
        "to 1 min short of the official 6 minutes counts as made, from 3 min short as missed, "
        "in between partly."
    )
    assert list_view_model(_query(), [ir16])["cards"][0]["verdict_caption"].startswith(
        "under the official 6 min on 1 of 11 weekdays"
    )


def test_planned_yardstick_on_the_synthetic_ir16(sc):
    """D-039: judged against the planned 10 min. 5 Oct: 8 min real (2
    lost, 0.5), 8 Oct: 4 min (missed) -> p_miss 1.5 / 11 -> at risk. 11 days are too few for
    a fuzzy sentence to pass the evidence check, so the headline is the count's first
    sentence; no verdict note; the rule is in the verdict math."""
    ir16 = _by_line(_search(sc, config=PLANNED))["IR16"]
    assert ir16.yardstick == "planned" and ir16.p_miss == pytest.approx(1.5 / 11)
    assert ir16.verdict == "at_risk" and verify_trip_answer(ir16.answer, VOCAB, PLANNED) == []
    vm = detail_view_model(_query(), ir16)
    assert vm["verdict_headline"] == (  # only fuzzy (Nikhil, 12 Dec 2026)
        "On most weekdays you get the planned 10 minutes to change at Bern, but sometimes you "
        "lose several minutes of it."
    )
    assert vm["verdict_note"] == (  # 'most' does not pass the evidence check on 11 days
        "Based on only 11 weekdays of history, so this is a rough guide."
    )
    assert vm["change_box"]["text"] == (
        "10 min planned (official minimum 6). Any delay of the S52 cuts into it. Planned "
        "track 4 → 6."
    )
    assert list_view_model(_query(), [ir16])["cards"][0]["verdict_caption"] == (
        "planned 10 min on most weekdays, sometimes several min less"
    )
    assert [(r["label"], r["count_text"]) for r in vm["change_time"]["rows"]][:3] == [
        ("10 min or more (as planned)", "9 days"), ("9 to 10 min", "0 days"),
        ("8 to 9 min", "1 day"),
    ]  # fmt: skip
    statuses = {d["day"]: d["status"] for d in vm["days"]}
    assert statuses["Mon 2026-10-05"] == "lost 1–3 min"
    assert statuses["Thu 2026-10-01"] == "kept the planned time"
    assert statuses["Thu 2026-10-08"] == "too little time, next train"  # a real miss
    assert "lost the planned 10 minutes" in vm["verdict_math"]["share_text"]
    assert "not counted" in vm["verdict_math"]["share_text"]  # 14 Oct, IR16 cancelled
    assert [r["label"] for r in vm["what_if"]["rows"]][:3] == ["on time", "1 min late",
                                                                "2 min late"]  # fmt: skip


def test_only_fuzzy_headline_and_caption(sc):
    """Nikhil, 12 Dec 2026: headline and caption only fuzzy. The risk part is the verdict's
    own fuzzy set read as a word (at risk = sometimes, risky = often), so the sentence and
    the chip come from the same set; safe keeps the kept part only."""
    ir16 = _by_line(_search(sc, config=PLANNED))["IR16"]
    assert ir16.verdict == "at_risk"
    safe = ir16.model_copy(update={"verdict": "safe"})
    risky = ir16.model_copy(update={"verdict": "risky"})
    expected = {
        "safe": ("On most weekdays you get the planned 10 minutes to change at Bern.",
                 "planned 10 min on most weekdays"),
        "at_risk": ("On most weekdays you get the planned 10 minutes to change at Bern, but "
                    "sometimes you lose several minutes of it.",
                    "planned 10 min on most weekdays, sometimes several min less"),
        "risky": ("At Bern you often lose several of the planned 10 minutes to change.",
                  "planned 10 min, often several min less"),
    }  # fmt: skip
    for check in (safe, ir16, risky):
        vm = detail_view_model(_query(), check)
        caption = list_view_model(_query(), [check])["cards"][0]["verdict_caption"]
        assert (vm["verdict_headline"], caption) == expected[check.verdict]
        assert not re.search(r"\d+ of \d+", vm["verdict_headline"] + caption)  # no counts
    assert detail_view_model(_query(), risky)["verdict_note"] is None


def test_cluster_graph_data(sc):
    """UC-098: one point per counted day with its real change time, its membership in the
    grace 'missed' on change - planned, and its zone; the mean of the memberships (the
    unmeasured days as 1) is p_miss; the curve is the word itself; none under the official
    yardstick."""
    ir16 = _by_line(_search(sc, config=PLANNED))["IR16"]
    cl = detail_view_model(_query(), ir16)["verdict_math"]["cluster"]
    missed = VOCAB.summarizers[GRACE_SLACK]["missed"]
    assert (cl["planned"], cl["official"], cl["grace"], cl["full"]) == (10.0, 6.0, 1.0, 3.0)
    assert len(cl["points"]) + cl["n_unmeasured"] == ir16.change_days == 11
    for pt in cl["points"]:
        slack = pt["change"] - 10.0
        assert pt["mu"] == pytest.approx(float(missed(np.asarray(slack))))
        assert pt["zone"] == ("kept" if slack >= -1 else "lost" if slack <= -3 else "partly")
    mean = (sum(pt["mu"] for pt in cl["points"]) + cl["n_unmeasured"]) / ir16.change_days
    assert mean == pytest.approx(ir16.p_miss) and cl["value"] == pytest.approx(ir16.p_miss)
    assert [pt["day"] for pt in cl["points"]][:2] == ["Thu 1 Oct", "Fri 2 Oct"]
    assert {pt["zone"] for pt in cl["points"]} == {"kept", "partly", "lost"}
    assert cl["curve"]["mu"] == pytest.approx(
        [float(missed(np.asarray(x))) for x in cl["curve"]["slack"]]
    )
    assert cl["word"] == "At risk"
    official = _by_line(_search(sc))["IR16"]  # official yardstick: no cluster graph
    assert detail_view_model(_query(), official)["verdict_math"]["cluster"] is None


def test_fuzzy_parts_of_the_planned_verdict(sc):
    """UC-108: Q = the core quantifier with the highest truth on 1 - p_miss (the headline's
    'most'), R = the counted days and the period, p_miss as the verdict's; none under the
    official yardstick."""
    ir16 = _by_line(_search(sc, config=PLANNED))["IR16"]
    vm = detail_view_model(_query(), ir16)
    fp = vm["fuzzy_parts"]
    assert fp["p_miss"] == pytest.approx(ir16.p_miss) == pytest.approx(vm["verdict_math"]["value"])
    assert fp["q"]["share"] == pytest.approx(1 - ir16.p_miss)
    truths = {
        q: float(fn(np.asarray(1 - ir16.p_miss))) for q, fn in VOCAB.quantifiers["core"].items()
    }
    assert fp["q"]["word"] == max(truths, key=truths.get) == "most"
    assert fp["q"]["truth"] == pytest.approx(truths["most"])
    assert fp["q"]["label"].lower() in vm["verdict_headline"].lower()  # the headline's word
    assert (fp["r"]["n"], fp["r"]["unit"], fp["r"]["cancelled"]) == (11, "weekdays", 1)
    assert fp["r"]["period"].endswith("2026") and " – " in fp["r"]["period"]
    official = _by_line(_search(sc))["IR16"]
    assert detail_view_model(_query(), official)["fuzzy_parts"] is None


def test_recency_weights_and_the_recently_note(sc):
    """D-040: weights halve every 28 days back from the window's end (here 5 Nov). The
    IR16's two bad days (5 and 8 Oct) are older than 4 weeks, so the last 4 weeks alone are
    safe while the weighted verdict is not: 'Recently better: safe in the last 4 weeks.'"""
    cfg = {**PLANNED, "exact_trip": {**PLANNED["exact_trip"], "half_life_days": 28,
                                    "window": {"end": date(2026, 11, 5)}}}  # fmt: skip
    ir16 = _by_line(_search(sc, config=cfg))["IR16"]
    flat = _by_line(_search(sc))["IR16"]
    assert ir16.half_life_days == 28 and ir16.reference_day == date(2026, 11, 5)
    assert ir16.p_miss != pytest.approx(flat.p_miss)
    assert verify_trip_answer(ir16.answer, VOCAB, cfg) == []
    vm = detail_view_model(_query(), ir16)
    assert ir16.verdict == "at_risk" and ir16.p_miss == pytest.approx(0.1304, abs=1e-4)
    assert vm["verdict_note"].startswith("Recently better: safe in the last 4 weeks.")
    assert "weights halve every 28 days (about " in vm["verdict_math"]["share_text"]
    cl = vm["verdict_math"]["cluster"]
    weights = {pt["day"]: pt["weight"] for pt in cl["points"]}
    assert weights["Fri 16 Oct"] == pytest.approx(2 ** (-20 / 28))
    total = sum(pt["weight"] for pt in cl["points"])
    mean = sum(pt["weight"] * pt["mu"] for pt in cl["points"]) / total
    assert cl["n_unmeasured"] == 0 and mean == pytest.approx(ir16.p_miss)
    assert flat.half_life_days is None and _recent(flat) is None  # 20 Oct-28 Oct: no older span


def _recent(check):
    return planner._recent_note(check)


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
    assert verify_trip_answer(re_.answer, VOCAB, OFFICIAL) == []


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
    """UC-094: counted days by REAL change time (feeder actual arrival -> connecting actual
    departure), bucketed on slack so the top row equals the made days."""
    ir16 = _by_line(_search(sc))["IR16"]
    fe = ir16.feeder
    assert (fe.feeder_line, fe.connecting_line, fe.hub) == ("S52", "IR16", "Bern")
    assert (fe.n_days, fe.spare_min, fe.required_min) == (11, 4.0, 6.0)
    # 8 Oct: 10 + 1 (IR16 late) - 7 (S52 late) = 4 min real change (slack -2); else >= 6
    assert [(b.label, b.days, b.tone) for b in fe.buckets] == [
        ("6 min or more (official minimum)", 10, "good"),
        ("5 to 6 min", 0, "warn"),
        ("4 to 5 min", 1, "bad"),
        ("3 to 4 min", 0, "bad"),
        ("under 3 min", 0, "bad"),
    ]
    assert fe.buckets[0].days == ir16.change_made
    assert sorted(fe.feeder_delays) == [0.5] * 8 + [3.0, 6.5, 7.0]
    assert sorted(fe.departure_delays) == [1.0] * 9 + [3.0, 9.0]
    assert len(fe.full_days) == 10 and (date(2026, 10, 7), 6.5) in fe.full_days
    # 7 Oct: S52 +6.5, IR16 left +9 -> made; 8 Oct: S52 +7, IR16 +1 -> missed (not listed)
    assert fe.late_days_made == [(date(2026, 10, 7), 6.5, 9.0)]


def test_change_buckets_edges():
    b = planner._change_buckets(6.0, [0.0, -0.01, -1.0, -1.01, -3.0, -3.01, 2.0], "S52")
    assert [(x.label, x.days) for x in b] == [
        ("6 min or more (official minimum)", 2), ("5 to 6 min", 2), ("4 to 5 min", 1),
        ("3 to 4 min", 1), ("under 3 min", 1),
    ]  # fmt: skip
    b = planner._change_buckets(2.0, [-0.5, -1.5, -2.5], "IR16")
    assert [(x.label, x.days) for x in b] == [
        ("2 min or more (official minimum)", 0), ("1 to 2 min", 1), ("0 to 1 min", 1),
        ("the IR16 had already left", 1),
    ]  # fmt: skip


def test_what_if(sc):
    rows = _by_line(_search(sc))["IR16"].what_if
    # 11 days with a known IR16 departure delay (cancelled 14 Oct left out); made iff
    # 10 + dep delay - feeder delay >= 6; dep delays 1.0, 9.0 (7 Oct), 3.0 (9 Oct)
    assert [(r.feeder_delay_min, r.made_days, r.n_days) for r in rows] == [
        (0.0, 11, 11), (4.0, 11, 11), (5.0, 11, 11), (6.0, 2, 11), (8.0, 1, 11), (10.0, 1, 11)
    ]  # fmt: skip
    # UC-094: how often the S52 really was that late (row 0: under 1 min late)
    assert [(r.late_days, r.n_late_days) for r in rows] == [
        (8, 11), (2, 11), (2, 11), (2, 11), (0, 11), (0, 11)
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
        "5.5 min or more (official minimum)", "4.5 to 5.5 min", "3.5 to 4.5 min",
        "2.5 to 3.5 min", "under 2.5 min",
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
        "Connections as they ran on September to December 2026 weekdays, not yet from the "
        "timetable of "
        "Fri 11 Dec 2026."
    )
    assert vm["empty_note"] is None
    assert vm["footer"] == samples.FOOTER.replace("Oct 2026", "Sep to Dec 2026")  # D-041
    card = vm["cards"][0]
    assert card == {
        "key": IR16_KEY, "dep": "07:20", "arr": "08:54", "duration": "1 h 34",
        "changes": "1 change",
        "lines": [{"label": "S52", "kind": "regional"}, {"label": "IR16", "kind": "long"}],
        "change_text": "Change at Bern · 10 min (official minimum 6) · planned track 4 → 6",
        "change_at": "Bern", "change_arr": "07:29", "change_dep": "07:39",  # UC-108
        "verdict": samples.AT_RISK,
        "verdict_caption": (
            "under the official 6 min on 1 of 11 weekdays; IR16 cancelled on 1 more weekday "
            "(not counted)"
        ),
        "strict": {  # D-045: 1 of 11 days under T = 0.09 -> at risk (crisp 0.075 / 0.25)
            **samples.AT_RISK,
            "caption": "strict (official minimum 6 min): under it on 1 of 11 weekdays",
            "text": (
                "Strict view (official minimum 6 min): a day counts as missed if you had less "
                "than the official minimum, else as made. Under it on 1 of 11 weekdays = 0.09 → "
                "At risk."
            ),
        },
    }  # fmt: skip
    assert vm["cards"][2]["changes"] == "direct" and vm["cards"][2]["change_text"] is None
    assert vm["cards"][2]["change_arr"] is None and vm["cards"][2]["change_at"] is None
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
    assert "September to December 2026 weekend days" in vm["day_note"]
    q = _query(depart_after="23:00")
    empty = list_view_model(q, [])
    assert empty["cards"] == [] and empty["header"].startswith("Bumpliz Nord → zurich hb")
    assert empty["empty_note"] == (
        "No offered connection from Bumpliz Nord to zurich hb from 23:00 on September to "
        "December 2026 "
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
        "On 1 of 11 weekdays from September to December you had less than the official 6 "
        "minutes to change at "
        "Bern. The IR16 was cancelled on 1 more weekday (14 Oct); cancelled days are not counted."
    )
    assert vm["verdict_note"] == (
        "Judged by the official minimum change time. The data shows how much time you had, not "
        "whether you made it."
    )
    assert vm["no_verdict_reason"] is None
    assert vm["plan_b_line"] == (  # UC-097: the next train to the destination, any line
        "Missed the IR16? Next train to Zürich HB: 07:44 (IR35, planned track 7), arrives "
        "09:06 (+12 min)."
    )
    assert [r["kind"] for r in vm["timeline"]] == ["start", "arrive", "depart", "end"]
    assert vm["timeline"][1]["detail"] == "arrive on planned track 4"
    assert vm["timeline"][2]["detail"] == "from planned track 6, to Zürich HB"
    assert vm["change_box"] == {
        "title": "Change at Bern · 10 min",
        "text": "Official minimum 6 min, so 4 min to spare. If the S52 arrives more than 4 min "
        "late and the IR16 leaves on time, you have less than the official 6 minutes. Planned "
        "track 4 → 6.",
    }
    assert vm["track_note"] == samples.detail_vm()["track_note"]
    ct = vm["change_time"]
    assert (ct["title"], ct["subtitle"]) == (
        "How much time did you really have at Bern?",
        "S52 actual arrival → IR16 actual departure, 11 weekdays from September to December 2026",
    )
    assert [(r["label"], r["count_text"], r["share"], r["tone"]) for r in ct["rows"]] == [
        ("6 min or more (official minimum)", "10 days", 10 / 11, "good"),
        ("5 to 6 min", "0 days", 0.0, "warn"), ("4 to 5 min", "1 day", 1 / 11, "bad"),
        ("3 to 4 min", "0 days", 0.0, "bad"), ("under 3 min", "0 days", 0.0, "bad"),
    ]  # fmt: skip
    assert ct["note"] == (
        "Your S52 arrived 0.5 to 7.0 min late (median 0.5 min late); the IR16 left 1.0 to 9.0 "
        "min late. On 7 Oct your S52 was 6.5 min late, but you still had the official 6 "
        "minutes: the IR16 left Bern 9 min late."
    )
    wi = vm["what_if"]
    assert (wi["title"], wi["subtitle"]) == (
        "How late can your S52 be?",
        "Bern, 11 weekdays from September to December 2026",
    )
    assert wi["columns"] == ["S52", "How often it was", "You'd still have 6 min"]
    assert [(r["label"], r["often_text"], r["count_text"]) for r in wi["rows"]] == [
        ("on time", "8 of 11 days", "11 of 11 days"),
        ("4 min late", "2 of 11 days", "11 of 11 days"),
        ("5 min late", "2 of 11 days", "11 of 11 days"),
        ("6 min late", "2 of 11 days", "2 of 11 days"),
        ("8 min late", "0 of 11 days", "1 of 11 days"),
        ("10 min late", "0 of 11 days", "1 of 11 days"),
    ]
    assert wi["note"] == (
        'How often it was: "on time" = under 1 min late, the other rows = at least that late. '
        "You'd still have 6 min: uses how late the IR16 really left Bern on each day."
    )
    assert vm["arrival"] == {
        "title": "Arrival in Zürich HB",
        "text": "On 6 of the 8 weekdays with the official 6 minutes at Bern and this timetable, "
        "you arrived at most 3 min late; almost 5 min late on 1 day, 8 min late on 1 day.",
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
    assert vm["footer"] == samples.FOOTER.replace("Oct 2026", "Sep to Dec 2026")  # D-041
    math_ = vm["verdict_math"]  # UC-093: p_miss = 1/11 = 0.09 -> safe 0.18, at risk 0.82
    assert (math_["input"], math_["value"]) == ("p_miss", ir16.p_miss)
    assert math_["share_text"] == (
        "Share of the 11 counted weekdays with less than the official 6 minutes at Bern: "
        "p_miss = 0.09 (1 of 11; a day only a few seconds short counts partly)."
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
    assert vm["arrival"] is None and vm["verdict_note"] is None
    assert vm["change_time"]["subtitle"] == (
        "S52 actual arrival → IR16 actual departure, 2 weekend days from September to December 2026"
    )
    re_ = _by_line(_search(sc))["RE"]
    vm = detail_view_model(_query(), re_)
    assert vm["title"] == "07:35 → 08:59 · direct RE, no change"
    assert vm["verdict"] is None and vm["no_verdict_reason"] == "direct train, no change to check"
    assert vm["verdict_headline"] == (
        "No change on this trip. The RE ran on 11 weekdays from September to December. The RE was "
        "cancelled on "
        "1 more weekday (6 Oct); cancelled days are not counted."
    )
    assert [r["kind"] for r in vm["timeline"]] == ["start", "end"]
    assert vm["change_box"] is vm["change_time"] is vm["what_if"] is vm["plan_b_line"] is None
    assert vm["verdict_note"] is None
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
    allowed |= {f"{late.a:g}", f"{late.b:g}", f"{planner.ON_TIME_BELOW:g}"}
    for c in checks:
        dump = c.model_dump(mode="json")
        allowed |= _numbers(c.model_dump_json())
        for x in _floats(dump):
            allowed |= {f"{x:g}", f"{abs(round(x, 1)):g}", f"{x:.2f}", f"{np.floor(x + 0.5):g}",
                        f"{np.ceil(x):g}", f"{abs(round(x, 1)):.1f}"}  # fmt: skip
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
        if c.answer is not None:  # UC-098: the days named in the cluster graph
            allowed |= {str(d.operating_day.day) for d in c.answer.days}
        if c.feeder is not None:  # UC-094: full-time days, median feeder delay (one decimal)
            allowed |= {str(d.day) for d, _ in c.feeder.full_days}
            if c.feeder.feeder_delays:
                allowed |= {f"{abs(round(float(np.median(c.feeder.feeder_delays)), 1)):.1f}"}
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
            for row, b in zip(vm["change_time"]["rows"], c.feeder.buckets, strict=True):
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
    october = f.preregistered_period(APP)  # the board shows the October data (D-041)
    checks = search(q, arrivals, connections, VOCAB, october, hub_trips, tracks)
    cards = {c["key"]: c for c in list_view_model(q, checks)["cards"]}
    ir16 = "S52#16223 07:19>07:26 | IR16#2163 07:36>08:54"
    ir35 = "S52#16223 07:19>07:26 | IR35#2361 07:38>09:06"
    ic81 = "S5#15525 07:46>07:52 | IC81#809 08:02>08:58"
    assert list(cards)[:3] == [ir16, ir35, ic81]
    assert not any("IC1#707" in k for k in cards)  # 5 min < official 6: not offered
    for key, word, caption in [
        (ir16, "safe", "planned 10 min on most weekdays"),  # D-039: against the planned time
        (ir35, "safe", "planned 12 min on most weekdays"),
        (ic81, "safe", "planned 10 min on most weekdays"),  # D-037: 13 Oct (cancelled) left out
    ]:
        assert cards[key]["verdict"]["word"] == word and cards[key]["verdict_caption"] == caption
    assert cards[ir16]["change_text"] == samples.list_vm()["cards"][0]["change_text"]
    detail = detail_view_model(q, next(c for c in checks if c.itinerary.key == ir16))
    board = samples.detail_vm()
    for k in ("title", "subtitle", "verdict", "verdict_headline", "verdict_note", "plan_b_line",
              "change_box", "track_note", "footer", "change_time"):  # fmt: skip
        assert detail[k] == board[k], k
    for k in ("title", "subtitle", "columns", "note"):
        assert detail["what_if"][k] == board["what_if"][k], k
    assert [(r["label"], r["often_text"], r["count_text"]) for r in detail["what_if"]["rows"]] == [
        (r["label"], r["often_text"], r["count_text"]) for r in board["what_if"]["rows"]
    ]
    assert detail["arrival"]["text"] == board["arrival"]["text"]
    for c in checks:
        if c.answer is not None:
            assert verify_trip_answer(c.answer, VOCAB, APP) == []
    sat = PlannerQuery(origin="Bumpliz Nord", destination="Zürich HB", travel_date=SATURDAY,
                       depart_after="07:15")  # fmt: skip
    weekend = {c.itinerary.key: c for c in search(sat, arrivals, connections, VOCAB, APP,
                                                  hub_trips, tracks)}  # fmt: skip
    assert weekend[ir16].verdict is None
    assert re.fullmatch(r"only \d \w[\w ]* of history \(minimum 10\)",
                        weekend[ir16].no_verdict_reason)  # fmt: skip


# ---------------------------------------------------------------------------- change rule (D-045)


def test_change_rule_on_the_synthetic_ir16(sc):
    """D-045 (the app's setting): IR16 planned 10 min, official 6; "missed" = c < 6 with a
    soft edge of 1 min. 5 Oct: 8 min real (>= 7 -> 0), 8 Oct: 4 min (<= 5 -> 1), the others
    >= 9 min (0); 14 Oct IR16 cancelled, not counted (D-037) -> p_miss 1 / 11 -> at risk.
    The strict view counts 1 of 11 days under the official minimum = 0.09 -> at risk too."""
    assert CONFIG["exact_trip"]["yardstick"] == "change"
    ir16 = _by_line(_search(sc, config=CONFIG))["IR16"]
    counted = ir16.answer.counted_days()
    assert ir16.yardstick == "change" and len(counted) == ir16.change_days == 11
    assert len(ir16.cancelled_days) == 1 and not any(d.cancelled for d in counted)
    mu = VOCAB.change_missed(np.array([d.actual_change_min for d in counted]), 6.0)
    assert ir16.p_miss == pytest.approx(float(mu.mean())) == pytest.approx(1 / 11)
    assert ir16.verdict == "at_risk" and verify_trip_answer(ir16.answer, VOCAB, CONFIG) == []
    assert (ir16.strict_missed, ir16.strict_verdict) == (1, "at_risk")
    assert ir16.strict_share == pytest.approx(1 / 11) and ir16.strict_missed == ir16.change_missed
    vm = detail_view_model(_query(), ir16)
    assert vm["verdict_headline"] == (
        "On most weekdays you have enough time to change at Bern, but sometimes too little."
    )
    assert vm["fuzzy_parts"]["q"]["word"] == "most"
    assert vm["fuzzy_parts"]["q"]["what"] == "had enough time to change"
    # one fully missed day on 11: 'most' does not pass the evidence check, the count leads
    assert vm["why"][0]["sentence"] == (
        "At Bern (planned 10 min, official minimum 6 min) you had 7 or more minutes on 10 of 11 "
        "weekdays, at least the official 6 minutes on 10, and 5 minutes or less on 1. If you "
        "miss the IR16, the next train gets you there 12 min later."
    )
    assert vm["strict"]["word"] == "at_risk" and "1 of 11 weekdays" in vm["strict"]["caption"]
    assert [(r["label"], r["count_text"], r["tone"]) for r in vm["change_time"]["rows"]] == [
        ("7 min or more (planned 10)", "10 days", "good"),
        ("6 to 7 min (official minimum or more)", "0 days", "warn"),
        ("5 to 6 min", "0 days", "warn"), ("4 to 5 min", "1 day", "bad"),
        ("3 to 4 min", "0 days", "bad"), ("2 to 3 min", "0 days", "bad"),
        ("under 2 min", "0 days", "bad"),
    ]  # fmt: skip
    statuses = {d["day"]: d["status"] for d in vm["days"]}
    assert statuses["Mon 2026-10-05"] == "enough time"
    assert statuses["Thu 2026-10-08"] == "too little time, next train"
    share_text = vm["verdict_math"]["share_text"]
    assert "too little time to change at Bern: p_miss = 0.09" in share_text
    assert "5 min or less, half at exactly 6 min, not at all from 7 min" in share_text
    cl = vm["verdict_math"]["cluster"]
    assert cl["rule"] == "change" and cl["full"] == 10.0 - (6.0 - 1.0)  # 'lost' edge at T - 1
    assert cl["grace"] == 10.0 - (6.0 + 1.0)  # 'kept' edge at T + 1
    for pt in cl["points"]:
        assert pt["mu"] == pytest.approx(float(VOCAB.change_missed(pt["change"], 6.0)))
        c = pt["change"]
        assert pt["zone"] == ("kept" if c >= 7 else "lost" if c <= 5 else "partly")
    assert cl["curve"]["mu"] == pytest.approx(
        list(VOCAB.change_missed(10.0 + np.array(cl["curve"]["slack"]), 6.0))
    )
    assert min(cl["curve"]["slack"]) <= -(10.0 - 5.0)  # the curve reaches 'fully missed'
    card = list_view_model(_query(), [ir16])["cards"][0]
    assert card["verdict_caption"] == "planned 10 min on most weekdays, sometimes too little time"


def test_strict_view_is_the_crisp_official_count():
    """D-045: a day is strictly missed iff c < T (unknown change time: by status); the share
    is unweighted and decided with the crisp baseline's thresholds (0.075 / 0.25). Three days
    half a minute short of T on 20: strict at risk (0.15); the fuzzy word counts them 0.75
    each (soft edge of 1 min around T) -> p_miss 0.1125 -> at risk as well."""
    legs = [Leg(line="S52", train_no="1", from_stop="A", to_stop="Bern", planned_dep="07:20",
                planned_arr="07:29"),
            Leg(line="IR16", train_no="2", from_stop="Bern", to_stop="Zürich HB",
                planned_dep="07:39", planned_arr="08:54")]  # fmt: skip
    it = Itinerary(key=itinerary_key(legs), legs=legs, change_at="Bern", planned_change_min=10.0,
                   required_min=6.0, offered=True, planned_arrival="08:54", n_days=20)  # fmt: skip
    day0 = date(2026, 10, 1)

    def day(i: int, c: float) -> planner.DayReplay:
        missed = c < 6.0
        return planner.DayReplay(
            operating_day=day0 + timedelta(days=i), status="missed_plan_b" if missed else "made",
            required_min=6.0, actual_change_min=c, slack_min=c - 6.0, caught=legs[1],
            plan_b_source="connections" if missed else None,
        )  # fmt: skip

    days = [day(i, 5.5 if i in (2, 7, 11) else 10.0) for i in range(20)]
    k, share, word = planner.strict_view(days, it, CONFIG)
    assert (k, word) == (3, "at_risk") and share == pytest.approx(0.15)
    mu = VOCAB.change_missed(np.array([d.actual_change_min for d in days]), 6.0)
    assert float(mu.mean()) == pytest.approx(3 * 0.75 / 20)
    assert decide(float(mu.mean()), decision_sets(CONFIG)) == "at_risk"
    assert planner.strict_view([], it, CONFIG) == (0, None, None)
    unknown = [planner.DayReplay(operating_day=day0, status="missed_no_plan_b",
                                 required_min=6.0)]  # fmt: skip
    assert planner.strict_view(unknown, it, CONFIG)[0] == 1
