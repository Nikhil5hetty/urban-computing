"""UC-088: exact-trip verdict, "Why" sentences, faithfulness check and view model (D-035).

Days are built directly as `DayReplay` lists with the values UC-087 expects on
`factories.exact_trip_scenario()`, so these tests do not need UC-087's code.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest
import yaml

from tests import factories
from urban_computing.assistant.engine import COUNT, NoDataError, decide, decision_sets
from urban_computing.assistant.render import percent_bound
from urban_computing.assistant.trip_answer import (
    GRACE_SLACK,
    LATE,
    MISSED_OFFICIAL,
    OFFICIAL_SLACK,
    YARDSTICKS,
    grace_of,
    slack_words,
    trip_answer,
    trip_view_model,
    verdict_rule,
    verify_trip_answer,
    yardstick,
)
from urban_computing.assistant.trip_contract import (
    DayReplay,
    Itinerary,
    Leg,
    PlanB,
    TrackInfo,
    itinerary_key,
)
from urban_computing.fuzzy.vocabulary import load_vocabulary

ROOT = Path(__file__).resolve().parents[1]
STUDY = yaml.safe_load((ROOT / "config" / "study.yaml").read_text())
APP = STUDY  # the app's settings (recency weights, D-040)
# The rule tests below run unweighted (half_life_days None); weighting is tested at the end.
STUDY = {**STUDY, "exact_trip": {**STUDY["exact_trip"], "half_life_days": None}}
# The UC-088 tests pin the arrival rule (D-035 (7)); the change rule (D-036) is tested below.
# Both pin the pre-registered slack words; the D-038 grace words (the app's setting) are
# tested at the end (UC-095).
OFFICIAL = {"slack_words": OFFICIAL_SLACK, "yardstick": "official"}
CONFIG = {**STUDY, "exact_trip": {**STUDY["exact_trip"], "verdict": "arrival", **OFFICIAL}}
CHANGE = {**STUDY, "exact_trip": {**STUDY["exact_trip"], "verdict": "change", **OFFICIAL}}
GRACE = {
    **STUDY,
    "exact_trip": {**STUDY["exact_trip"], "verdict": "change", "yardstick": "official"},
}
PLANNED = {  # D-039, the planned yardstick
    **STUDY,
    "exact_trip": {**STUDY["exact_trip"], "verdict": "change", "yardstick": "planned"},
}
CHANGE_RULE = {**STUDY, "exact_trip": {**STUDY["exact_trip"], "verdict": "change"}}  # D-045
VOCAB = load_vocabulary(ROOT / "config" / "vocabulary.yaml")
MON, TUE, WED, THU, FRI, _SAT, CHANGED = factories.TRIP_DAYS

S52 = Leg(line="S52", train_no="15201", from_stop="Bern Bümpliz Nord", to_stop="Bern",
          planned_dep="07:20", planned_arr="07:29")  # fmt: skip
IC1 = Leg(line="IC1", train_no="701", from_stop="Bern", to_stop="Zürich HB",
          planned_dep="07:34", planned_arr="08:28")  # fmt: skip
IR16 = Leg(line="IR16", train_no="2001", from_stop="Bern", to_stop="Zürich HB",
           planned_dep="07:39", planned_arr="08:54")  # fmt: skip


def _itinerary(second: Leg = IC1, required: float = 6.0, n_days: int = 6) -> Itinerary:
    legs = [S52, second]
    gap = float(int(second.planned_dep[3:]) - 29)
    return Itinerary(key=itinerary_key(legs), legs=legs, change_at="Bern",
                     planned_change_min=gap, required_min=required,
                     offered=required <= gap, planned_arrival=second.planned_arr,
                     n_days=n_days)  # fmt: skip


IC1_IT = _itinerary(IC1)  # planned gap 5 < T_pair 6: not offered
IR16_IT = _itinerary(IR16, n_days=5)  # planned gap 10: offered
PLAN_B = PlanB(leg=IR16, wait_min=5.0, extra_min=26.0, planned_track="6", n_days=5)
TRACKS = TrackInfo(hub="Bern", arrival_track="4", departure_track="7", varies=True, n_days=6)


def _made(day: date, required: float, actual: float, delay: float, leg: Leg = IC1):
    return DayReplay(operating_day=day, status="made", required_min=required,
                     actual_change_min=actual, slack_min=actual - required, caught=leg,
                     arrival_delay_min=delay)  # fmt: skip


def _plan_b_day(day: date, required: float, actual: float, delay: float):
    return DayReplay(operating_day=day, status="missed_plan_b", required_min=required,
                     actual_change_min=actual, slack_min=actual - required, caught=IR16,
                     arrival_delay_min=delay, plan_b_source="connections")  # fmt: skip


def ic1_days_own4() -> list[DayReplay]:
    """IC1 itinerary with my_change_min=4 (UC-087): made on 5 days, the late-feeder day
    (S52 +4 min) missed with slack -3, IR16 caught, +29 min at Zürich HB."""
    return [
        _made(MON, 4.0, 5.0, 1.0),
        _made(TUE, 4.0, 4.5, 0.0),
        _plan_b_day(WED, 4.0, 1.0, 29.0),
        _made(THU, 4.0, 5.0, 0.0),
        _made(FRI, 4.0, 4.0, 6.0),
        _made(CHANGED, 4.0, 5.0, 0.0),
    ]


def ir16_days() -> list[DayReplay]:
    """IR16 08:54 itinerary, official rule (T_pair 6, planned gap 10), with hub_trips:
    Thu not planned, 12 Oct timetable changed, made on the 4 other weekdays."""
    return [
        _made(MON, 6.0, 10.0, 0.0, IR16),
        _made(TUE, 6.0, 9.5, 1.0, IR16),
        _made(WED, 6.0, 6.0, 3.0, IR16),
        DayReplay(operating_day=THU, status="not_planned"),
        _made(FRI, 6.0, 9.0, 0.0, IR16),
        DayReplay(operating_day=CHANGED, status="timetable_changed"),
    ]


def weekdays(n: int, start: date = date(2026, 10, 1)) -> list[date]:
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def ic1_own4():
    q = factories.trip_question(my_change_min=4)
    return trip_answer(q, IC1_IT, ic1_days_own4(), VOCAB, CONFIG, PLAN_B, TRACKS)


def ir16_official():
    return trip_answer(factories.trip_question(), IR16_IT, ir16_days(), VOCAB, CONFIG)


# ---------------------------------------------------------------------------- verdict


def test_ic1_own_change_time_is_risky_on_arrival():
    ans = ic1_own4()
    assert ans.p_miss == pytest.approx(1 / 6)
    assert ans.p_late == pytest.approx(2 / 6)  # Wed +29 (plan B), Fri +6
    assert ans.decision == "risky"
    assert ans.judged_against == "own"
    assert ans.plan_b == PLAN_B and ans.tracks == TRACKS
    assert ans.provenance.period == "2026-09-12..2026-12-11"


def test_ir16_counts_only_counted_days_and_is_safe():
    ans = ir16_official()
    assert (ans.p_miss, ans.p_late, ans.decision) == (0.0, 0.0, "safe")
    assert len(ans.counted_days()) == 4 and len(ans.days) == 6
    assert ans.judged_against == "official"
    for e in ans.explanations:  # counted days only
        assert e.n == 4


def test_skipped_days_never_enter_and_no_counted_day_raises():
    with pytest.raises(NoDataError):
        trip_answer(factories.trip_question(), IR16_IT,
                    [DayReplay(operating_day=THU, status="not_planned"),
                     DayReplay(operating_day=CHANGED, status="timetable_changed"),
                     DayReplay(operating_day=FRI, status="no_data")],
                    VOCAB, CONFIG)  # fmt: skip
    # Adding skipped days changes nothing but the day list
    base = trip_answer(factories.trip_question(), IR16_IT, ir16_days()[:3], VOCAB, CONFIG)
    more = ir16_official()
    assert (base.p_miss, base.p_late, base.decision) == (0.0, 0.0, "safe")
    assert more.p_late == base.p_late


def test_cheap_miss_is_safe_and_said_plainly():
    """Every miss followed by a plan B arriving < 3 min late: p_miss > 0, p_late = 0, safe."""
    days = []
    for i, d in enumerate(weekdays(20)):
        days.append(_plan_b_day(d, 4.0, 2.0, 2.0) if i in (3, 9, 15) else _made(d, 4.0, 5.0, 0.0))
    ans = trip_answer(factories.trip_question(my_change_min=4), IC1_IT, days, VOCAB, CONFIG)
    assert ans.p_miss == pytest.approx(3 / 20) and ans.p_miss > 0
    assert ans.p_late == 0.0 and ans.decision == "safe"
    count = [e for e in ans.explanations if e.summarizer == MISSED_OFFICIAL][-1]
    assert count.sentence == (
        "On 3 of 20 weekdays you had less than your 4 minutes at Bern. If you then miss the "
        "IC1, the next train gets you there at most about 2 min later."
    )
    assert verify_trip_answer(ans, VOCAB, CONFIG) == []


def test_cost_wording_of_one_cheap_miss():
    days = [_plan_b_day(d, 4.0, 2.0, 4.2) if i == 2 else _made(d, 4.0, 5.0, 0.0)
            for i, d in enumerate(weekdays(20))]  # fmt: skip
    ans = trip_answer(factories.trip_question(my_change_min=4), IC1_IT, days, VOCAB, CONFIG)
    assert ans.explanations[-1].sentence == (
        "On 1 of 20 weekdays you had less than your 4 minutes at Bern. If you then miss the "
        "IC1, the next train gets you there only about 4 min later."
    )
    on_time = [_plan_b_day(MON, 4.0, 2.0, -0.4), _made(TUE, 4.0, 5.0, 0.0)]
    ans = trip_answer(factories.trip_question(my_change_min=4), IC1_IT, on_time, VOCAB, CONFIG)
    assert ans.explanations[-1].sentence == (
        "On 1 of 2 weekdays you had less than your 4 minutes at Bern. If you then miss the "
        "IC1, the next train still gets you to Zürich HB on time."
    )


def test_partial_memberships_and_cancellations():
    days = [
        _made(MON, 6.0, 5.8, 4.0),  # slack -0.2: mu_missed 0.4; delay 4: late 0.5
        DayReplay(
            operating_day=TUE, status="missed_no_plan_b", cancelled=True, required_min=6.0
        ),  # fmt: skip
        DayReplay(operating_day=WED, status="missed_no_plan_b", required_min=6.0),  # slack None
        _made(FRI, 6.0, 8.0, 12.0),  # very late
    ]
    ans = trip_answer(factories.trip_question(), IR16_IT, days, VOCAB, CONFIG)
    assert ans.p_miss == pytest.approx((0.4 + 1 + 1 + 0) / 4)
    assert ans.p_late == pytest.approx((0.5 + 1.0) / 2)  # days without arrival left out
    arrival = [e for e in ans.explanations if e.summarizer == LATE and e.quantifier == COUNT]
    assert arrival[0].sentence == (
        "You reached Zürich HB 5 or more minutes late on 1 of 2 weekdays (3 to 5 minutes late "
        "on 1 more); 2 weekdays with no measured arrival are left out."
    )
    change = [e for e in ans.explanations if e.summarizer == MISSED_OFFICIAL][-1]
    assert change.sentence == (
        "On 1 of 4 weekdays you had less than the official 6 minutes at Bern, and on 1 more "
        "a train was cancelled. No later train was found on those days."
    )
    assert verify_trip_answer(ans, VOCAB, CONFIG) == []


def test_no_arrival_on_any_counted_day_raises():
    days = [DayReplay(operating_day=MON, status="missed_no_plan_b", cancelled=True)]
    with pytest.raises(NoDataError):
        trip_answer(factories.trip_question(), IR16_IT, days, VOCAB, CONFIG)


def test_direct_trip_has_no_change_share():
    legs = [IC1]
    it = Itinerary(key=itinerary_key(legs), legs=legs, planned_arrival="08:28", n_days=3)
    q = factories.trip_question(origin="Bern", change_at=None)
    days = [
        DayReplay(operating_day=MON, status="made", caught=IC1, arrival_delay_min=1.0),
        DayReplay(operating_day=TUE, status="missed_no_plan_b", cancelled=True),
        DayReplay(operating_day=WED, status="made", caught=IC1, arrival_delay_min=6.0),
    ]
    ans = trip_answer(q, it, days, VOCAB, CONFIG)
    assert ans.p_miss is None and ans.p_late == pytest.approx(0.5)
    assert ans.explanations[-1].sentence == "The IC1 was cancelled on 1 of 3 weekdays."
    assert verify_trip_answer(ans, VOCAB, CONFIG) == []
    vm = trip_view_model(ans)
    assert vm["plan_b_text"] is None and vm["offered_note"] is None
    assert [d["status"] for d in vm["days"]] == ["ran", "cancelled", "ran"]
    with pytest.raises(ValueError):  # question changes at Bern, the itinerary does not
        trip_answer(factories.trip_question(), it, days, VOCAB, CONFIG)


# ---------------------------------------------------------------------------- explanations


def test_ic1_explanations_count_sentences_always_shown():
    ans = ic1_own4()
    sentences = [e.sentence for e in ans.explanations]
    # 6 days: the evidence check hides the quantifier sentences, the counts are always shown
    assert sentences == [
        "You reached Zürich HB 5 or more minutes late on 2 of 6 weekdays.",
        "On 1 of 6 weekdays you had less than your 4 minutes at Bern. If you then miss the "
        "IC1, the next train gets you there 29 min later.",
    ]
    assert all(e.quantifier == COUNT and e.truth == 1.0 for e in ans.explanations)
    assert [e.n for e in ans.explanations] == [6, 6]


def test_ir16_count_sentences():
    ans = ir16_official()
    assert [e.sentence for e in ans.explanations] == [
        "You reached Zürich HB at most 3 minutes late on all 4 weekdays.",
        "On all 4 weekdays you had at least the official 6 minutes at Bern.",
    ]


def test_quantifier_sentences_pass_the_evidence_check_with_enough_days():
    days = [
        _plan_b_day(d, 4.0, 1.0, 29.0) if i == 7 else _made(d, 4.0, 5.0, 0.0)
        for i, d in enumerate(weekdays(30))
    ]
    ans = trip_answer(factories.trip_question(my_change_min=4), IC1_IT, days, VOCAB, CONFIG)
    assert ans.decision == "safe"  # p_late = 1/30
    quantified = [e for e in ans.explanations if e.quantifier != COUNT]
    assert [e.sentence for e in quantified] == [
        "On few weekdays you reach Zürich HB 5 or more minutes late.",
        "On few weekdays you have less than your change time at Bern.",
    ]
    beta = CONFIG["mining"]["beta"]
    for e in quantified:
        ev = e.evidence
        assert e.truth >= beta and e.n == 30
        assert ev.n_clusters == 30 and ev.v_low >= beta  # clusters = operating days
        assert (ev.interval, ev.level) == (
            CONFIG["mining"]["evidence_interval"],
            CONFIG["mining"]["evidence_ci_level"],
        )
    # Order: arrival quantifier, arrival count, change quantifier, change count
    assert [e.summarizer for e in ans.explanations] == [
        LATE,
        LATE,
        MISSED_OFFICIAL,
        MISSED_OFFICIAL,
    ]
    assert ans.explanations[-1].sentence == (  # rare but not cheap: no "but"
        "On 1 of 30 weekdays you had less than your 4 minutes at Bern. If you then miss the "
        "IC1, the next train gets you there 29 min later."
    )
    assert verify_trip_answer(ans, VOCAB, CONFIG) == []


def test_evidence_check_hides_weak_sentences():
    """Few days: truth of 'few' is 1 at p = 0, but the interval is too wide to pass."""
    ans = ir16_official()
    assert all(e.quantifier == COUNT for e in ans.explanations)
    cfg = {**CONFIG, "mining": {**CONFIG["mining"], "evidence_ci_level": 0.5}}
    days = ir16_days() + [_made(d, 6.0, 10.0, 0.0, IR16) for d in weekdays(8, date(2026, 10, 19))]
    loose = trip_answer(factories.trip_question(), IR16_IT, days, VOCAB, cfg)
    assert any(e.quantifier == "few" for e in loose.explanations)
    assert verify_trip_answer(loose, VOCAB, cfg) == []


# ---------------------------------------------------------------------------- verify


@pytest.mark.parametrize("build", [ic1_own4, ir16_official])
def test_verify_accepts_built_answers(build):
    assert verify_trip_answer(build(), VOCAB, CONFIG) == []


def test_verify_accepts_randomised_answers():
    rng = np.random.default_rng(CONFIG["study"]["seed"])
    for _ in range(25):
        days = []
        for d in weekdays(int(rng.integers(1, 40))):
            slack = float(rng.normal(1.0, 2.0))
            delay = float(rng.normal(2.0, 4.0))
            if slack < 0:
                days.append(_plan_b_day(d, 4.0, 4.0 + slack, delay + 20.0))
            else:
                days.append(_made(d, 4.0, 4.0 + slack, delay))
        q = factories.trip_question(my_change_min=4)
        ans = trip_answer(q, IC1_IT, days, VOCAB, CONFIG)
        assert verify_trip_answer(ans, VOCAB, CONFIG) == []


def test_verify_names_tampering():
    ans = ic1_own4()
    bad_p = ans.model_copy(update={"p_miss": 0.5})
    assert any(m.startswith("p_miss") for m in verify_trip_answer(bad_p, VOCAB, CONFIG))
    bad_late = ans.model_copy(update={"p_late": 0.0})
    assert any(m.startswith("p_late") for m in verify_trip_answer(bad_late, VOCAB, CONFIG))
    bad_d = ans.model_copy(update={"decision": "safe"})
    assert any(m.startswith("decision") for m in verify_trip_answer(bad_d, VOCAB, CONFIG))
    e0 = ans.explanations[0].model_copy(update={"truth": 0.7})
    bad_t = ans.model_copy(update={"explanations": [e0, *ans.explanations[1:]]})
    assert any("truth" in m for m in verify_trip_answer(bad_t, VOCAB, CONFIG))
    e1 = ans.explanations[1].model_copy(update={"n": 5})
    bad_n = ans.model_copy(update={"explanations": [ans.explanations[0], e1]})
    assert any(" n:" in m for m in verify_trip_answer(bad_n, VOCAB, CONFIG))
    bad_s = ans.model_copy(update={"explanations": ans.explanations[:1]})
    assert verify_trip_answer(bad_s, VOCAB, CONFIG)
    # a tampered day changes the recomputed shares
    days = list(ans.days)
    days[4] = _made(FRI, 4.0, 4.0, 0.0)
    assert verify_trip_answer(ans.model_copy(update={"days": days}), VOCAB, CONFIG)


def test_verify_checks_evidence_numbers():
    days = [_made(d, 4.0, 5.0, 0.0) for d in weekdays(30)]
    ans = trip_answer(factories.trip_question(my_change_min=4), IC1_IT, days, VOCAB, CONFIG)
    e0 = ans.explanations[0]
    assert e0.evidence is not None
    tampered = e0.model_copy(update={"evidence": e0.evidence.model_copy(update={"hi": 0.01})})
    bad = ans.model_copy(update={"explanations": [tampered, *ans.explanations[1:]]})
    assert any("evidence hi" in m for m in verify_trip_answer(bad, VOCAB, CONFIG))


# ---------------------------------------------------------------------------- view model


def test_view_model_keys_and_texts():
    vm = trip_view_model(ic1_own4())
    assert set(vm) >= {"question", "itinerary", "offered_note", "decision", "explanations",
                       "plan_b_text", "tracks_text", "days", "skipped_note", "period",
                       "footer"}  # fmt: skip
    assert vm["decision"] == {"word": "risky", "label": "Risky", "color": "red"}
    assert vm["plan_b_text"] == (
        "If you miss the IC1, the IR16 leaves 5 min later, arrives 08:54, +26 min."
    )
    assert vm["question"] == (
        "Bern Bümpliz Nord → Bern → Zürich HB · weekdays · leaving 07:00–08:00 · "
        "your change time 4 min"
    )
    assert vm["itinerary"] == [
        "S52 #15201 Bern Bümpliz Nord 07:20 → Bern 07:29",
        "IC1 #701 Bern 07:34 → Zürich HB 08:28",
    ]
    assert vm["days"][2] == {"day": "Wed 2026-10-07", "status": "too little time, next train",
                             "counted": True, "slack": "-3 min", "delay": "+29 min",
                             "caught": "IR16 #2001"}  # fmt: skip
    assert vm["skipped_note"] is None
    assert vm["footer"] == "Data: opentransportdata.swiss (Ist-Daten, Sep to Dec 2026)"
    e = vm["explanations"][0]
    assert (e["truth"], e["badge"], e["n_text"]) == (None, None, "based on 6 days")


def test_offered_note_names_official_minimum_and_judging():
    own = trip_view_model(ic1_own4())["offered_note"]
    assert "6 min" in own and "Bern" in own and "does not offer" in own
    assert "your own change time of 4 min" in own
    days = [_plan_b_day(d, 6.0, 5.0, 26.0) for d in (MON, TUE)]
    official = trip_view_model(trip_answer(factories.trip_question(), IC1_IT, days, VOCAB, CONFIG))[
        "offered_note"
    ]
    assert official == (
        "The timetable does not offer this change at Bern: the official minimum transfer time "
        "is 6 min, the plan leaves 5 min. The answer is judged against the official 6 min; "
        "give your own change time to judge it against yours."
    )
    assert trip_view_model(ir16_official())["offered_note"] is None


def test_tracks_text_says_planned_track_only():
    vm = trip_view_model(ic1_own4())
    assert vm["tracks_text"] == (
        "Planned track: arrive on 4, depart from 7 on most days; plan B IR16 from 6 "
        "(planned; it varies between days, and the actual platform may differ)."
    )
    fixed = ic1_own4().model_copy(update={"tracks": TRACKS.model_copy(update={"varies": False}),
                                          "plan_b": None})  # fmt: skip
    assert trip_view_model(fixed)["tracks_text"] == (
        "Planned track: arrive on 4, depart from 7 (planned; the actual platform may differ)."
    )
    for ans in (ic1_own4(), fixed):
        text = trip_view_model(ans)["tracks_text"].lower()
        assert "planned track" in text
        assert not re.search(r"actual (platform|track) (is|was)\b", text)
    assert trip_view_model(ir16_official())["tracks_text"] is None


def test_skipped_note():
    assert trip_view_model(ir16_official())["skipped_note"] == (
        "2 days skipped: on 1 the timetable did not run the S52 → IR16 (planned); on 1 the "
        "trains ran with other planned times (timetable change)."
    )
    days = ir16_days()[:3] + [DayReplay(operating_day=THU, status="not_planned")]
    ans = trip_answer(factories.trip_question(), IR16_IT, days, VOCAB, CONFIG)
    assert trip_view_model(ans)["skipped_note"] == (
        "1 day skipped: the timetable did not run the S52 → IR16 that day (planned)."
    )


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


@pytest.mark.parametrize(
    "build",
    [ic1_own4, ir16_official,
     lambda: trip_answer(factories.trip_question(my_change_min=4), IC1_IT,
                         [_made(d, 4.0, 5.0, 0.0) for d in weekdays(30)], VOCAB, CONFIG)],
)  # fmt: skip
def test_every_number_shown_comes_from_the_answer(build):
    ans = build()
    vm = trip_view_model(ans)
    dump = ans.model_dump(mode="json")
    allowed = _numbers(ans.model_dump_json())
    for x in _floats(dump):  # the same field, formatted
        allowed |= {f"{x:g}", f"{abs(round(x, 1)):g}", f"{x:.2f}"}
    for e in ans.explanations:
        if e.evidence is not None:
            allowed |= {percent_bound(e.evidence.lo), percent_bound(e.evidence.hi),
                        f"{100 * e.evidence.level:.0f}"}  # fmt: skip
    allowed |= {str(k) for k in ans.status_counts().values()}  # day counts of the day list
    allowed |= {str(len(ans.counted_days())), str(len(ans.days) - len(ans.counted_days()))}
    allowed |= {"1.1"}  # "1.1": the H1.1 check's name
    shown = set().union(*(_numbers(s) for s in _strings(vm)))
    assert shown <= allowed, shown - allowed


def test_methods_documents_exact_trip_rule():
    text = (ROOT / "docs" / "methods.md").read_text(encoding="utf-8")
    assert "Exact trip (app only, D-035)" in text
    assert "decide(p_late)" in text


# ---------------------------------------------------------------------------- change rule (UC-090)


def test_change_rule_decides_on_p_miss_and_explains_the_change_first():
    """D-036: `exact_trip.verdict: change` -> decide(p_miss); the same days under the
    arrival rule are risky (p_late = 2/6), under the change rule at risk (p_miss = 1/6)."""
    q = factories.trip_question(my_change_min=4)
    ans = trip_answer(q, IC1_IT, ic1_days_own4(), VOCAB, CHANGE, PLAN_B, TRACKS)
    assert ans.p_miss == pytest.approx(1 / 6) and ans.p_late == pytest.approx(2 / 6)
    assert ans.decision == "at_risk" == decide(ans.p_miss, decision_sets(CHANGE))
    assert ic1_own4().decision == "risky"
    assert [e.summarizer for e in ans.explanations] == [MISSED_OFFICIAL, LATE]
    assert verify_trip_answer(ans, VOCAB, CHANGE) == []
    assert verify_trip_answer(ans, VOCAB, CONFIG)  # the arrival rule recomputes otherwise
    bad = ans.model_copy(update={"decision": "risky"})
    assert any("from p_miss" in m for m in verify_trip_answer(bad, VOCAB, CHANGE))


def test_change_rule_quantified_order_and_randomised_faithfulness():
    days = [
        _plan_b_day(d, 4.0, 1.0, 29.0) if i == 7 else _made(d, 4.0, 5.0, 0.0)
        for i, d in enumerate(weekdays(30))
    ]
    ans = trip_answer(factories.trip_question(my_change_min=4), IC1_IT, days, VOCAB, CHANGE)
    assert [e.summarizer for e in ans.explanations] == [
        MISSED_OFFICIAL,
        MISSED_OFFICIAL,
        LATE,
        LATE,
    ]
    rng = np.random.default_rng(CONFIG["study"]["seed"])
    for _ in range(25):
        days = []
        for d in weekdays(int(rng.integers(1, 40))):
            slack = float(rng.normal(1.0, 2.0))
            delay = float(rng.normal(2.0, 4.0))
            days.append(_plan_b_day(d, 4.0, 4.0 + slack, delay + 20.0) if slack < 0
                        else _made(d, 4.0, 4.0 + slack, delay))  # fmt: skip
        ans = trip_answer(factories.trip_question(my_change_min=4), IC1_IT, days, VOCAB, CHANGE)
        assert ans.decision == decide(ans.p_miss, decision_sets(CHANGE))
        assert verify_trip_answer(ans, VOCAB, CHANGE) == []


def test_change_rule_direct_trip_is_judged_on_cancellations():
    legs = [IC1]
    it = Itinerary(key=itinerary_key(legs), legs=legs, planned_arrival="08:28", n_days=3)
    q = factories.trip_question(origin="Bern", change_at=None)
    days = [
        DayReplay(operating_day=MON, status="made", caught=IC1, arrival_delay_min=1.0),
        DayReplay(operating_day=TUE, status="missed_no_plan_b", cancelled=True),
        DayReplay(operating_day=WED, status="made", caught=IC1, arrival_delay_min=6.0),
    ]
    ans = trip_answer(q, it, days, VOCAB, CHANGE)
    assert ans.p_miss is None  # no change; the decision uses the cancelled share 1/3
    assert ans.decision == decide(1 / 3, decision_sets(CHANGE)) == "risky"
    assert ans.explanations[0].sentence == "The IC1 was cancelled on 1 of 3 weekdays."
    assert verify_trip_answer(ans, VOCAB, CHANGE) == []
    ran = trip_answer(q, it, [days[0], days[2]], VOCAB, CHANGE)
    assert ran.decision == "safe"
    assert ran.explanations[0].sentence == "The IC1 ran on all 2 weekdays."
    arrival_rule = trip_answer(q, it, [days[0], days[2]], VOCAB, CONFIG)
    assert all(e.summarizer != "leg_cancelled" for e in arrival_rule.explanations)


def test_verdict_rule_from_config():
    assert verdict_rule(CHANGE) == "change" and verdict_rule(CONFIG) == "arrival"
    assert verdict_rule(STUDY) == STUDY["exact_trip"]["verdict"] == "change"  # D-036
    assert verdict_rule({}) == "change"
    with pytest.raises(ValueError, match="exact_trip.verdict"):
        verdict_rule({"exact_trip": {"verdict": "both"}})


def test_methods_documents_the_journey_planner():
    text = (ROOT / "docs" / "methods.md").read_text(encoding="utf-8")
    assert "Exact trip as a journey planner (D-036)" in text
    assert "decide(p_miss)" in text and "min_days" in text


# ---------------------------------------------------------------------------- grace (UC-095)


def test_the_app_judges_with_the_grace_words():
    """D-038: study.yaml names the grace words; without the key the pre-registered ones."""
    assert slack_words(STUDY) == GRACE_SLACK and slack_words({}) == OFFICIAL_SLACK
    assert grace_of(VOCAB.summarizers[GRACE_SLACK]["missed"]) == (1.0, 3.0)
    assert grace_of(VOCAB.summarizers[OFFICIAL_SLACK]["missed"]) == (0.0, 0.5)


def test_grace_memberships_sentences_and_faithfulness():
    """Required 6 min: slack -0.6 (not missed), -2 (half), -3.5 (missed), a cancelled
    connecting train (missed); 16 days with 4 min to spare."""
    days = [_made(d, 6.0, 10.0, 0.0, IR16) for d in weekdays(20)]
    days[2] = _plan_b_day(days[2].operating_day, 6.0, 5.4, 4.0)  # -0.6
    days[5] = _plan_b_day(days[5].operating_day, 6.0, 4.0, 4.0)  # -2
    days[9] = _plan_b_day(days[9].operating_day, 6.0, 2.5, 12.0)  # -3.5
    days[12] = DayReplay(operating_day=days[12].operating_day, status="missed_no_plan_b",
                         cancelled=True, required_min=6.0)  # fmt: skip
    q = factories.trip_question()
    grace = trip_answer(q, IR16_IT, days, VOCAB, GRACE)
    official = trip_answer(q, IR16_IT, days, VOCAB, CHANGE)
    assert grace.p_miss == pytest.approx((0 + 0.5 + 1 + 1) / 20)
    assert official.p_miss == pytest.approx(4 / 20)
    count = [e for e in grace.explanations if e.summarizer == f"{GRACE_SLACK}:missed"][-1]
    assert count.sentence.startswith(
        "On 3 of 20 weekdays you had less than the official 6 minutes at Bern, 2 of them by "
        "more than 1 minute, and on 1 more a train was cancelled."
    )
    assert verify_trip_answer(grace, VOCAB, GRACE) == []
    assert verify_trip_answer(grace, VOCAB, CHANGE)  # other words: p_miss and sentences differ


# ---------------------------------------------------------------------------- planned (UC-097)


def test_the_app_judges_with_the_change_rule():
    """D-045: the app's yardstick is the change membership; without the key "official"."""
    assert yardstick(STUDY) == "change" and yardstick({}) == "official"
    assert YARDSTICKS == ("official", "planned", "change")
    with pytest.raises(ValueError):
        yardstick({"exact_trip": {"yardstick": "fastest"}})


