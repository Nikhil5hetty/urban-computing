"""UC-091 (D-036): the "Exact trip" view of the Streamlit app as a journey planner.

AppTest runs app/main.py with `?view=trip&from=…&to=…&date=…&time=…` on the exact-trip
scenario of `tests/factories.exact_trip_scenario()` (AppData monkeypatched into
`app.data.load`). The planner backend (UC-090, `assistant/planner.py`) is a soft dependency:
`planner.search / list_view_model / detail_view_model` are replaced with `monkeypatch` by
stand-ins that return the sample view models of `tests/planner_samples.py` (real October
2026 values), so these tests do not depend on the backend's bodies (AGENTS.md §5.2) and stay
valid once it merges. The view computes no number; it lays out what the view models hold.
"""

from __future__ import annotations

import re
import sys
from datetime import date, datetime, time, timedelta
from html import escape, unescape
from pathlib import Path

import pandas as pd
import pytest
import yaml

from tests import factories as f
from tests import planner_samples as samples

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
st = pytest.importorskip("streamlit")

import app.data as app_data  # noqa: E402
from app import trip_view as tv  # noqa: E402
from urban_computing.assistant import planner  # noqa: E402
from urban_computing.assistant.transfer import with_official  # noqa: E402
from urban_computing.assistant.trip_contract import Itinerary, Leg, itinerary_key  # noqa: E402
from urban_computing.fuzzy.vocabulary import load_vocabulary  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app" / "main.py"
TRAVEL = date.today() + timedelta(days=7)  # always today or later
BASE = {"view": "trip", "from": "Bumpliz Nord", "to": "Zürich HB",
        "date": TRAVEL.isoformat(), "time": "07:15"}  # fmt: skip
CARDS = samples.list_vm()["cards"]


# ------------------------------------------------------------------ planner stand-ins


def _check(card: dict) -> planner.ConnectionCheck:
    """A ConnectionCheck whose itinerary key is the sample card's key."""
    stops = ["Bern Bümpliz Nord", "Bern", "Zürich HB"]
    legs = []
    for i, part in enumerate(card["key"].split(" | ")):
        m = re.fullmatch(r"(\w+)#(\d+) (\d\d:\d\d)>(\d\d:\d\d)", part)
        legs.append(Leg(line=m[1], train_no=m[2], from_stop=stops[i], to_stop=stops[i + 1],
                        planned_dep=m[3], planned_arr=m[4]))  # fmt: skip
    gap = (
        (int(legs[1].planned_dep[:2]) - int(legs[0].planned_arr[:2])) * 60
        + int(legs[1].planned_dep[3:])
        - int(legs[0].planned_arr[3:])
    )
    it = Itinerary(key=itinerary_key(legs), legs=legs, change_at="Bern",
                   planned_change_min=float(gap), required_min=6.0, offered=True,
                   planned_arrival=legs[1].planned_arr, n_days=20)  # fmt: skip
    return planner.ConnectionCheck(itinerary=it, day_type="weekday", change_days=20,
                                   change_made=20, change_missed=0)  # fmt: skip


class Fakes:
    """Stand-ins for planner.search / list_view_model / detail_view_model; records calls."""

    def __init__(self, cards: list[dict] | None = None, empty_note: str | None = None):
        self.cards = CARDS if cards is None else cards
        self.empty_note = empty_note
        self.calls: dict[str, list] = {}

    def _log(self, fn: str, **kw) -> None:
        self.calls.setdefault(fn, []).append(kw)

    def search(self, query, arrivals, connections, vocab, config, hub_trips=None, tracks=None):
        self._log("search", query=query, connections=connections, vocab=vocab, config=config,
                  hub_trips=hub_trips, tracks=tracks)  # fmt: skip
        if query.origin == "Nowhere":
            raise ValueError("no stop matches 'Nowhere'")
        return [_check(c) for c in self.cards]

    def list_view_model(self, query, checks):
        self._log("list_view_model", query=query, checks=checks)
        vm = samples.list_vm()
        vm["cards"] = list(self.cards)
        vm["empty_note"] = self.empty_note
        return vm

    def detail_view_model(self, query, check):
        self._log("detail_view_model", query=query, check=check)
        return samples.detail_vm()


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


def _patch(monkeypatch, fk: Fakes) -> Fakes:
    for name in ("search", "list_view_model", "detail_view_model"):
        monkeypatch.setattr(planner, name, getattr(fk, name))
    return fk


