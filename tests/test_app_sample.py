"""The synthetic data of `--sample` (app/sample.py): a grader can try both views without the
real data. The verdicts are checked on the real planner, the screens with AppTest."""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest
import yaml

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
st = pytest.importorskip("streamlit")

import app.data as app_data  # noqa: E402
from app import explore_view as xv  # noqa: E402
from app import sample  # noqa: E402
from app import trip_view as tv  # noqa: E402
from urban_computing.assistant import explore as ex  # noqa: E402
from urban_computing.assistant import planner  # noqa: E402
from urban_computing.data.schemas import ARRIVALS, CONNECTIONS, STOP_EVENTS  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app" / "main.py"
CONFIG = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
PERIOD, SEED = CONFIG["data"]["period"], CONFIG["study"]["seed"]
MONDAY = date.today() + timedelta(days=7 - date.today().weekday())


@pytest.fixture(scope="module")
def data() -> app_data.AppData:
    return app_data.load(sample=True)


def _checks(data, day: date) -> list[planner.ConnectionCheck]:
    query = planner.PlannerQuery(
        origin=sample.EXAMPLE["from"], destination=sample.EXAMPLE["to"], travel_date=day,
        depart_after=sample.EXAMPLE["time"].strftime("%H:%M"),
    )  # fmt: skip
    connections, config = app_data.app_config(data)
    return planner.search(query, data.arrivals, connections, data.vocab, config,
                          data.hub_trips, data.hub_tracks)  # fmt: skip


def test_sample_is_deterministic_synthetic_and_has_the_table_schemas(data):
    events = sample.stop_events(PERIOD, SEED)
    pd.testing.assert_frame_equal(events, sample.stop_events(PERIOD, SEED))
    assert list(events.columns) == list(STOP_EVENTS) and set(events["operator_abbr"]) == {"TEST"}
    assert set(events["stop_name"]) == {"Musterdorf", "Olten", "Beispielstadt"}
    assert list(data.arrivals.columns) == list(ARRIVALS)
    assert list(data.connections.columns) == list(CONNECTIONS)
    days = pd.to_datetime(data.arrivals["operating_day"]).dt.date
    assert (str(days.min()), str(days.max())) == (str(PERIOD["start"]), str(PERIOD["end"]))
    assert data.planned is None and data.official_problem is None


@pytest.mark.parametrize("offset", range(7))
def test_every_travel_date_has_a_safe_an_at_risk_and_a_risky_change(data, offset):
    day = MONDAY + timedelta(days=offset)
    checks = {(c.itinerary.legs[0].planned_dep, c.itinerary.legs[-1].line): c
              for c in _checks(data, day)}  # fmt: skip
    verdicts = {key: c.verdict for key, c in checks.items()}
    assert verdicts[("07:05", "IR2")] == "safe"
    assert verdicts[("08:05", "IR2")] == "at_risk"
    assert verdicts[("09:05", "IR2")] == "risky"
    assert checks[("08:05", "IR2")].strict_verdict == "safe"  # the two rules differ here
    risky = checks[("09:05", "IR2")]
    assert risky.change_days >= 10 and len(risky.cancelled_days) == 1
    assert risky.plan_b.leg.line == "S3" and risky.plan_b.leg.planned_dep == "09:34"
    assert risky.tracks.arrival_track == "4" and risky.tracks.departure_track == "10"
    assert checks[("10:05", "RE1")].no_verdict_reason == planner.DIRECT_REASON
    if day.weekday() < 5:
        assert checks[("11:05", "IR2")].no_verdict_reason.startswith("only 5 weekdays")


def test_punctuality_view_has_a_line_the_network_sentence_hides(data):
    index = ex.build_index(data.arrivals, data.config)
    assert any(key.endswith("/R5") for key in index.line_keys)
    coords = xv.load_coords(Path(data.config["data"]["service_points_dir"]))
    assert set(data.arrivals["stop_id"]) <= set(coords["stop_id"])


@pytest.fixture
def run(monkeypatch, data):
    st.cache_resource.clear()
    monkeypatch.setattr(app_data, "load", lambda sample, root=ROOT: data)
    monkeypatch.setattr(sys, "argv", [str(APP), "--sample"])

    def _run(**params):
        at = AppTest.from_file(str(APP), default_timeout=120)
        for key, value in params.items():
            at.query_params[key] = value
        return _ok(at.run())

    yield _run
    st.cache_resource.clear()


def _ok(at):
    assert not at.exception, [e.value for e in at.exception]
    return at


def _text(at) -> str:
    return " ".join(m.value for m in at.markdown)


def test_example_search_is_filled_in_and_works(run):
    at = run(view="trip")
    assert at.warning[0].value == "Synthetic sample data, not real measurements."
    assert tv.SAMPLE_NOTE in [i.value for i in at.info]
    assert at.selectbox(key="trip_from").value == sample.EXAMPLE["from"]
    assert at.selectbox(key="trip_to").value == sample.EXAMPLE["to"]
    assert at.time_input(key="trip_time").value == sample.EXAMPLE["time"]
    _ok(at.button(key="trip_go").click().run())
    text = _text(at)
    assert all(f">{word}</span>" in text for word in ("Safe", "At risk", "Risky", "No verdict"))
    assert tv.SAMPLE_FOOTER in text and "Ist-Daten" not in text
    assert tv.NO_TRACKS_NOTE not in [c.value for c in at.caption]
    pick = next(b for b in at.button if b.label == "Check 09:05 → 09:49")
    _ok(pick.click().run())
    text = _text(at)
    assert "At Olten you often have too little time to change." in text
    assert "Next train to Beispielstadt: 09:34 (S3, planned track 7)" in text


def test_a_link_overrides_the_example(run):
    at = run(view="trip", **{"from": "Beispielstadt", "to": "Musterdorf", "time": "08:00"})
    assert at.selectbox(key="trip_from").value == "Beispielstadt"
    assert tv.SAMPLE_NOTE not in [i.value for i in at.info]


def test_punctuality_and_about_pages_render_on_the_sample(run):
    at = run(view="explore", line="TEST/Zug/R5")
    assert "The network-wide sentence hides this." in _text(at)
    captions = " ".join(c.value for c in at.caption)
    assert "invented arrivals" in captions and "Measured arrivals" not in captions
    assert "runs on synthetic sample data" in _text(run(view="about"))