def test_planned_yardstick_memberships_sentences_and_faithfulness():
    """IR16 itinerary, planned change 10 min (official 6): lost 0.5 min (kept), 1.5 min
    (0.25), 2 min (0.5), 4 min (missed although 6 >= the official 6), a real miss (4 min of
    change, slack -2 against the official: missed); 15 days with the planned 10 min."""
    plan = IR16_IT.planned_change_min
    assert plan == 10.0
    days = [_made(d, 6.0, 10.0, 0.0, IR16) for d in weekdays(20)]
    for i, actual in ((1, 9.5), (2, 8.5), (3, 8.0), (4, 6.0)):
        days[i] = _made(days[i].operating_day, 6.0, actual, 0.0, IR16)
    days[5] = _plan_b_day(days[5].operating_day, 6.0, 4.0, 12.0)
    ans = trip_answer(factories.trip_question(), IR16_IT, days, VOCAB, PLANNED)
    assert ans.p_miss == pytest.approx((0 + 0.25 + 0.5 + 1 + 1) / 20)
    official = trip_answer(factories.trip_question(), IR16_IT, days, VOCAB, GRACE)
    assert official.p_miss == pytest.approx(0.5 / 20)  # only the real miss, 2 min short
    count = [e for e in ans.explanations if e.summarizer == f"{GRACE_SLACK}:missed"][-1]
    assert count.sentence == (
        "You had at least 9 of the planned 10 minutes at Bern on 16 of 20 weekdays, and 3 or "
        "more minutes less on 2. If you miss the IR16, the next train gets you there 12 min "
        "later."
    )
    assert verify_trip_answer(ans, VOCAB, PLANNED) == []
    assert verify_trip_answer(ans, VOCAB, GRACE)  # the other yardstick recomputes otherwise