@pytest.fixture
def fakes(monkeypatch):
    st.cache_resource.clear()
    yield _patch(monkeypatch, Fakes())
    st.cache_resource.clear()


def _app(monkeypatch, data: app_data.AppData, **params):
    monkeypatch.setattr(app_data, "load", lambda sample, root=ROOT: data)
    monkeypatch.setattr(sys, "argv", [str(APP)])
    at = AppTest.from_file(str(APP), default_timeout=120)
    for key, value in {**BASE, **params}.items():
        if value is not None:
            at.query_params[key] = value
    return at


def _run(monkeypatch, data: app_data.AppData, **params):
    at = _app(monkeypatch, data, **params)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _ok(at):
    assert not at.exception, [e.value for e in at.exception]
    return at


def _md(at) -> str:
    return "\n".join(m.value for m in at.markdown)


def _qp(at) -> dict:
    return {k: at.query_params[k] for k in at.query_params}


def _first(value):
    return value[0] if isinstance(value, list) else value


# ------------------------------------------------------------------ screen 1: search + list


def test_list_shows_three_cards_with_chips_and_verdicts(monkeypatch, fakes):
    data = _app_data()
    at = _run(monkeypatch, data)
    assert at.radio[0].value == "trip"
    md = _md(at)
    assert tv.TITLE in md and "Is my connection reliable?" not in [t.value for t in at.title]
    # the search went to the planner with the query parameters and the app's tables
    call = fakes.calls["search"][0]
    q = call["query"]
    assert (q.origin, q.destination, q.travel_date, q.depart_after, q.max_results) == (
        "Bumpliz Nord",
        "Zürich HB",
        TRAVEL,
        "07:15",
        data.config["exact_trip"]["max_results"],
    )
    assert "t_pair" in call["connections"] and call["vocab"] is data.vocab
    assert call["hub_trips"] is data.hub_trips and call["tracks"] is data.hub_tracks
    # header, day note, three cards, footer
    vm = samples.list_vm()
    assert vm["header"] in md and vm["day_note"] in md
    cards = [m.value for m in at.markdown if 'class="tp tp-conn"' in m.value]
    assert len(cards) == 3
    assert "07:19" in cards[0] and "08:54" in cards[0] and "1 h 35 · 1 change" in cards[0]
    assert '<span class="tp-chip tp-chip-regional" title="regional train">S52</span>' in cards[0]
    assert '<span class="tp-chip tp-chip-long" title="long-distance train">IR16</span>' in cards[0]
    assert "Change at Bern · 10 min (official minimum 6) · planned track 13 → 12" in cards[0]
    assert ">Safe</span>" in cards[0]
    assert "planned 10 min on most weekdays" in cards[0]
    assert ">At risk</span>" in cards[2]
    assert "planned 10 min on most weekdays, sometimes too little time" in cards[2]
    assert "Strict" in cards[2] and "under it on 1 of 12 weekdays" in cards[2]  # D-045
    assert "background:#FCEBD7;color:#8A4B00" in cards[2]
    assert samples.FOOTER in md
    labels = [b.label for b in at.button]
    assert {"‹ Earlier", "Later ›", "Search", "⇄ Swap"} <= set(labels)
    assert [b.label for b in at.button if b.key.startswith("trip_pick_")] == [
        "Check 07:19 → 08:54", "Check 07:19 → 09:06", "Check 07:46 → 08:58"]  # fmt: skip
    assert not at.sidebar.text_input and not at.sidebar.selectbox  # the form is in the main area
    assert not at.text_input  # UC-096: From / To are dropdowns with suggestions


