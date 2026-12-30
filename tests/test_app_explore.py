"""UC-107 (D-043): the "Your view" page of the Streamlit app (`?view=explore`).

AppTest runs app/main.py on factory arrivals (two lines at two stations, see
tests/test_explore.py) with and without a `line` deep link.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

from tests import factories as f
from tests.test_explore import R9, _arrivals, _od_arrivals

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest

import pandas as pd  # noqa: E402

import app.data as app_data  # noqa: E402
from app import explore_view as xv  # noqa: E402
from urban_computing.fuzzy.vocabulary import load_vocabulary  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app" / "main.py"
CONFIG = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
VOCAB = load_vocabulary(ROOT / "config" / "vocabulary.yaml")


COORDS = pd.DataFrame(
    {"stop_id": ["8500218", "8502113"], "lon": [7.9077, 8.0510], "lat": [47.3519, 47.3913]}
)


def _run(monkeypatch, data=None, **params):
    import streamlit as st

    st.cache_resource.clear()  # app/main.py caches the loaded data across runs
    st.cache_data.clear()
    arrivals = _arrivals() if data is None else data
    data = app_data.AppData(CONFIG, VOCAB, arrivals, f.trip_connections(), sample=False)
    monkeypatch.setattr(app_data, "load", lambda sample, root=ROOT: data)
    monkeypatch.setattr(xv, "station_coords", lambda directory: COORDS)
    monkeypatch.setattr(sys, "argv", [str(APP)])
    at = AppTest.from_file(str(APP), default_timeout=120)
    for k, v in {"view": "explore", **params}.items():
        at.query_params[k] = v
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _text(at) -> str:
    return " ".join(m.value for m in at.markdown)


def test_view_is_listed_and_starts_between_two_stations(monkeypatch):
    at = _run(monkeypatch)
    assert at.radio[0].options == ["Strict vs fuzzy punctuality", "Strict vs fuzzy connection",
                                   "About"]  # UC-108: the three tabs  # fmt: skip
    assert at.title[0].value == "Strict vs fuzzy punctuality statistics"
    assert at.radio[1].value == "od"
    assert "reporting.sbb.ch/puenktlichkeit" in _text(at)  # the official figure is cited
    assert "Choose where you get on (From)" in at.info[0].value
    assert [s.label for s in at.selectbox] == ["From", "To", "Operator", "Time", "Days"]


def test_explore_mode_shows_the_network(monkeypatch):
    at = _run(monkeypatch, mode="explore")
    assert "Choose a line, a station, a time or days" in at.info[0].value
    assert "Most of the arrivals are on time." in _text(at)  # the network row
    assert len(at.get("deck_gl_json_chart")) == 1  # the map
    assert "counts 80 % as punctual" in " ".join(c.value for c in at.caption)


def test_line_deep_link_shows_the_trail_and_the_detail(monkeypatch):
    at = _run(monkeypatch, line=R9, band="midday")
    text = _text(at)
    assert at.radio[1].value == "explore"
    assert "About half of the SBB R9 arrivals are on time." in text
    assert "The network-wide sentence hides this." in text
    assert [s.value for s in at.subheader] == ["On the map: on time at each station",
                                               "From the whole network to your choice",
                                               "Strict rule vs fuzzy words",
                                               "Your choice in detail"]  # fmt: skip
    assert at.selectbox[0].value == R9 and at.selectbox[2].value == "midday"


def test_unknown_parameters_fall_back(monkeypatch):
    at = _run(monkeypatch, line="NOPE/X/Y", days="sunday")
    assert at.selectbox[0].value == xv.ALL and at.selectbox[3].value == "all"
    assert "Choose a line, a station, a time or days" in at.info[0].value


def test_a_station_alone_is_a_valid_choice(monkeypatch):
    at = _run(monkeypatch, stop="Aarau", days="weekday")
    assert at.selectbox[0].value == xv.ALL and at.selectbox[1].value == "Aarau"
    assert [o for o in at.selectbox[0].options] == ["All lines", "R9 (SBB) · 100 arrivals"]
    assert "About half of the arrivals at Aarau on weekdays are on time." in _text(at)
    at.button[0].click().run()  # Reset
    assert at.selectbox[1].value == xv.ALL and at.selectbox[3].value == "all"


def test_between_two_stations(monkeypatch):
    at = _run(monkeypatch, data=_od_arrivals(), **{"from": "Aarau", "to": "Olten"})
    text = _text(at)
    assert at.radio[1].value == "od"
    assert "Aarau → Olten" in [s.value for s in at.subheader]
    assert "Most of the trains from Aarau arrive at Olten on time." in text
    assert "gains 1.0 min" in text and "60 runs" in text
    assert at.selectbox[2].options == ["All operators", "BLS", "SBB"]
    spec = at.get("deck_gl_json_chart")[0].proto.json
    assert '"@@type": "PathLayer"' in spec and '"@@type": "ScatterplotLayer"' in spec  # UC-107
    at.selectbox[2].select("BLS").run()
    assert "20 runs" in _text(at)


def test_a_chosen_line_is_drawn_as_a_route(monkeypatch):
    at = _run(monkeypatch, data=_od_arrivals(), mode="explore", line="SBB/R/R9")
    spec = at.get("deck_gl_json_chart")[0].proto.json
    assert '"@@type": "PathLayer"' in spec and "navy line" in " ".join(m.value for m in at.markdown)


def test_hidden_views_stay_reachable_by_link(monkeypatch):
    """UC-108 (D-044): the switcher shows three tabs; ?view=words still renders, no tab lit."""
    at = _run(monkeypatch, view="words")
    assert at.radio[0].value is None
    assert at.title[0].value == "How the assistant's words work"


def test_about_page(monkeypatch):
    at = _run(monkeypatch, view="about")
    page = " ".join(m.value for m in at.markdown)
    from app import about_view

    for name, mail in about_view.TEAM:
        assert name in page and f'href="mailto:{mail}"' in page
    assert "Seminar Urban Computing" in page and "Human-IST" in page
    assert "?view=explore" in page and "?view=trip" in page and "?view=words" in page
    # true whether or not the nightly update ran: the page names the newest day it has
    newest = pd.to_datetime(_arrivals()["operating_day"]).max().date()
    assert f"The newest day in the data is {about_view._day(newest)}." in page
    assert "every night" not in page and "synthetic" not in page
    f = about_view.facts(CONFIG)
    assert f"β = {CONFIG['mining']['beta']:g}" in page
    assert f"{f['weeks']} weeks" in page and ", ".join(CONFIG["connections"]["hubs"][:-1]) in page