def test_planned_quantified_sentence_is_positive():
    days = [_made(d, 6.0, 10.0, 0.0, IR16) for d in weekdays(30)]
    ans = trip_answer(factories.trip_question(), IR16_IT, days, VOCAB, PLANNED)
    first = ans.explanations[0]
    assert first.summarizer == f"{GRACE_SLACK}:kept_planned" and first.quantifier == "most"
    assert first.sentence == "On most weekdays you get the planned 10 minutes to change at Bern."
    assert ans.decision == "safe" and verify_trip_answer(ans, VOCAB, PLANNED) == []


# ---------------------------------------------------------------------------- weights (UC-100)


def test_day_weights_halve_every_half_life_and_default_to_equal():
    from urban_computing.assistant.trip_answer import day_weights, effective_days, reference_day

    cfg = {**APP, "exact_trip": {**APP["exact_trip"], "half_life_days": 28,
                                 "window": {"end": date(2026, 12, 12)}}}  # fmt: skip
    assert reference_day(cfg) == date(2026, 12, 12)
    assert reference_day(STUDY) == STUDY["data"]["period"]["end"]  # no window: period end
    w = day_weights([date(2026, 12, 12), date(2026, 11, 14), date(2026, 10, 17)], cfg)
    assert w == pytest.approx([1.0, 0.5, 0.25])
    assert list(day_weights([MON, TUE], STUDY)) == [1.0, 1.0]  # no half-life: equal
    assert effective_days(np.ones(10)) == pytest.approx(10.0)
    assert effective_days(np.array([1.0, 0.5, 0.25])) == pytest.approx(1.75**2 / 1.3125)


