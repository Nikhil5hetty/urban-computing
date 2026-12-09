"""UC-075 / UC-077 / D-032 (R2): evidence of a summary over the CI of its fuzzy proportion."""

from pathlib import Path

import numpy as np
import pytest

from urban_computing.fuzzy.evidence import (
    INTERVALS,
    clopper_pearson,
    cluster_sums,
    evidence_interval,
    interval_from_sums,
    lowest_truth,
    passes_evidence,
    select_interval,
    t_value,
    z_value,
)
from urban_computing.fuzzy.vocabulary import load_vocabulary

ROOT = Path(__file__).resolve().parents[1]
VOCAB = load_vocabulary(ROOT / "config/vocabulary.yaml")
CORE = VOCAB.quantifiers["core"]
MOST, FEW = CORE["most"], CORE["few"]
HULL = "wilson_hull"  # the registered Batch E rule (UC-075)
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
    out = evidence_interval(mu, clusters, MOST, 0.95, method=HULL)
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
    out = evidence_interval(mu, np.zeros(50, dtype=int), MOST, 0.95, method=HULL)
    assert out["n_clusters"] == 1
    assert np.isnan(out["se_cr1"])  # G/(G−1) undefined: Wilson alone
    assert (out["lo"], out["hi"]) == pytest.approx((out["wilson_lo"], 1.0))
    assert not passes_evidence(out["n_clusters"], 1.0, BETA)
    assert not passes_evidence(0, 1.0, BETA)
    cr1 = evidence_interval(mu, np.zeros(50, dtype=int), MOST, 0.95)  # cr1_t: undefined
    assert np.isnan(cr1["lo"]) and np.isnan(cr1["v_low"]) and not cr1["zero_variation"]


def test_equal_memberships_use_the_wilson_bound_not_a_zero_width_interval():
    mu, clusters = _independent([1.0] * 50)
    out = evidence_interval(mu, clusters, MOST, 0.95, method=HULL)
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


# ----------------------------------------------------------------- UC-077: cr1_t (D-032 R2)


def test_cr1_t_matches_a_hand_computed_example():
    # 4 clusters: a = (1, 0.5), b = (0), c = (1, 1, 0.25), d = (0.75); n = 7, G = 4.
    mu = np.array([1.0, 0.5, 0.0, 1.0, 1.0, 0.25, 0.75])
    clusters = np.array(["a", "a", "b", "c", "c", "c", "d"])
    out = evidence_interval(mu, clusters, MOST, 0.95)  # default: cr1_t
    p = 4.5 / 7
    # Σ_g (S_g − n_g p̂)² by hand: S = (1.5, 0, 2.25, 0.75), n_g = (2, 1, 3, 1).
    ss = (1.5 - 2 * p) ** 2 + (0 - p) ** 2 + (2.25 - 3 * p) ** 2 + (0.75 - p) ** 2
    se = np.sqrt(4 / 3 * ss) / 7
    t3 = 3.182446305284263  # t_{3, 0.975} (standard table value)
    assert float(t_value(0.95, 3)) == pytest.approx(t3, abs=1e-12)
    assert out["se_cr1"] == pytest.approx(se, rel=1e-12)
    assert (out["lo"], out["hi"]) == pytest.approx((p - t3 * se, min(1.0, p + t3 * se)), rel=1e-12)
    assert not out["zero_variation"]
    assert out["v_low"] == pytest.approx(min(MOST(np.array(out["lo"])), MOST(np.array(out["hi"]))))
    # t is wider than z for the same SE.
    z = evidence_interval(mu, clusters, MOST, 0.95, method="cr1_z")
    assert z["lo"] == pytest.approx(p - z_value(0.95) * se, rel=1e-12)
    assert out["lo"] < z["lo"]