def test_search_card_widgets_swap_and_search(monkeypatch, fakes):
    at = _run(monkeypatch, _app_data())
    # UC-096: the link's "Bumpliz Nord" is shown as the station it resolves to
    assert at.selectbox(key="trip_from").value == "Bern Bümpliz Nord"
    assert at.selectbox(key="trip_to").value == "Zürich HB"
    assert "Bern Bümpliz Nord (Bern Bumpliz Nord)" in at.selectbox(key="trip_from").options
    assert at.date_input(key="trip_date").value == TRAVEL
    assert at.time_input(key="trip_time").value == time(7, 15)
    assert any("verdict from past runs of the same trains" in c.value for c in at.caption)
    _ok(at.button(key="trip_swap").click().run())
    assert at.selectbox(key="trip_from").value == "Zürich HB"
    assert at.selectbox(key="trip_to").value == "Bern Bümpliz Nord"
    assert len(fakes.calls["search"]) == 1  # swapping alone does not search
    at.time_input(key="trip_time").set_value(time(8, 30))
    _ok(at.button(key="trip_go").click().run())
    p = _qp(at)
    assert (p["from"], p["to"], p["time"], p["date"], p["view"]) == (
        "Zürich HB",
        "Bern Bümpliz Nord",
        "08:30",
        TRAVEL.isoformat(),
        "trip",
    )
    q = fakes.calls["search"][-1]["query"]
    assert (q.origin, q.destination, q.depart_after) == ("Zürich HB", "Bern Bümpliz Nord", "08:30")


def test_without_a_search_only_the_search_card(monkeypatch, fakes):
    at = _run(monkeypatch, _app_data(), **{"from": None, "to": None, "date": None, "time": None})
    assert at.selectbox(key="trip_from").value is None and "search" not in fakes.calls
    assert at.date_input(key="trip_date").value == tv.today_ch()
    assert not [m for m in at.markdown if 'class="tp tp-conn"' in m.value]


def test_earlier_and_later_shift_by_one_hour(monkeypatch, fakes):
    at = _run(monkeypatch, _app_data())
    _ok(at.button(key="trip_later").click().run())
    assert _qp(at)["time"] == "08:15" and at.time_input(key="trip_time").value == time(8, 15)
    assert fakes.calls["search"][-1]["query"].depart_after == "08:15"
    _ok(at.button(key="trip_earlier").click().run())
    _ok(at.button(key="trip_earlier").click().run())
    assert fakes.calls["search"][-1]["query"].depart_after == "06:15"


def test_no_verdict_card_is_grey_with_its_caption(monkeypatch):
    st.cache_resource.clear()
    _patch(monkeypatch, Fakes(cards=[samples.no_verdict_card()]))
    at = _run(monkeypatch, _app_data())
    card = next(m.value for m in at.markdown if 'class="tp tp-conn"' in m.value)
    assert 'background:#ECEDEF;color:#4A4A4A">No verdict</span>' in card
    assert "only 3 Saturdays of history (minimum 10)" in card
    st.cache_resource.clear()


def test_empty_list_shows_the_empty_note(monkeypatch):
    st.cache_resource.clear()
    _patch(monkeypatch, Fakes(cards=[], empty_note="No connection from 23:30 on weekdays."))
    at = _run(monkeypatch, _app_data())
    assert "No connection from 23:30 on weekdays." in _md(at)
    assert not [b for b in at.button if b.key.startswith("trip_pick_")]
    st.cache_resource.clear()


def test_past_date_in_the_link_is_moved_to_today(monkeypatch, fakes):
    at = _run(monkeypatch, _app_data(), date="2020-01-06")
    assert fakes.calls["search"][0]["query"].travel_date == tv.today_ch()
    assert tv.PAST_DATE_NOTE in [c.value for c in at.caption]


# ------------------------------------------------------------------ screen 2: detail


