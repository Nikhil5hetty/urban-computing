"""UC-109 (D-045): the change membership between the official minimum and the planned time."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from urban_computing.fuzzy.change import ChangeMissed, crisp_missed
from urban_computing.fuzzy.vocabulary import load_vocabulary, vocabulary_from_dict

ROOT = Path(__file__).resolve().parents[1]
MU = ChangeMissed()


def test_config_values():
    assert load_vocabulary(ROOT / "config" / "vocabulary.yaml").change_missed == ChangeMissed(
        full_short_min=3.0, grace_min=1.0, knee=0.5
    )


@pytest.mark.parametrize(
    "c,expected",
    [(13, 0.0), (11, 0.0), (10, 1 / 12), (8, 0.25), (6, 5 / 12), (5, 0.5), (4, 0.75),
     (3, 1.0), (0, 1.0)],
)  # fmt: skip
def test_bern_12_over_6(c, expected):
    """D-045 example: Bern S52 -> IR35, planned 12 min, official minimum 6 min."""
    assert float(MU(np.array(c), 6.0, 12.0)) == pytest.approx(expected, abs=1e-12)


def test_no_spare_equals_the_grace_word():
    grace = load_vocabulary(ROOT / "config" / "vocabulary.yaml").summarizers[
        "connection_slack_grace_minutes"
    ]["missed"]
    for t in (5.0, 6.0, 7.0):
        c = np.linspace(t - 6, t + 6, 241)
        np.testing.assert_allclose(MU(c, t, t), grace(c - t), atol=1e-12)


def test_monotone_in_change_and_continuous_in_spare():
    c = np.linspace(-2, 20, 2201)
    for b in (0.0, 0.25, 0.5, 1.0, 2.0, 6.0, 9.0):
        mu = MU(c, 6.0, 6.0 + b)
        assert np.all(np.diff(mu) <= 1e-12), b
        assert np.all((mu >= 0) & (mu <= 1))
    for b in (0.0, 1.0, 3.0):  # small steps in P move mu by small amounts
        d = np.abs(MU(c, 6.0, 6.0 + b + 1e-6) - MU(c, 6.0, 6.0 + b))
        assert d.max() < 1e-4, b


def test_buffer_loss_above_the_grace_is_never_missed():
    """Above T - g the membership is at most the knee (tight, never missed)."""
    c = np.linspace(5.0, 30.0, 501)
    assert MU(c, 6.0, 30.0).max() <= 0.5 + 1e-12
    assert float(MU(np.array(-np.inf), 6.0, 12.0)) == 1.0  # a train did not run


def test_nan_and_broadcasting():
    out = MU(np.array([np.nan, 8.0, 8.0]), np.array([6.0, np.nan, 6.0]), 12.0)
    assert np.isnan(out[0]) and np.isnan(out[1]) and out[2] == pytest.approx(0.25)


def test_crisp_rule():
    out = crisp_missed(np.array([5.99, 6.0, 7.0, -np.inf, np.nan]), 6.0)
    assert out[:4].tolist() == [1.0, 0.0, 0.0, 1.0] and np.isnan(out[4])


@pytest.mark.parametrize(
    "params", [{"full_short_minutes": 1, "grace_minutes": 1}, {"grace_minutes": 0},
               {"knee": 1.5}, {"other": 1}],
)  # fmt: skip
def test_bad_parameters_rejected(params):
    cfg = {"summarizers": {"x": {"w": [0, 1, 2, 3]}},
           "quantifiers": {"q": {"w": [0, 0.1, 0.2, 0.3]}}, "change_missed": params}  # fmt: skip
    with pytest.raises(ValueError, match="change_missed"):
        vocabulary_from_dict(cfg)


def test_default_when_section_missing():
    cfg = {
        "summarizers": {"x": {"w": [0, 1, 2, 3]}},
        "quantifiers": {"q": {"w": [0, 0.1, 0.2, 0.3]}},
    }
    assert vocabulary_from_dict(cfg).change_missed == ChangeMissed()
