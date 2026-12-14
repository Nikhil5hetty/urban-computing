"""UC-109 (D-045): "missed" for a change = the official rule c < T with a soft edge around T."""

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
        width_min=1.0
    )


@pytest.mark.parametrize(
    "c,expected",
    [(2.0, 1.0), (4.0, 1.0), (4.5, 0.75), (5.0, 0.5), (5.5, 0.25), (6.0, 0.0), (9.0, 0.0)],
)
def test_olten_values(c, expected):
    """Olten, official minimum 5 min (the demo trip IR35 -> IR26)."""
    assert float(MU(np.array(c), 5.0)) == pytest.approx(expected, abs=1e-12)


def test_crisp_rule_is_the_half_cut():
    c = np.linspace(-3.0, 15.0, 3601)
    for t in (2.0, 5.0, 7.0):
        for w in (0.5, 1.0, 2.0):
            mu = ChangeMissed(width_min=w)(c, t)
            np.testing.assert_array_equal(mu > 0.5, crisp_missed(c, t) == 1.0)


def test_symmetric_monotone_continuous():
    for w in (0.5, 1.0, 2.0):
        m = ChangeMissed(width_min=w)
        d = np.linspace(0.0, 4.0, 401)
        np.testing.assert_allclose(m(5.0 - d, 5.0) + m(5.0 + d, 5.0), 1.0, atol=1e-12)
        c = np.linspace(-2.0, 12.0, 2801)
        mu = m(c, 5.0)
        assert np.all(np.diff(mu) <= 1e-12) and np.all((mu >= 0) & (mu <= 1))
        assert np.abs(np.diff(mu)).max() <= (c[1] - c[0]) / (2 * w) + 1e-12


def test_planned_time_plays_no_part():
    c = np.linspace(0.0, 12.0, 121)
    np.testing.assert_array_equal(MU(c, 5.0, 6.0), MU(c, 5.0, 12.0))
    np.testing.assert_array_equal(MU(c, 5.0, 6.0), MU(c, 5.0))


def test_edges_cancelled_nan_and_broadcasting():
    assert (MU.fully_missed_below(5.0), MU.not_missed_from(5.0)) == (4.0, 6.0)
    assert float(MU(np.array(-np.inf), 5.0)) == 1.0  # a train did not run
    assert float(MU(np.array(np.inf), 5.0)) == 0.0
    out = MU(np.array([np.nan, 4.5, 4.5]), np.array([5.0, np.nan, 5.0]))
    assert np.isnan(out[0]) and np.isnan(out[1]) and out[2] == pytest.approx(0.75)


def test_crisp_rule():
    out = crisp_missed(np.array([4.99, 5.0, 6.0, -np.inf, np.nan]), 5.0)
    assert out[:4].tolist() == [1.0, 0.0, 0.0, 1.0] and np.isnan(out[4])


@pytest.mark.parametrize("params", [{"width_minutes": 0}, {"width_minutes": -1},
                                    {"knee": 0.5}, {"other": 1}])  # fmt: skip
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