def _assert_detail(at, fakes) -> None:
    md = _md(at)
    vm = samples.detail_vm()
    assert vm["title"] in md and vm["subtitle"] in md
    assert vm["verdict_headline"] in md and "tp-verdict tp-verdict-big" in md
    assert vm["verdict_note"] is None  # D-039: the rule is in the verdict-math expander
    assert vm["plan_b_line"] in md
    for t in vm["timeline"]:
        assert t["stop"] in md and t["time"] in md
    assert "Change at Bern · 10 min" in md and vm["change_box"]["text"] in md
    assert vm["track_note"] in md
    assert vm["change_time"]["title"] in md and vm["change_time"]["note"] in md
    for r in vm["change_time"]["rows"]:
        assert r["label"] in md and r["count_text"] in md
    assert "width:100.0%;background:#2E7D4F" in md and "width:0.0%;background:#A11F1F" in md
    wi = vm["what_if"]  # UC-094: how often it was next to "you'd still have"
    assert wi["title"] in md and '<table class="tp-wi">' in md
    for c in wi["columns"]:
        assert f'<th scope="col">{escape(c)}</th>' in md
    for r in wi["rows"]:
        assert f'<th scope="row">{r["label"]}</th><td class="tp-wi-n">{r["often_text"]}</td>' in md
        assert r["count_text"] in md
    assert "width:60.0%;background:#04378B" in md
    assert vm["arrival"]["text"] in md and vm["arrival"]["note"] in md
    assert vm["why"][0]["sentence"] in md
    assert "Measured share, based on 20 observations." in [c.value for c in at.caption]
    # UC-108: the answer at the change; every explanation in a closed "How we know" card
    assert f'<div class="tp-change-said">{escape(vm["verdict_headline"])}</div>' in md
    assert tv.KNOW_TITLE in md
    assert [e.label for e in at.expander] == tv.know_items(vm) == [
        "S · Each day at the change: kept or lost the planned time",
        "Q · How many days: “most”",
        "R · Which days count",
        "Verdict · from the share of lost days to safe, at risk or risky",
        vm["change_time"]["title"], vm["what_if"]["title"], vm["arrival"]["title"],
        "Why · the sentences and their evidence",
        "Day by day",
    ]  # fmt: skip
    assert not any(e.proto.expanded for e in at.expander)  # all closed
    assert "R = the 20 counted weekdays from 1 Oct – 31 Oct 2026" in md
    math_ = vm["verdict_math"]  # UC-093: share, memberships, rule and the fuzzy-words link
    assert math_["share_text"] in md and math_["note"] in md
    assert "Safe ← verdict" in md and "membership 1.00" in md
    assert "?view=words&amp;p_miss=0.0000" in md or "?view=words&p_miss=0.0000" in md
    days = at.dataframe[0].value
    assert list(days.columns) == list(tv.DAY_COLUMNS.values())
    assert days.iloc[0]["Status"] == "kept the planned time"
    assert samples.FOOTER in md
    assert at.button(key="trip_back").label == "‹ All connections"
    assert not [m for m in at.markdown if 'class="tp tp-conn"' in m.value]  # the list is gone
    check = fakes.calls["detail_view_model"][-1]["check"]
    assert check.itinerary.key == CARDS[0]["key"]


def test_picking_a_card_opens_the_detail_and_back_returns(monkeypatch, fakes):
    from app import words_view

    marks = []
    figure = words_view.figure
    monkeypatch.setattr(
        words_view,
        "figure",
        lambda panel, marker=None, marker_label=None: (
            marks.append((panel["key"], marker, marker_label))
            or figure(panel, marker, marker_label)
        ),
    )
    at = _run(monkeypatch, _app_data())
    _ok(at.button(key="trip_pick_0").click().run())
    assert _qp(at)["pick"] == CARDS[0]["key"]
    _assert_detail(at, fakes)
    assert marks == [("q_core", 1.0, "your share = 1.00"), ("d_verdict", 0.0, "your p_miss = 0.00")]
    _ok(at.button(key="trip_back").click().run())
    p = _qp(at)
    assert "pick" not in p and (p["from"], p["time"]) == ("Bumpliz Nord", "07:15")
    assert len([m for m in at.markdown if 'class="tp tp-conn"' in m.value]) == 3
    assert at.selectbox(key="trip_from").value == "Bern Bümpliz Nord"


def test_query_parameters_reopen_the_detail(monkeypatch, fakes):
    at = _run(monkeypatch, _app_data(), pick=CARDS[0]["key"])
    _assert_detail(at, fakes)
    q = fakes.calls["detail_view_model"][0]["query"]
    assert (q.origin, q.travel_date, q.depart_after) == ("Bumpliz Nord", TRAVEL, "07:15")


def test_unknown_pick_shows_the_list_with_a_note(monkeypatch, fakes):
    at = _run(monkeypatch, _app_data(), pick="S1#1 01:00>01:05")
    assert tv.PICK_GONE_NOTE in [c.value for c in at.caption]
    assert len([m for m in at.markdown if 'class="tp tp-conn"' in m.value]) == 3
    assert "detail_view_model" not in fakes.calls


def test_detail_without_verdict_shows_the_reason(monkeypatch, fakes):
    vm = samples.detail_vm()
    vm.update(verdict=None, plan_b_line=None, no_verdict_reason="only 3 Saturdays of history")
    html = tv.detail_html(vm)
    assert ">No verdict</span>" in tv.header_html(vm)
    assert '<div class="tp-change-said">only 3 Saturdays of history</div>' in tv.change_box_html(vm)
    assert "Plan B" not in html and vm["verdict_headline"] not in html