def test_weighted_evidence_equals_the_study_check_at_equal_weights():
    from urban_computing.assistant.trip_answer import weighted_evidence
    from urban_computing.fuzzy.evidence import evidence_interval

    rng = np.random.default_rng(1)
    mu = rng.uniform(0, 1, 25)
    q = VOCAB.quantifiers["core"]["most"]
    a = weighted_evidence(mu, np.ones(25), q, 0.95, "cr1_t")
    b = evidence_interval(mu, np.arange(25), q, 0.95, "cr1_t")
    for k in ("lo", "hi", "v_low", "n_clusters"):
        assert a[k] == pytest.approx(b[k]), k
    w = np.linspace(0.2, 1.0, 25)
    c = weighted_evidence(mu, w, q, 0.95, "cr1_t")
    assert c["n_clusters"] < 25 and (c["hi"] - c["lo"]) > (a["hi"] - a["lo"]) * 0.99


def test_weighted_evidence_does_not_depend_on_the_weights_scale():
    """All days made (zero variation: the Clopper-Pearson guard) with the same relative
    weights at two window ends: the same interval (found when the period end moved, D-041)."""
    from urban_computing.assistant.trip_answer import weighted_evidence

    q = VOCAB.quantifiers["core"]["most"]
    w = 2.0 ** (-np.arange(20) / 28.0)
    near, far = (weighted_evidence(np.ones(20), c * w, q, 0.95, "cr1_t") for c in (1.0, 0.2))
    assert near["zero_variation"] and far["zero_variation"]
    for k in ("lo", "hi", "v_low", "n_clusters"):
        assert near[k] == pytest.approx(far[k]), k


