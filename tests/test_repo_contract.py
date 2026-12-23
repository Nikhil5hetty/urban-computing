"""Repository contract: the hypotheses, vocabulary and study config stay valid.

These tests guard the study definition, not the science code. They run offline and need only PyYAML.
"""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_hypotheses_schema():
    hyp = yaml.safe_load((ROOT / "eval" / "hypotheses.yaml").read_text())
    assert [h["id"] for h in hyp["hypotheses"]] == ["H11", "H12", "H21", "H22"]
    for h in hyp["hypotheses"]:
        for key in ("id", "rq", "statement", "metric", "test"):
            assert key in h, f"{h.get('id')}: missing {key}"
        # Findings, not verdicts (D-048): no decision thresholds in the hypotheses.
        assert not [k for k in h if k.endswith("_if")], f"{h['id']}: decision rule present"
        assert h["rq"] == f"SRQ{h['id'][1]}"
    assert set(hyp["research_questions"]) == {"SRQ1", "SRQ2"}
    assert {i["id"] for i in hyp["invariants"]} == {f"I{n}" for n in range(1, 7)}


def test_vocabulary_trapezoids_are_ordered():
    vocab = yaml.safe_load((ROOT / "config" / "vocabulary.yaml").read_text())
    groups = list(vocab["summarizers"].values()) + list(vocab["quantifiers"].values())
    for group in groups:
        for word, abcd in group.items():
            assert len(abcd) == 4, word
            finite = [x for x in abcd if x is not None]
            assert finite == sorted(finite), f"{word}: breakpoints not ordered {abcd}"


def test_quantifiers_live_in_unit_interval():
    vocab = yaml.safe_load((ROOT / "config" / "vocabulary.yaml").read_text())
    for group in vocab["quantifiers"].values():
        for word, abcd in group.items():
            assert all(x is None or 0 <= x <= 1 for x in abcd), word


def test_study_config_loads_and_is_consistent():
    cfg = yaml.safe_load((ROOT / "config" / "study.yaml").read_text())
    assert cfg["data"]["keep_status"] == ["REAL"]
    assert cfg["crisp_baseline"]["punctual_threshold_minutes"] == 3
    assert cfg["mining"]["beta"] == 0.6
    assert len(cfg["connections"]["hubs"]) == 3


def test_agent_brief_exists_and_is_imported_by_claude_md():
    assert (ROOT / "AGENTS.md").exists()
    assert (ROOT / "CLAUDE.md").read_text().startswith("@AGENTS.md")
