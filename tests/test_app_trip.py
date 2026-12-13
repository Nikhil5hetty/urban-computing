"""UC-089 (D-035): the "Exact trip" view of the Streamlit app.

AppTest runs app/main.py with `?view=trip` on the exact-trip scenario of
`tests/factories.exact_trip_scenario()` (AppData monkeypatched into `app.data.load`). The
finder / replay (UC-087, `assistant/itinerary.py`) and the verdict / view model (UC-088,
`assistant/trip_answer.py`) are soft dependencies: they are replaced with `monkeypatch` by
hand-built stand-ins with the scenario's values, so these tests do not depend on their
bodies (AGENTS.md §5.2) and stay valid once they merge. The view itself computes no number;
it shows what the (stand-in) view model returns.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
import yaml

from tests import factories as f

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
st = pytest.importorskip("streamlit")

import app.data as app_data  # noqa: E402
from app import trip_view  # noqa: E402
from urban_computing.assistant import itinerary as itin  # noqa: E402
from urban_computing.assistant import trip_answer as ta  # noqa: E402
from urban_computing.assistant.contract import Explanation, Provenance  # noqa: E402
from urban_computing.assistant.render import (  # noqa: E402
    DECISION_COLOR,
    DECISION_LABEL,
    truth_badge,
    truth_bar_html,
)
from urban_computing.assistant.transfer import with_official  # noqa: E402
from urban_computing.assistant.trip_contract import (  # noqa: E402
    DayReplay,
    Itinerary,
    Leg,
    PlanB,
    TrackInfo,
    TripAnswer,
    itinerary_key,
)
from urban_computing.fuzzy.vocabulary import load_vocabulary  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app" / "main.py"
BASE = {"view": "trip", "from": "Bumpliz Nord", "to": "Zürich HB", "change": "Bern",
        "day": "weekday", "dep_from": "07:00", "dep_to": "08:00"}  # fmt: skip
PLAN_B = "If you miss the IC1, the IR16 leaves 5 min later, arrives 08:54, +26 min."
TRACKS = "Planned track: arrive on 4, depart from 7 (planned; the actual platform may differ)."
EVIDENCE = "holds over 95 % range 60–90 %"
SKIPPED = "2 days skipped: 1 not planned by the timetable, 1 with another timetable."


# ------------------------------------------------------------------ scenario stand-ins

S52 = Leg(line="S52", train_no="15201", from_stop="Bern Bümpliz Nord", to_stop="Bern",
          planned_dep="07:20", planned_arr="07:29")  # fmt: skip
IC1 = Leg(line="IC1", train_no="701", from_stop="Bern", to_stop="Zürich HB",
          planned_dep="07:34", planned_arr="08:28")  # fmt: skip
IR16 = Leg(line="IR16", train_no="2001", from_stop="Bern", to_stop="Zürich HB",
           planned_dep="07:39", planned_arr="08:54")  # fmt: skip


def _itinerary(leg2: Leg, n_days: int) -> Itinerary:
    gap = float(int(leg2.planned_dep[3:]) - 29)  # minutes after 07:29, same hour
    return Itinerary(key=itinerary_key([S52, leg2]), legs=[S52, leg2], change_at="Bern",
                     planned_change_min=gap, required_min=f.TRIP_MIN_TRANSFER_BERN,
                     offered=gap >= f.TRIP_MIN_TRANSFER_BERN, planned_arrival=leg2.planned_arr,
                     n_days=n_days)  # fmt: skip


IT_IC1 = _itinerary(IC1, 6)  # planned change 5 min < 6: not offered
IT_IR16 = _itinerary(IR16, 4)  # 10 min: offered; Thu not planned, 12 Oct other timetable


def _days(it: Itinerary, required: float) -> list[DayReplay]:
    """Scenario days (factories.TRIP_DAYS, weekdays) as UC-087 would replay them."""
    out = []
    for day in f.TRIP_DAYS:
        if day.weekday() >= 5:
            continue
        feeder = f.TRIP_FEEDER_DELAY.get(day, 0.0)
        line = it.legs[1].line
        if line == "IR16" and day == f.TRIP_THU:
            out.append(DayReplay(operating_day=day, status="not_planned"))
            continue
        if line == "IR16" and day == f.TRIP_CHANGED:
            out.append(DayReplay(operating_day=day, status="timetable_changed"))
            continue
        actual = it.planned_change_min - feeder
        slack = actual - required
        if slack >= 0:
            delay = f.TRIP_ZH_DELAY[line].get(day, 0.0)
            out.append(DayReplay(operating_day=day, status="made", required_min=required,
                                 actual_change_min=actual, slack_min=slack, caught=it.legs[1],
                                 arrival_delay_min=delay))  # fmt: skip
        else:
            delay = 26.0 + f.TRIP_ZH_DELAY["IR16"].get(day, 0.0)
            out.append(DayReplay(operating_day=day, status="missed_plan_b", required_min=required,
                                 actual_change_min=actual, slack_min=slack, caught=IR16,
                                 arrival_delay_min=delay, plan_b_source="connections"))  # fmt: skip
    return out


class Fakes:
    """Stand-ins for the UC-087 / UC-088 functions; records the calls."""

    def __init__(self) -> None:
        self.calls: dict[str, list] = {}

    def _log(self, fn: str, **kw) -> None:
        self.calls.setdefault(fn, []).append(kw)

    def find_stop(self, name, arrivals):
        self._log("find_stop", name=name)
        names = {"bumpliz nord": "Bern Bümpliz Nord", "zürich hb": "Zürich HB"}
        if name.lower() not in names:
            raise ValueError(f"no stop matches {name!r}")
        return names[name.lower()]

    def find_itineraries(self, question, arrivals, connections, config):
        self._log("find_itineraries", question=question, connections=connections)
        return [IT_IC1, IT_IR16]

    def replay(self, itinerary, question, arrivals, connections, config, hub_trips=None):
        self._log("replay", question=question, hub_trips=hub_trips)
        return _days(itinerary, question.my_change_min or itinerary.required_min)

    def plan_b(self, itinerary, question, arrivals, connections, config, tracks=None):
        self._log("plan_b", tracks=tracks)
        if itinerary.legs[1].line != "IC1":
            return None
        return PlanB(leg=IR16, wait_min=5.0, extra_min=26.0, planned_track="6", n_days=4)

    def planned_tracks(self, itinerary, days, tracks):
        self._log("planned_tracks")
        dep = {"IC1": "7", "IR16": "6"}[itinerary.legs[1].line]
        return TrackInfo(hub="Bern", arrival_track="4", departure_track=dep, n_days=len(days))

    def trip_answer(self, question, itinerary, days, vocab, config, plan_b=None, tracks=None):
        self._log("trip_answer", question=question)
        risky = itinerary.legs[1].line == "IC1"
        why = Explanation(sentence="On most of your weekdays you arrive on time.",
                          quantifier="most", summarizer="on_time", truth=0.8, n=5)  # fmt: skip
        return TripAnswer(
            question=question, itinerary=itinerary, decision="risky" if risky else "safe",
            explanations=[why], days=days, plan_b=plan_b, tracks=tracks,
            judged_against="own" if question.my_change_min else "official",
            provenance=Provenance(period="2026-10-01..2026-10-31", config_hash="test"),
        )  # fmt: skip

    def trip_view_model(self, ans):
        self._log("trip_view_model")
        e = ans.explanations[0]
        counts = ans.status_counts()
        skipped = sum(v for k, v in counts.items() if k not in ("made", "missed_plan_b"))
        return {
            "question": "Bern Bümpliz Nord → Bern → Zürich HB, weekdays, leaving 07:00–08:00",
            "itinerary": [f"{g.line} {g.planned_dep} → {g.to_stop}" for g in ans.itinerary.legs],
            "offered_note": None if ans.itinerary.offered else "The timetable does not offer it.",
            "decision": {
                "word": ans.decision,
                "label": DECISION_LABEL[ans.decision],
                "color": DECISION_COLOR[ans.decision],
            },
            "explanations": [
                {
                    "sentence": e.sentence,
                    "truth": f"{e.truth:.2f}",
                    "truth_value": e.truth,
                    "badge": truth_badge(e.truth),
                    "bar": e.truth,
                    "bar_html": truth_bar_html(e.truth, truth_badge(e.truth)),
                    "coverage": None,
                    "n": e.n,
                    "n_text": f"based on {e.n} observations",
                    "evidence_text": None,
                    "evidence_caption": f"based on {e.n} observations, {EVIDENCE}",
                }
            ],
            "plan_b_text": PLAN_B if ans.plan_b else None,
            "tracks_text": TRACKS if ans.tracks else None,
            "days": [
                {
                    "day": d.operating_day.isoformat(),
                    "status": d.status,
                    "slack": d.slack_min,
                    "delay": d.arrival_delay_min,
                    "caught": d.caught.line if d.caught else None,
                }
                for d in ans.days
            ],
            "skipped_note": SKIPPED if skipped else None,
            "period": ans.provenance.period,
            "footer": "Data: opentransportdata.swiss (Ist-Daten, Oct 2026)",
        }


def _app_data(tables: bool = True, official: bool = True) -> app_data.AppData:
    config = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
    sc = f.exact_trip_scenario()
    data = app_data.AppData(config, load_vocabulary(ROOT / "config" / "vocabulary.yaml"),
                            sc["arrivals"], sc["connections"], sample=False)  # fmt: skip
    if official:
        data.official_connections, data.official_config = with_official(
            sc["connections"], config, sc["transfer_times"]
        )
    else:
        data.official_problem = "Official transfer times are not built."
    if tables:
        data.hub_trips, data.hub_tracks = sc["hub_trips"], sc["hub_tracks"]
    return data


@pytest.fixture
def fakes(monkeypatch):
    fk = Fakes()
    for name in ("find_stop", "find_itineraries", "replay", "plan_b", "planned_tracks"):
        monkeypatch.setattr(itin, name, getattr(fk, name))
    for name in ("trip_answer", "trip_view_model"):
        monkeypatch.setattr(ta, name, getattr(fk, name))
    st.cache_resource.clear()
    yield fk
    st.cache_resource.clear()


def _run(monkeypatch, data: app_data.AppData, **params):
    monkeypatch.setattr(app_data, "load", lambda sample, root=ROOT: data)
    monkeypatch.setattr(sys, "argv", [str(APP)])
    at = AppTest.from_file(str(APP), default_timeout=120)
    for key, value in {**BASE, **params}.items():
        at.query_params[key] = value
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _texts(at) -> dict[str, list[str]]:
    return {
        "caption": [c.value for c in at.caption],
        "markdown": [m.value for m in at.markdown],
        "warning": [w.value for w in at.warning],
        "error": [e.value for e in at.error],
        "info": [i.value for i in at.info],
        "text": [m.value for m in at.markdown] + [c.value for c in at.caption],
    }


# ------------------------------------------------------------------ AppTest


def test_ic1_with_own_change_time_is_risky_with_plan_b(monkeypatch, fakes):
    data = _app_data()
    at = _run(monkeypatch, data, my_change="4", trip=IT_IC1.key)
    t = _texts(at)
    assert at.radio[0].value == "trip" and "Exact trip" in at.radio[0].options
    # the typed name is resolved by find_stop and the resolution is shown
    assert [c["name"] for c in fakes.calls["find_stop"]] == ["Bumpliz Nord", "Zürich HB"]
    assert "From: “Bumpliz Nord” is Bern Bümpliz Nord." in t["caption"]
    q = fakes.calls["replay"][0]["question"]
    assert (q.origin, q.destination, q.change_at, q.weekday_group) == (
        "Bern Bümpliz Nord", "Zürich HB", "Bern", "weekday")  # fmt: skip
    assert (q.depart_from, q.depart_to, q.my_change_min) == ("07:00", "08:00", 4.0)
    # the official (T_pair-annotated) connections and the optional tables are passed on
    assert "t_pair" in fakes.calls["find_itineraries"][0]["connections"]
    assert fakes.calls["replay"][0]["hub_trips"] is data.hub_trips
    assert fakes.calls["plan_b"][0]["tracks"] is data.hub_tracks
    # step 1: every combination, the not-offered one flagged
    table = at.dataframe[0].value
    assert list(table["Trains"]) == ["S52 → IC1", "S52 → IR16"]
    assert table["Note"][0] == (
        "not offered by the timetable: below the official minimum of 6 min (you have 5 min)"
    )
    assert table["Note"][1] == ""
    assert at.selectbox(key="trip_pick").value == IT_IC1.key
    # step 2: verdict, Why with truth / evidence caption, plan B, planned track, days, footer
    assert any(">Risky</span>" in m for m in t["markdown"])
    assert "On most of your weekdays you arrive on time." in t["markdown"]
    assert "truth 0.80" in t["caption"]
    assert "based on 5 observations, holds over 95 % range 60–90 %" in t["caption"]
    assert f"**Plan B:** {PLAN_B}" in t["markdown"]
    assert TRACKS in t["caption"]
    assert "The timetable does not offer it." in t["warning"]
    days = at.dataframe[1].value
    assert list(days.columns) == list(trip_view.DAY_COLUMNS.values())
    assert list(days["Status"]) == ["made", "made", "missed_plan_b", "made", "made", "made"]
    assert "Data: opentransportdata.swiss (Ist-Daten, Oct 2026)" in t["caption"]
    assert not any("actual platform is" in s.lower() for s in t["text"])


def test_ir16_shows_the_skipped_days_note(monkeypatch, fakes):
    at = _run(monkeypatch, _app_data(), trip=IT_IR16.key)
    t = _texts(at)
    assert fakes.calls["replay"][0]["question"].my_change_min is None  # official minimum
    assert any(">Safe</span>" in m for m in t["markdown"])
    assert SKIPPED in t["caption"]
    assert not any(m.startswith("**Plan B:**") for m in t["markdown"])
    days = at.dataframe[1].value
    assert "not_planned" in list(days["Status"]) and "timetable_changed" in list(days["Status"])


def test_without_hub_tables_the_view_says_so_and_omits_tracks(monkeypatch, fakes):
    at = _run(monkeypatch, _app_data(tables=False), trip=IT_IC1.key)
    t = _texts(at)
    assert trip_view.NO_HUB_TRIPS_NOTE in t["caption"]
    assert trip_view.NO_TRACKS_NOTE in t["caption"]
    assert fakes.calls["replay"][0]["hub_trips"] is None
    assert fakes.calls["plan_b"][0]["tracks"] is None
    assert "planned_tracks" not in fakes.calls
    assert TRACKS not in t["caption"]
    assert any(">Risky</span>" in m for m in t["markdown"])


def test_without_official_transfer_times_no_answer(monkeypatch, fakes):
    at = _run(monkeypatch, _app_data(official=False))
    t = _texts(at)
    assert "Official transfer times are not built." in t["warning"]
    assert trip_view.NO_OFFICIAL_NOTE in t["markdown"]
    assert "find_itineraries" not in fakes.calls and not at.dataframe


def test_unknown_stop_shows_a_clear_message(monkeypatch, fakes):
    at = _run(monkeypatch, _app_data(), **{"from": "Nowhere"})
    assert "From: no stop matches 'Nowhere'" in _texts(at)["error"]
    assert "find_itineraries" not in fakes.calls


def test_invalid_window_shows_the_validation_message(monkeypatch, fakes):
    at = _run(monkeypatch, _app_data(), dep_from="09:00", dep_to="08:00")
    assert "depart_from must not be later than depart_to" in _texts(at)["error"]


def test_unmerged_finder_shows_a_note(monkeypatch, fakes):
    def not_yet(*args, **kwargs):
        raise NotImplementedError("UC-087")

    monkeypatch.setattr(itin, "find_itineraries", not_yet)
    at = _run(monkeypatch, _app_data())
    assert trip_view.NOT_READY_NOTE in _texts(at)["info"]


def test_sample_mode_says_the_fixture_has_no_trip(monkeypatch):
    """--sample on the real fixture (no UC-087 / UC-088 call needed): no crash, a note."""
    monkeypatch.setattr(sys, "argv", [str(APP), "--sample"])
    at = AppTest.from_file(str(APP), default_timeout=120)
    at.query_params["view"] = "trip"
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert trip_view.SAMPLE_NOTE in [i.value for i in at.info]


# ------------------------------------------------------------------ pure helpers and data


def test_render_helpers():
    assert trip_view.leg_text(IT_IC1) == "S52 07:20 → Bern 07:29 · IC1 07:34 → Zürich HB 08:28"
    assert trip_view.offered_flag(IT_IR16) is None
    assert trip_view.itinerary_label(IT_IC1).endswith(
        "(not offered by the timetable: below the official minimum of 6 min (you have 5 min))"
    )
    rows = trip_view.itinerary_rows([IT_IC1, IT_IR16])
    assert rows[1] == {"Trains": "S52 → IR16", "Departs": "07:20", "Change (min)": "10",
                       "Arrives": "08:54", "Days observed": 4, "Note": ""}  # fmt: skip
    direct = Itinerary(key=itinerary_key([IC1]), legs=[IC1], planned_arrival="08:28", n_days=1)
    assert trip_view.itinerary_rows([direct])[0]["Change (min)"] == "direct"
    excluded = _itinerary(IC1, 1).model_copy(update={"required_min": 999.0})
    assert trip_view.offered_flag(excluded) == (
        "not offered by the timetable: this change is excluded"
    )
    count = {"sentence": "s", "truth": None, "n_text": "based on 5 observations"}
    assert trip_view.explanation_blocks(count) == [
        ("markdown", "s"), ("caption", "Measured share, based on 5 observations.")]  # fmt: skip
    plain = {"sentence": "s", "truth": "0.70", "bar_html": "<b/>", "coverage": "0.40",
             "n_text": "based on 9 observations", "evidence_caption": None}  # fmt: skip
    assert trip_view.explanation_blocks(plain)[-1] == (
        "caption", "based on 9 observations, coverage 0.40")  # fmt: skip


def test_multi_stop_check():
    sc = f.exact_trip_scenario()
    assert trip_view.has_multi_stop_runs(sc["arrivals"])
    hubs_only = sc["arrivals"][sc["arrivals"]["stop_name"] == "Bern"]
    assert not trip_view.has_multi_stop_runs(hubs_only)
    assert not trip_view.has_multi_stop_runs(sc["arrivals"].iloc[0:0])


def test_load_trip_tables(tmp_path):
    assert app_data.load_trip_tables(tmp_path) == (None, None)
    sc = f.exact_trip_scenario()
    sc["hub_trips"].to_parquet(tmp_path / app_data.HUB_TRIPS_FILE, index=False)
    trips, tracks = app_data.load_trip_tables(tmp_path)
    assert tracks is None and len(trips) == len(sc["hub_trips"])
    sc["hub_tracks"].to_parquet(tmp_path / app_data.HUB_TRACKS_FILE, index=False)
    trips, tracks = app_data.load_trip_tables(tmp_path)
    assert list(tracks.columns) == list(sc["hub_tracks"].columns)
    assert isinstance(trips, pd.DataFrame) and trips["operating_day"].iloc[0] == date(2026, 10, 5)