def test_t_value_and_clopper_pearson_reference_values():
    assert np.isnan(t_value(0.95, 0)) and float(t_value(0.95, 1)) == pytest.approx(12.7062047, 1e-7)
    assert float(t_value(0.95, 10_000)) == pytest.approx(z_value(0.95), abs=1e-3)
    lo, hi = clopper_pearson(20, 0, 0.95)
    assert (float(lo), float(hi)) == pytest.approx((0.0, 1 - 0.025 ** (1 / 20)), abs=1e-12)
    lo, hi = clopper_pearson(20, 20, 0.95)
    assert (float(lo), float(hi)) == pytest.approx((0.025 ** (1 / 20), 1.0), abs=1e-12)
    lo, hi = clopper_pearson(10, 3, 0.95)  # exact binomial interval, 3 of 10
    assert (float(lo), float(hi)) == pytest.approx((0.0667395, 0.6524529), abs=1e-6)


@pytest.mark.parametrize(("n_rows", "passes"), [(5, False), (12, False), (1000, True)])
def test_zero_variation_guard_uses_clopper_pearson_with_n_rows(n_rows, passes):
    # "Few of the arrivals are late" with no late arrival at all: SE = 0 (every cluster has
    # the same mean), so cr1_t uses the Clopper–Pearson upper bound 1 − 0.025^(1/n).
    mu, clusters = _independent([0.0] * n_rows)
    out = evidence_interval(mu, clusters, FEW, 0.95)
    assert out["se_cr1"] == 0.0 and out["zero_variation"]
    assert out["lo"] == 0.0 and out["hi"] == pytest.approx(1 - 0.025 ** (1 / n_rows))
    assert passes_evidence(out["n_clusters"], out["v_low"], BETA) is passes


def test_zero_variation_guard_counts_rows_not_clusters():
    # 1000 on-time rows in 2 clusters: the bound uses n = 1000 rows, not G = 2 trials.
    mu, clusters = np.zeros(1000), np.repeat([0, 1], 500)
    out = evidence_interval(mu, clusters, FEW, 0.95)
    assert out["n_clusters"] == 2 and out["zero_variation"]
    assert out["hi"] == pytest.approx(1 - 0.025 ** (1 / 1000))
    assert passes_evidence(out["n_clusters"], out["v_low"], BETA)
    hull = evidence_interval(mu, clusters, FEW, 0.95, method=HULL)
    assert hull["hi"] > 0.6 and not passes_evidence(2, hull["v_low"], BETA)  # Wilson, G = 2


def test_fourteen_similar_day_clusters_pass_cr1_t_but_fail_the_wilson_hull():
    # 14 days x 50 trains; 2 or 3 late trains per day (p̂ ≈ 0.05): "few are late".
    late = [2, 3, 2, 3, 2, 2, 3, 2, 3, 2, 2, 3, 2, 3]
    mu = np.concatenate([np.r_[np.ones(k), np.zeros(50 - k)] for k in late])
    days = np.repeat(np.arange(14), 50)
    new = evidence_interval(mu, days, FEW, 0.95)
    old = evidence_interval(mu, days, FEW, 0.95, method=HULL)
    assert FEW(np.array(new["p_hat"])) == 1.0
    assert new["hi"] < 0.1 and passes_evidence(14, new["v_low"], BETA)
    assert old["wilson_hi"] >= 0.215 and not passes_evidence(14, old["v_low"], BETA)


def test_select_interval_covers_every_method_and_rejects_unknown_names():
    sums = cluster_sums(np.array([1.0, 0.0, 1.0, 1.0]), np.arange(4))
    parts = interval_from_sums(*sums.values(), level=0.95, method="wilson")
    for m in INTERVALS:
        lo, hi = select_interval(parts, m)
        assert 0.0 <= lo <= parts["p_hat"] <= hi <= 1.0
    assert (parts["lo"], parts["hi"]) == pytest.approx(select_interval(parts, "wilson"))
    with pytest.raises(ValueError):
        interval_from_sums(*sums.values(), level=0.95, method="hull")
    with pytest.raises(ValueError):
        select_interval(parts, "bootstrap")
