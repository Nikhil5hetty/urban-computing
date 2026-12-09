"""UC-060 / UC-076 / UC-078: smoke test of the Streamlit app on the synthetic fixture.

Runs app/main.py with `--sample` through Streamlit's AppTest (no browser, no network) and
checks the answer view's transfer-rule label, the H1.1 note and the evidence captions
("based on n observations, holds over 95 % range lo–hi %", without coverage), and the
chatbot view's 2-minute rule label.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
APP = Path(__file__).resolve().parents[1] / "app" / "main.py"
PARAMS = {"hub": "Zürich HB", "arr_line": "IC1", "time_band": "morning_peak", "day": "all",
          "margin": "8"}  # fmt: skip
CAPTION = re.compile(r"^based on \d+ observations, holds over 95 % range \d+–\d+ %$")


def _run(monkeypatch, view: str):
    monkeypatch.setattr(sys, "argv", [str(APP), "--sample"])
    at = AppTest.from_file(str(APP), default_timeout=120)
    for key, value in {**PARAMS, "view": view}.items():
        at.query_params[key] = value
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return [c.value for c in at.caption]


def test_answer_view_shows_rules_and_evidence_captions_without_coverage(monkeypatch):
    captions = _run(monkeypatch, "answer")
    assert "Transfer rule: official minimum transfer time (7 min, Swiss timetable 2026)." in (
        captions
    )
    assert "Sentences are shown only if the data backs them (H1.1 evidence check)." in captions
    evidence = [c for c in captions if "holds over" in c]
    assert evidence and all(CAPTION.match(c) for c in evidence), evidence
    assert not any("coverage" in c for c in evidence)


def test_chatbot_view_keeps_the_two_minute_rule_label(monkeypatch):
    captions = _run(monkeypatch, "chatbot")
    assert "Transfer rule: 2-min rule, as used for the language-model study." in captions
