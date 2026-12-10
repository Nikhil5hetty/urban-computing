"""UC-060 / UC-076 / UC-078: smoke test of the Streamlit app on the synthetic fixture.

Runs app/main.py with `--sample` through Streamlit's AppTest (no browser, no network) and
checks the answer view's transfer-rule label, the H1.1 note and the evidence captions
("based on n observations, holds over 95 % range lo–hi %", without coverage; bounds
below 1 % with one decimal, UC-083), and the
chatbot view's Batch G label (D-034).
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
# A bound is "0" if exactly 0, one decimal below 1 %, an integer otherwise (UC-083): "0–14 %",
# "0.7–0.9 %", "3–9 %".
BOUND = r"(?:0|0\.\d|[1-9]\d*)"
CAPTION = re.compile(rf"^based on \d+ observations, holds over 95 % range {BOUND}–{BOUND} %$")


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
    # an exact 0 % lower bound shows as 0 (UC-083): "range 0–14 %" on the fixture
    assert any("range 0–" in c for c in evidence), evidence


def test_chatbot_view_shows_the_revised_label(monkeypatch):
    """D-034 (UC-080): the chatbot view shows only the Batch G answers, with their label."""
    captions = _run(monkeypatch, "chatbot")
    assert (
        "Apertus-8B, answers written with the official transfer rule and evidence-checked "
        "sentences (Batch G); checkable claims checked against the data; others marked as not "
        "checkable"
    ) in captions
    assert not any("2-min" in c for c in captions)