# ------------------------------------------------------------------ notes and errors


def test_backend_not_merged_shows_a_note(monkeypatch, fakes):
    def not_yet(*args, **kwargs):
        raise NotImplementedError("UC-090")

    monkeypatch.setattr(planner, "search", not_yet)
    at = _run(monkeypatch, _app_data())
    assert tv.NOT_READY_NOTE in [i.value for i in at.info]
    assert at.selectbox(key="trip_from").value == "Bern Bümpliz Nord"  # the search card stays


def test_detail_not_merged_shows_a_note(monkeypatch, fakes):
    def not_yet(*args, **kwargs):
        raise NotImplementedError("UC-090")

    monkeypatch.setattr(planner, "detail_view_model", not_yet)
    at = _run(monkeypatch, _app_data(), pick=CARDS[0]["key"])
    assert tv.NOT_READY_NOTE in [i.value for i in at.info]
    assert len([m for m in at.markdown if 'class="tp tp-conn"' in m.value]) == 3


def test_unknown_stop_shows_a_clear_message(monkeypatch, fakes):
    at = _run(monkeypatch, _app_data(), **{"from": "Nowhere"})
    assert "no stop matches 'Nowhere'" in [e.value for e in at.error]
    assert not [m for m in at.markdown if 'class="tp tp-conn"' in m.value]


def test_empty_stop_asks_for_both_stops(monkeypatch, fakes):
    at = _run(monkeypatch, _app_data(), to="")
    assert tv.ENTER_STOPS_NOTE in _md(at) and "search" not in fakes.calls


def test_without_official_transfer_times_no_search(monkeypatch, fakes):
    at = _run(monkeypatch, _app_data(official=False))
    assert "Official transfer times are not built." in [w.value for w in at.warning]
    assert tv.NO_OFFICIAL_NOTE in _md(at) and "search" not in fakes.calls


def test_without_hub_tables_the_view_says_so(monkeypatch, fakes):
    at = _run(monkeypatch, _app_data(tables=False))
    captions = [c.value for c in at.caption]
    assert tv.NO_HUB_TRIPS_NOTE in captions and tv.NO_TRACKS_NOTE in captions
    assert fakes.calls["search"][0]["hub_trips"] is None


def test_sample_mode_says_the_fixture_has_no_trip(monkeypatch):
    """--sample on the real fixture (no planner call needed): no crash, a note."""
    monkeypatch.setattr(sys, "argv", [str(APP), "--sample"])
    at = AppTest.from_file(str(APP), default_timeout=120)
    for key, value in BASE.items():
        at.query_params[key] = value
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert tv.SAMPLE_NOTE in [i.value for i in at.info]


# ------------------------------------------------------------------ pure helpers


def test_time_and_date_helpers():
    assert tv.now_rounded(datetime(2026, 12, 11, 7, 18, 59)) == time(7, 15)
    assert tv.now_rounded(datetime(2026, 12, 11, 23, 59)) == time(23, 55)
    assert tv.shift_time("07:15", 1) == "08:15" and tv.shift_time("00:30", -1) == "00:00"
    assert tv.shift_time("23:30", 1) == "23:59"
    assert tv.parse_hhmm("7:05") == time(7, 5) and tv.parse_hhmm("x") is None
    today = date(2026, 12, 11)
    assert tv.parse_date("2026-12-24", today) == (date(2026, 12, 24), False)
    assert tv.parse_date("2026-12-01", today) == (today, True)
    assert tv.parse_date("bad", today) == (today, False)


def test_chips_escape_and_label():
    assert "tp-chip-long" in tv.line_chip({"label": "IC1", "kind": "long"})
    assert "tp-chip-regional" in tv.line_chip({"label": "S5", "kind": "regional"})
    assert "&lt;b&gt;" in tv.line_chip({"label": "<b>", "kind": "regional"})
    for word, label in (("safe", "Safe"), ("at_risk", "At risk"), ("risky", "Risky")):
        bg, fg = tv.VERDICT_STYLE[word]
        chip = tv.verdict_chip({"word": word, "label": label, "color": "x"})
        assert f'background:{bg};color:{fg}">{label}</span>' in chip
    assert ">No verdict</span>" in tv.verdict_chip(None)