def test_recent_days_count_more_and_the_answer_stays_faithful():
    """A bad September and a good November: the weighted p_miss is below the mean."""
    cfg = {**APP, "exact_trip": {**APP["exact_trip"], "half_life_days": 28, "verdict": "change",
                                 "yardstick": "planned",
                                 "window": {"end": date(2026, 11, 27)}}}  # fmt: skip
    sept = [date(2026, 9, 14) + timedelta(days=i) for i in range(0, 5)]
    nov = [date(2026, 11, 16) + timedelta(days=i) for i in range(0, 10) if i % 7 < 5]
    days = [_made(d, 6.0, 4.0, 0.0, IR16) for d in sept] + [_made(d, 6.0, 10.0, 0.0, IR16)
                                                           for d in nov]  # fmt: skip
    q = factories.trip_question()
    weighted = trip_answer(q, IR16_IT, days, VOCAB, cfg)
    equal = trip_answer(q, IR16_IT, days, VOCAB, {**cfg, "exact_trip": {
        **cfg["exact_trip"], "half_life_days": None}})  # fmt: skip
    assert equal.p_miss == pytest.approx(5 / 13)  # Sep: 6 of the planned 10 min = lost
    assert weighted.p_miss < equal.p_miss / 2
    assert verify_trip_answer(weighted, VOCAB, cfg) == []
    flat = {**cfg, "exact_trip": {**cfg["exact_trip"], "half_life_days": None}}
    assert verify_trip_answer(weighted, VOCAB, flat)  # other weights recompute otherwise


