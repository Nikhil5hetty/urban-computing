"""I4: the app's answer for every SRQ2 change pattern equals the study's p_miss and verdict."""

from __future__ import annotations

from tests.factories import sample_context
from urban_computing.evaluation import invariants


def test_i4_passes_on_the_fixture(tmp_path):
    result = invariants.faithful_answers(sample_context(tmp_path))
    assert result.passed, result.details
    assert result.details["patterns_checked"] > 0
    assert result.details["n_failed"] == 0


def test_i4_catches_an_answer_that_differs_from_the_study(tmp_path, monkeypatch):
    original = invariants.pattern_answer

    def tampered(row, days, vocab, config):
        ans = original(row, days, vocab, config)
        p = ans.p_miss or 0.0
        return ans.model_copy(update={"p_miss": p + 0.3 if p < 0.5 else p - 0.3})

    monkeypatch.setattr(invariants, "pattern_answer", tampered)
    result = invariants.faithful_answers(sample_context(tmp_path))
    assert not result.passed
    assert result.details["n_failed"] == result.details["patterns_checked"] > 0
    assert any("p_miss" in p for p in result.details["failed"][0]["problems"])
