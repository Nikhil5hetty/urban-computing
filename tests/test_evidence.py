"""UC-075 / D-032: evidence of a summary over the CI of its fuzzy proportion."""

from pathlib import Path

import numpy as np
import pytest

from urban_computing.fuzzy.evidence import (
    cluster_sums,
    evidence_interval,
    interval_from_sums,
    lowest_truth,
    passes_evidence,
    z_value,
)
from urban_computing.fuzzy.vocabulary import load_vocabulary

ROOT = Path(__file__).resolve().parents[1]
VOCAB = load_vocabulary(ROOT / "config/vocabulary.yaml")
CORE = VOCAB.quantifiers["core"]
MOST = CORE["most"]
BETA = 0.6


def _independent(mu):
    return np.asarray(mu, dtype=float), np.arange(len(mu))


def test_z_value_and_level_checks():
    assert z_value(0.95) == pytest.approx(1.959963985, abs=1e-9)
    for bad in (0.0, 1.0, 1.5):
        with pytest.raises(ValueError):
            z_value(bad)


def test_cr1_matches_its_definition_on_a_small_example():
    mu = np.array([1.0, 0.5, 0.0, 1.0, 1.0, 0.25, 0.75])
    clusters = np.array(["a", "a", "b", "c", "c", "c", "d"])
    out = evidence_interval(mu, clusters, MOST, 0.95)
    p = mu.mean()
    groups = [mu[clusters == g] for g in "abcd"]
    ss = sum(((g - p).sum()) ** 2 for g in groups)
    se = np.sqrt(4 / 3 * ss) / mu.size
    assert out["p_hat"] == pytest.approx(p)
    assert out["n_clusters"] == 4 and out["n"] == 7
    assert out["se_cr1"] == pytest.approx(se, rel=1e-12)
    assert out["cr1_lo"] == pytest.approx(p - z_value(0.95) * se, rel=1e-12)
    assert out["lo"] == pytest.approx(max(0.0, min(out["cr1_lo"], out["wilson_lo"])))
    assert out["hi"] == pytest.approx(min(1.0, max(out["cr1_hi"], out["wilson_hi"])))


def test_wilson_uses_clusters_as_trials():
    mu, clusters = _independent([1.0] * 30 + [0.0] * 10)
    out = evidence_interval(mu, clusters, MOST, 0.95)
    z, g, p = z_value(0.95), 40, 0.75
    centre = (p + z * z / (2 * g)) / (1 + z * z / g)
    half = z * np.sqrt(p * (1 - p) / g + z * z / (4 * g * g)) / (1 + z * z / g)
    assert (out["wilson_lo"], out["wilson_hi"]) == pytest.approx((centre - half, centre + half))


def test_plateau_with_many_clusters_passes():
    mu, clusters = _independent([1.0] * 950 + [0.0] * 50)  # p̂ = 0.95, well inside "most"
    out = evidence_interval(mu, clusters, MOST, 0.95)
    assert out["v_low"] == 1.0
    assert passes_evidence(out["n_clusters"], out["v_low"], BETA)


def test_valid_point_with_ci_crossing_the_ramp_fails():
    mu, clusters = _independent([1.0] * 15 + [0.0] * 5)  # p̂ = 0.75, G = 20
    assert MOST(np.array(0.75)) >= BETA  # valid at the point
    out = evidence_interval(mu, clusters, MOST, 0.95)
    assert out["lo"] < 0.71  # the interval reaches below μ_most = β
    assert out["v_low"] < BETA
    assert not passes_evidence(out["n_clusters"], out["v_low"], BETA)


def test_fewer_than_two_clusters_fail():
    mu = np.ones(50)
    out = evidence_interval(mu, np.zeros(50, dtype=int), MOST, 0.95)
    assert out["n_clusters"] == 1
    assert np.isnan(out["se_cr1"])  # G/(G−1) undefined: Wilson alone
    assert (out["lo"], out["hi"]) == pytest.approx((out["wilson_lo"], 1.0))
    assert not passes_evidence(out["n_clusters"], 1.0, BETA)
    assert not passes_evidence(0, 1.0, BETA)


def test_equal_memberships_use_the_wilson_bound_not_a_zero_width_interval():
    mu, clusters = _independent([1.0] * 50)
    out = evidence_interval(mu, clusters, MOST, 0.95)
    assert out["se_cr1"] == 0.0 and out["cr1_lo"] == out["cr1_hi"] == 1.0
    assert out["lo"] == pytest.approx(out["wilson_lo"])
    assert out["lo"] < 1.0 and out["hi"] == 1.0


def test_duplicate_rows_inside_a_cluster_do_not_shrink_the_interval():
    base_mu = np.array([1.0] * 12 + [0.0] * 8)
    base = evidence_interval(base_mu, np.arange(20), MOST, 0.95)
    k = 5
    dup_mu = np.repeat(base_mu, k)
    in_cluster = evidence_interval(dup_mu, np.repeat(np.arange(20), k), MOST, 0.95)
    independent = evidence_interval(dup_mu, np.arange(20 * k), MOST, 0.95)
    assert (in_cluster["lo"], in_cluster["hi"]) == pytest.approx((base["lo"], base["hi"]))
    assert in_cluster["se_cr1"] == pytest.approx(base["se_cr1"])
    width = in_cluster["hi"] - in_cluster["lo"]
    assert independent["hi"] - independent["lo"] < 0.6 * width


@pytest.mark.parametrize("word", sorted(CORE))
def test_v_low_is_the_grid_minimum_for_every_core_quantifier(word):
    q = CORE[word]
    rng = np.random.default_rng(20261209)
    bounds = np.sort(rng.uniform(0, 1, size=(300, 2)), axis=1)
    edges = [0.0, 0.1, 0.3, 0.35, 0.45, 0.5, 0.55, 0.7, 0.85, 1.0]  # breakpoints
    bounds = np.vstack([bounds, [[a, b] for a in edges for b in edges if a <= b]])
    v_low = lowest_truth(q, bounds[:, 0], bounds[:, 1])
    for (lo, hi), v in zip(bounds, v_low, strict=True):
        grid = np.linspace(lo, hi, 20_001)
        assert abs(q(grid).min() - v) < 1e-9


def test_cluster_sums_drop_missing_rows_and_check_input():
    sums = cluster_sums(np.array([1.0, np.nan, 0.5]), np.array([1, 1, 2]))
    assert sums == {
        "n": 2.0, "total": 1.5, "n_clusters": 2.0,
        "sum_sg2": 1.25, "sum_ngsg": 1.5, "sum_ng2": 2.0,
    }  # fmt: skip
    assert cluster_sums(np.array([np.nan]), np.array([1]))["n"] == 0.0
    with pytest.raises(ValueError):
        cluster_sums(np.array([1.2]), np.array([1]))
    with pytest.raises(ValueError):
        cluster_sums(np.array([1.0, 0.0]), np.array([1]))


def test_interval_from_sums_is_vectorised_and_flags_empty_summaries():
    out = interval_from_sums(
        n=np.array([0.0, 4.0]),
        total=np.array([0.0, 2.0]),
        n_clusters=np.array([0.0, 4.0]),
        sum_sg2=np.array([0.0, 2.0]),
        sum_ngsg=np.array([0.0, 2.0]),
        sum_ng2=np.array([0.0, 4.0]),
        level=0.95,
    )
    assert np.isnan(out["p_hat"][0]) and np.isnan(out["lo"][0]) and np.isnan(out["hi"][0])
    assert out["p_hat"][1] == 0.5
    assert 0.0 <= out["lo"][1] < 0.5 < out["hi"][1] <= 1.0
