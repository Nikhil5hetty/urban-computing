"""UC-093: the fuzzy-words view (membership functions of Q, S, R and the verdict words).

`panels` is checked against config/vocabulary.yaml and config/study.yaml (every word, its
breakpoints, memberships in [0, 1]); AppTest runs app/main.py with `?view=words` on the
synthetic fixture and with a `p_miss` marker.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
import yaml

from tests import factories as f

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
pytest.importorskip("matplotlib")

import app.data as app_data  # noqa: E402
from app import words_view as wv  # noqa: E402
from urban_computing.assistant.engine import decide, decision_sets  # noqa: E402
from urban_computing.fuzzy.vocabulary import load_vocabulary  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app" / "main.py"
CONFIG = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
VOCAB = load_vocabulary(ROOT / "config" / "vocabulary.yaml")
RAW = yaml.safe_load((ROOT / "config" / "vocabulary.yaml").read_text(encoding="utf-8"))


def _by_key() -> dict[str, dict]:
    return {p["key"]: p for p in wv.panels(VOCAB, CONFIG)}


def test_panels_cover_q_s_r_and_the_verdict_words_in_order():
    panels = wv.panels(VOCAB, CONFIG)
    assert [p["group"] for p in panels if not p["extra"]] == [
        "Q", "S", "S", "R", "D"
    ]  # fmt: skip
    # D-053: only the word that decides the verdict is open
    assert [p["key"] for p in panels if p["group"] == "S" and not p["extra"]] == [
        "s_delay", "s_change"
    ]  # fmt: skip
    keys = _by_key()
    assert [c["word"] for c in keys["q_core"]["curves"]] == list(RAW["quantifiers"]["core"])
    assert [c["word"] for c in keys["s_delay"]["curves"]] == list(
        RAW["summarizers"]["arrival_delay_minutes"]
    )
    assert [c["word"] for c in keys["s_slack"]["curves"]] == list(
        RAW["summarizers"]["connection_slack_minutes"]
    )
    assert [c["word"] for c in keys["r_bands"]["curves"]] == list(CONFIG["time_bands"])
    assert [c["word"] for c in keys["s_slack_grace"]["curves"]] == list(
        RAW["summarizers"]["connection_slack_grace_minutes"]
    )
    assert [c["word"] for c in keys["d_verdict"]["curves"]] == ["safe", "at_risk", "risky"]
    assert {keys["q_pincay2021"]["extra"], keys["q_extended"]["extra"]} == {True}


def test_breakpoints_and_memberships_come_from_the_vocabulary():
    keys = _by_key()
    for key, raw in (("q_core", RAW["quantifiers"]["core"]),
                     ("s_delay", RAW["summarizers"]["arrival_delay_minutes"]),
                     ("s_slack", RAW["summarizers"]["connection_slack_minutes"]),
                     ("d_verdict", RAW["decision_sets"])):  # fmt: skip
        for c in keys[key]["curves"]:
            assert c["breaks"] == raw[c["word"]], (key, c["word"])
            assert c["y"].shape == keys[key]["x"].shape
            assert np.all((c["y"] >= 0.0) & (c["y"] <= 1.0))
    few = next(c for c in keys["q_core"]["curves"] if c["word"] == "few")
    x = keys["q_core"]["x"]
    assert few["y"][np.searchsorted(x, 0.1)] == pytest.approx(1.0)
    assert few["y"][np.searchsorted(x, 0.35)] == pytest.approx(0.0, abs=1e-9)
    assert few["text"] == "fully true up to 10 %; partly 10 %–35 %"
    late = next(c for c in keys["s_delay"]["curves"] if c["word"] == "late")
    assert late["text"] == "fully true 5 min–8 min; partly 3 min–5 min and 8 min–10 min"


def test_restrictions_are_crisp_time_bands():
    bands = _by_key()["r_bands"]
    for c in bands["curves"]:
        assert set(np.unique(c["y"])) <= {0.0, 1.0}
    morning = next(c for c in bands["curves"] if c["word"] == "morning_peak")
    x = bands["x"]
    assert morning["y"][np.searchsorted(x, 7.0)] == 1.0
    assert morning["y"][np.searchsorted(x, 9.0)] == 0.0  # [start, end)
    covered = np.sum([c["y"] for c in bands["curves"]], axis=0)
    assert np.all(covered[:-1] == 1.0)  # the six bands partition the day


def test_verdict_memberships_match_decide():
    for p in (0.0, 0.05, 0.075, 1 / 12, 0.15, 0.25, 0.4):
        mus = wv.verdict_at(CONFIG, p)
        best = max(mu for _, mu in mus)
        labels = [lab for lab, mu in mus if mu >= best - 1e-12]
        word = decide(p, decision_sets(CONFIG))
        assert {"safe": "Safe", "at_risk": "At risk", "risky": "Risky"}[word] == labels[-1]


def test_parse_share_and_describe():
    assert wv.parse_share("0.083") == pytest.approx(0.083)
    assert wv.parse_share(None) is None and wv.parse_share("x") is None
    assert wv.parse_share("1.5") is None and wv.parse_share("-0.1") is None
    assert wv.word_text("about_half") == "about half" and wv.word_text("at_risk") == "at risk"


def _app_data() -> app_data.AppData:
    sc = f.exact_trip_scenario()
    return app_data.AppData(CONFIG, VOCAB, sc["arrivals"], sc["connections"], sample=False)


def _run(monkeypatch, **params):
    data = _app_data()
    monkeypatch.setattr(app_data, "load", lambda sample, root=ROOT: data)
    monkeypatch.setattr(sys, "argv", [str(APP)])
    at = AppTest.from_file(str(APP), default_timeout=120)
    for k, v in {"view": "words", **params}.items():
        at.query_params[k] = v
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_words_view_renders_q_s_r_and_verdict_sections(monkeypatch):
    at = _run(monkeypatch)
    assert at.title[0].value == "How the assistant's words work"
    headers = [h.value for h in at.header]
    assert headers == [
        "Q · Quantifiers (how many?)",
        "S · Summarizers (what is said about each train or day)",
        "R · Restrictions (which trains or days)",
        "The verdict words",
    ]
    md = " ".join(m.value for m in at.markdown)
    for word in ("few", "about half", "most", "on time", "late", "missed", "morning peak"):
        assert f"**{word}**" in md
    assert "fully true up to 10 %" in md
    assert [e.label for e in at.expander] == [
        "Other quantifier sets in the study (not used in the app)",
        "Other words for a change in the study (not used for the verdict)",
    ]
    assert not at.info  # no marker without p_miss


def test_words_view_marks_the_connections_p_miss(monkeypatch):
    at = _run(monkeypatch, p_miss="0.0833")
    assert at.info[0].value == (
        "Your connection: p_miss = 0.08 → memberships Safe 0.33, At risk 0.67, Risky 0.00."
    )
    assert not _run(monkeypatch, p_miss="oops").info  # a bad value is ignored


def test_grace_panel_is_shown_and_the_change_panel_is_the_exact_trip_word():
    """UC-095 (D-038): the grace words are shown next to the plain ones; under the
    D-045 change rule the Exact trip's word is the change membership (`s_change`): the
    official rule c < T with a soft edge of 1 min, one curve per official minimum."""
    panels = _by_key()
    grace = panels["s_slack_grace"]
    assert grace["title"] == "S · Change slack with 1 min grace"
    missed = next(c for c in grace["curves"] if c["word"] == "missed")
    assert missed["breaks"] == [None, None, -3, -1]
    assert "fully missed from 3 min short" in grace["note"]
    assert "without grace" in panels["s_slack"]["note"]
    change = panels["s_change"]
    assert change["title"] == "S · Missed at a change (used by the Exact trip)"
    assert [c["breaks"] for c in change["curves"]] == [[4, 5, 6], [5, 6, 7], [6, 7, 8]]
    x = change["x"]
    olten = change["curves"][0]["y"]  # official minimum 5
    for c, mu in ((4.0, 1.0), (4.5, 0.75), (5.0, 0.5), (5.5, 0.25), (6.0, 0.0)):
        assert float(olten[np.argmin(abs(x - c))]) == pytest.approx(mu)
    assert "c < T" in change["note"] and "planned change time is not part" in change["note"]