# ---------------------------------------------------------------------------- change rule (D-045)

IR35_12 = Leg(line="IR35", train_no="2361", from_stop="Bern", to_stop="Zürich HB",
              planned_dep="07:41", planned_arr="09:06")  # fmt: skip
IC8_6 = Leg(line="IC8", train_no="808", from_stop="Bern", to_stop="Zürich HB",
            planned_dep="07:35", planned_arr="08:31")  # fmt: skip


def _change_days(changes: list[float], required: float, leg: Leg) -> list[DayReplay]:
    """One weekday per real change time: made if c >= the official minimum, else a miss
    with plan B (arriving 12 min late)."""
    return [
        _made(d, required, c, 0.0, leg) if c >= required else _plan_b_day(d, required, c, 12.0)
        for d, c in zip(weekdays(len(changes)), changes, strict=True)
    ]


def test_change_rule_is_the_app_setting_and_p_miss_is_the_mean_membership():
    """D-045, Bern with 12 min planned and the official 6: the official rule c < T with a
    soft edge of 1 min. c >= 7 -> 0, 6 (exactly the official minimum) -> 0.5, 5.5 -> 0.75,
    c <= 5 -> 1; the planned 12 min plays no part. Equal weights: p_miss = the mean of
    `Vocabulary.change_missed` over the counted days."""
    assert yardstick(STUDY) == "change"
    it = _itinerary(IR35_12)
    assert (it.planned_change_min, it.required_min) == (12.0, 6.0)
    changes = [12.0, 11.0, 10.0, 8.0, 6.0, 5.0, 4.0, 3.0, 13.0, 12.0, 6.5, 12.0]
    expected = [0, 0, 0, 0, 0.5, 1, 1, 1, 0, 0, 0.25, 0]
    mu = VOCAB.change_missed(np.array(changes), 6.0)
    assert mu == pytest.approx(expected)
    ans = trip_answer(factories.trip_question(), it, _change_days(changes, 6.0, IR35_12), VOCAB,
                      CHANGE_RULE)  # fmt: skip
    assert ans.p_miss == pytest.approx(float(np.mean(mu))) == pytest.approx(3.75 / 12)
    assert ans.decision == decide(ans.p_miss, decision_sets(CHANGE_RULE))
    assert verify_trip_answer(ans, VOCAB, CHANGE_RULE) == []
    count = [e for e in ans.explanations if e.summarizer == "change_missed:missed"]
    assert count[-1].sentence == (
        "At Bern (planned 12 min, official minimum 6 min) you had 7 or more minutes on 7 of 12 "
        "weekdays, at least the official 6 minutes on 9, and 5 minutes or less on 3. If you "
        "miss the IR35, the next train gets you there up to 12 min later."
    )
    # the other yardsticks recompute other numbers: the stated answer is not theirs
    assert verify_trip_answer(ans, VOCAB, PLANNED) and verify_trip_answer(ans, VOCAB, GRACE)