def _visible_numbers(html: str) -> list[str]:
    text = unescape(re.sub(r"<[^>]+>", " ", html))  # &#x27; is an apostrophe, not 27
    return re.findall(r"\d+(?:[.,]\d+)?", text)


def test_the_view_shows_only_numbers_of_the_view_model():
    """Faithfulness: every number visible in a card / the detail is in the view model."""
    for card in [*CARDS, samples.no_verdict_card()]:
        source = " ".join(str(v) for v in card.values()) + " ".join(
            g["label"] for g in card["lines"]
        )
        for n in _visible_numbers(tv.card_html(card)):
            assert n in source, (n, card["key"])
    vm = samples.detail_vm()
    source = repr(vm)
    for n in _visible_numbers(tv.detail_html(vm)):
        assert n in source, n


def test_direct_trip_detail_has_the_headline_in_the_header():
    vm = samples.detail_vm()
    vm.update(change_time=None, what_if=None, arrival=None, change_box=None,
              verdict_headline="No change on this trip. The RE ran on 11 weekdays.")  # fmt: skip
    vm["timeline"] = [vm["timeline"][0], vm["timeline"][-1]]
    html = tv.detail_html(vm)
    assert "tp-change" not in html
    assert f'<div class="tp-planb">{vm["verdict_headline"]}</div>' in tv.header_html(vm)


def test_change_sits_on_the_time_line_in_proportion():
    """UC-108: Bern Bümpliz Nord 07:19 → Bern 07:26, change, 07:36 → Zürich HB 08:54: the
    change comes early (about 7 % and 18 % of the trip), not in the middle."""
    f1, f2 = tv.leg_fractions("07:19", "07:26", "07:36", "08:54")
    assert (round(f1, 3), round(f2, 3)) == (round(7 / 95, 3), round(17 / 95, 3))
    assert tv.leg_fractions("23:40", "23:55", "00:05", "00:40") == (0.25, 25 / 60)  # midnight
    assert tv.leg_fractions("07:00", "07:00", "07:00", "07:00") == (0.5, 0.5)
    html = tv.card_html(CARDS[0])
    mid = 100 * (7 + 17) / 2 / 95
    assert f'class="tp-xdot" style="left:{mid:.1f}%"' in html
    assert f'class="tp-leg" style="left:0;width:{100 * 7 / 95:.1f}%"' in html
    assert f'class="tp-xname" style="left:{mid:.1f}%">Bern</span>' in html
    direct = {**CARDS[0], "change_text": None, "change_arr": None, "change_dep": None}
    assert "tp-split" not in tv.card_html(direct) and "tp-xdot" not in tv.card_html(direct)


def _luminance(hex_color: str) -> float:
    rgb = [int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(fg: str, bg: str) -> float:
    hi, lo = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_text_colours_have_at_least_4_5_to_1_contrast():
    pal = tv.PALETTE
    pairs = [(fg, bg) for bg, fg in tv.VERDICT_STYLE.values()]
    pairs += [(pal[t], pal[b]) for t in ("text", "text2", "text3", "accent")
              for b in ("ground", "card", "change")]  # fmt: skip
    pairs += [("#FFFFFF", pal["text"]), ("#FFFFFF", pal["accent"])]  # long chip, Search
    low = [(fg, bg, round(_contrast(fg, bg), 2)) for fg, bg in pairs if _contrast(fg, bg) < 4.5]
    assert not low, low
    # bars (non-text graphics) at least 3:1 against the card
    for color in [*tv.TONE_COLOR.values(), tv.WHAT_IF_COLOR]:
        assert _contrast(color, pal["card"]) >= 3.0


def test_css_is_responsive_and_unbranded():
    css = tv.CSS
    assert "@media (max-width: 700px)" in css
    assert "grid-template-columns: minmax(0, 1fr); }" in css.split("@media")[1]
    assert "min-height: 44px" in css
    text = (css + tv.TITLE + tv.INTRO + tv.search_caption(["Zürich HB", "Bern", "Olten"])).lower()
    assert "sbb" not in text and "#eb0000" not in text  # no operator name or red (§4.8)
    assert tv.search_caption(["Zürich HB", "Bern", "Olten"]).endswith(
        "Direct or one change at Zürich HB, Bern or Olten; rail only; planned tracks."
    )


def test_find_check_by_key_or_position():
    checks = [_check(c) for c in CARDS]
    assert tv.find_check(checks, CARDS, CARDS[2]["key"]) is checks[2]
    assert tv.find_check(["a", "b", "c"], CARDS, CARDS[1]["key"]) == "b"
    assert tv.find_check(checks, CARDS, "missing") is None


def test_explanation_blocks_and_day_table():
    count = {"sentence": "s", "truth": None, "n_text": "based on 5 observations"}
    assert tv.explanation_blocks(count) == [
        ("markdown", "s"), ("caption", "Measured share, based on 5 observations.")]  # fmt: skip
    ev = {"sentence": "s", "truth": "0.80", "bar_html": "<b/>", "n_text": "n",
          "evidence_caption": "based on 5 observations, holds over 95 % range 60–90 %"}  # fmt: skip
    assert tv.explanation_blocks(ev)[1:] == [
        ("html", "<b/>"), ("caption", "truth 0.80"),
        ("caption", "based on 5 observations, holds over 95 % range 60–90 %")]  # fmt: skip
    plain = {"sentence": "s", "truth": "0.70", "bar_html": "<b/>", "coverage": "0.40",
             "n_text": "based on 9 observations", "evidence_caption": None}  # fmt: skip
    assert tv.explanation_blocks(plain)[-1] == (
        "caption", "based on 9 observations, coverage 0.40")  # fmt: skip
    table = tv.day_table(samples.detail_vm()["days"])
    assert list(table.columns) == list(tv.DAY_COLUMNS.values()) and len(table) == 1


# ------------------------------------------------------------------ data


def test_multi_stop_check():
    sc = f.exact_trip_scenario()
    assert tv.has_multi_stop_runs(sc["arrivals"])
    hubs_only = sc["arrivals"][sc["arrivals"]["stop_name"] == "Bern"]
    assert not tv.has_multi_stop_runs(hubs_only)
    assert not tv.has_multi_stop_runs(sc["arrivals"].iloc[0:0])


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


# ------------------------------------------------------------------ UC-096: stop suggestions


def test_stop_names_and_values_for_the_dropdowns():
    data = _app_data()
    names = tv.stop_names(data.arrivals)
    assert names == sorted(set(data.arrivals["stop_name"])) and "Zürich HB" in names
    assert tv.stop_value("  ", names, data.arrivals) is None
    assert tv.stop_value("Zürich HB", names, data.arrivals) == "Zürich HB"
    assert tv.stop_value("zurich hb", names, data.arrivals) == "Zürich HB"  # accents folded
    assert tv.stop_value("Bumpliz Nord", names, data.arrivals) == "Bern Bümpliz Nord"
    assert tv.stop_value("Atlantis", names, data.arrivals) == "Atlantis"  # kept as typed
    assert tv.stop_names(data.arrivals.iloc[0:0]) == []


def test_from_and_to_suggest_stations_and_accept_typed_names(monkeypatch, fakes):
    """Type-to-filter dropdowns over every station; a name outside the list can be typed and
    confirmed with Enter (accept_new_options; AppTest cannot hold such a value, so the
    browser check is in the UC-096 ticket). Search sends the chosen station."""
    at = _run(monkeypatch, _app_data())
    for key in ("trip_from", "trip_to"):
        box = at.selectbox(key=key)
        names = tv.stop_names(_app_data().arrivals)
        assert box.options == [tv.stop_label(n) for n in names]  # AppTest lists the labels
        assert box.proto.accept_new_options and box.placeholder.startswith("Type a station")
    other = next(n for n in tv.stop_names(_app_data().arrivals) if n not in ("Zürich HB",))
    _ok(at.selectbox(key="trip_to").set_value(other).run())
    _ok(at.button(key="trip_go").click().run())
    assert _qp(at)["to"] == other
    assert fakes.calls["search"][-1]["query"].destination == other


def test_labels_carry_the_plain_spelling_for_typing_without_accents():
    assert tv.stop_label("Zürich HB") == "Zürich HB (Zurich HB)"
    assert tv.stop_label("Bern Bümpliz Nord") == "Bern Bümpliz Nord (Bern Bumpliz Nord)"
    assert tv.stop_label("Genève") == "Genève (Geneve)"
    assert tv.stop_label("Olten") == "Olten"  # nothing to add