def test_change_rule_ignores_the_planned_time():
    """The same real change times with 6 or 12 min planned (official 6 both) give the same
    p_miss: the planned time is not part of "missed"; the crisp rule is the cut mu > 0.5."""
    changes = [6.5, 5.5, 5.0, 4.0, 3.0, 2.5, 6.0, 7.0, 8.0, 9.0]
    mu = VOCAB.change_missed(np.array(changes), 6.0)
    assert mu == pytest.approx([0.25, 0.75, 1, 1, 1, 1, 0.5, 0, 0, 0])
    assert ((mu > 0.5) == (np.array(changes) < 6.0)).all()
    q = factories.trip_question()
    same = trip_answer(q, _itinerary(IC8_6), _change_days(changes, 6.0, IC8_6), VOCAB,
                       CHANGE_RULE)  # fmt: skip
    longer = trip_answer(q, _itinerary(IR35_12), _change_days(changes, 6.0, IR35_12), VOCAB,
                         CHANGE_RULE)  # fmt: skip
    assert same.p_miss == pytest.approx(longer.p_miss) == pytest.approx(5.5 / 10)
    assert verify_trip_answer(same, VOCAB, CHANGE_RULE) == []
    count = [e for e in same.explanations if e.summarizer == "change_missed:missed"]
    assert count[-1].sentence.startswith(
        "At Bern (planned 6 min = official minimum) you had 7 or more minutes on 3 of 10 "
        "weekdays, at least the official 6 minutes on 5, and 5 minutes or less on 4."
    )


def test_change_rule_headline_sentence_is_faithful():
    """30 days with the planned 10 minutes: 'most' on 1 - p_miss, truth 1, evidence passes;
    the sentence names both anchors."""
    days = [_made(d, 6.0, 10.0, 0.0, IR16) for d in weekdays(30)]
    ans = trip_answer(factories.trip_question(), IR16_IT, days, VOCAB, CHANGE_RULE)
    first = ans.explanations[0]
    assert first.summarizer == "change_missed:enough_time" and first.quantifier == "most"
    assert first.sentence == (
        "On most weekdays you have enough time to change at Bern (planned 10 min, official "
        "minimum 6 min)."
    )
    assert first.truth == pytest.approx(1.0) and first.evidence is not None
    assert ans.decision == "safe" and verify_trip_answer(ans, VOCAB, CHANGE_RULE) == []
