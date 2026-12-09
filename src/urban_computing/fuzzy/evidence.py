"""Evidence of a linguistic summary: is it still valid over the confidence interval of its
fuzzy proportion? (UC-075, D-032, docs/methods.md §4.1). Pure NumPy, no I/O.

Rows x_1 … x_n of one summary (the complete rows of segment ∩ R) carry memberships
μ_i = μ_S(x_i) and belong to clusters g = 1 … G (train runs: one train contributes one row
per stop, and these rows are not independent). With p̂ = (1/n) Σ μ_i and the cluster sums
S_g = Σ_{i∈g} μ_i over n_g rows:

- CR1 cluster-robust standard error (standard sandwich estimator with the G/(G−1)
  small-sample factor): SE = sqrt( G/(G−1) · Σ_g (S_g − n_g p̂)² ) / n,
  interval p̂ ± z·SE.
- Wilson score interval for p̂ with G trials (one trial per cluster).
- The interval used is the hull of the two (smaller lower, larger upper bound), clipped to
  [0, 1]: CR1 has zero width when all memberships are equal, and Wilson guards small G.
  The hull is our convention (D-032).
- v_low = min(μ_Q(lo), μ_Q(hi)). Every trapezoid is quasi-concave, so its minimum over
  an interval lies at an endpoint; v_low is the exact lowest truth over [lo, hi].

z = Φ⁻¹(1 − (1 − level)/2). The sufficient statistics (`cluster_sums`) let callers
compute many summaries at once with `interval_from_sums` (vectorised over arrays).
"""

from __future__ import annotations

from statistics import NormalDist

import numpy as np

from urban_computing.fuzzy.vocabulary import MembershipFn

SUMS = ("n", "total", "n_clusters", "sum_sg2", "sum_ngsg", "sum_ng2")


def z_value(level: float) -> float:
    """Two-sided standard-normal quantile z = Φ⁻¹(1 − (1 − level)/2) for level in (0, 1)."""
    if not 0.0 < float(level) < 1.0:
        raise ValueError(f"confidence level must be in (0, 1), got {level}")
    return NormalDist().inv_cdf(1.0 - (1.0 - float(level)) / 2.0)


def cluster_sums(mu: np.ndarray, clusters: np.ndarray) -> dict[str, float]:
    """Sufficient statistics of one summary's rows for `interval_from_sums`.

    Inputs: memberships `mu` in [0, 1] (NaN = missing row, dropped) and one cluster id per
    row (any hashable values, same length). Returns n (rows), total (Σ μ), n_clusters (G),
    sum_sg2 (Σ_g S_g²), sum_ngsg (Σ_g n_g S_g) and sum_ng2 (Σ_g n_g²).
    """
    m = np.asarray(mu, dtype=np.float64).ravel()
    c = np.asarray(clusters).ravel()
    if m.shape != c.shape:
        raise ValueError(f"mu and clusters differ in length: {m.size} != {c.size}")
    finite = m[~np.isnan(m)]
    if finite.size and (finite.min() < 0.0 or finite.max() > 1.0):
        raise ValueError("mu must be membership degrees in [0, 1] (NaN = missing)")
    keep = ~np.isnan(m)
    m, c = m[keep], c[keep]
    if not m.size:
        return dict.fromkeys(SUMS, 0.0)
    _, inverse = np.unique(c, return_inverse=True)
    inverse = inverse.ravel()
    n_g = np.bincount(inverse).astype(np.float64)
    s_g = np.bincount(inverse, weights=m)
    return {
        "n": float(m.size),
        "total": float(m.sum()),
        "n_clusters": float(n_g.size),
        "sum_sg2": float(np.sum(s_g * s_g)),
        "sum_ngsg": float(np.sum(n_g * s_g)),
        "sum_ng2": float(np.sum(n_g * n_g)),
    }


def interval_from_sums(
    n: np.ndarray,
    total: np.ndarray,
    n_clusters: np.ndarray,
    sum_sg2: np.ndarray,
    sum_ngsg: np.ndarray,
    sum_ng2: np.ndarray,
    level: float,
) -> dict[str, np.ndarray]:
    """CR1, Wilson and hull intervals of p̂ = total / n, vectorised over arrays.

    Inputs: the sums of `cluster_sums` (scalars or equal-shaped arrays); `level` in (0, 1).
    Returns float arrays p_hat, se_cr1, cr1_lo, cr1_hi, wilson_lo, wilson_hi, lo, hi
    (proportions in [0, 1]). p_hat is NaN where n = 0; CR1 values are NaN where G < 2
    (G/(G−1) undefined), and the hull is then the Wilson interval alone.
    """
    z = z_value(level)
    n, total, g = (np.asarray(a, dtype=np.float64) for a in (n, total, n_clusters))
    sg2, ngsg, ng2 = (np.asarray(a, dtype=np.float64) for a in (sum_sg2, sum_ngsg, sum_ng2))
    with np.errstate(divide="ignore", invalid="ignore"):
        p = np.where(n > 0, total / n, np.nan)
        # Σ_g (S_g − n_g p̂)² expanded; clipped at 0 against rounding.
        ss = np.maximum(sg2 - 2.0 * p * ngsg + p * p * ng2, 0.0)
        se = np.where(g >= 2, np.sqrt(g / (g - 1.0) * ss) / n, np.nan)
        cr1_lo, cr1_hi = p - z * se, p + z * se
        denom = 1.0 + z * z / g
        centre = (p + z * z / (2.0 * g)) / denom
        half = z * np.sqrt(p * (1.0 - p) / g + z * z / (4.0 * g * g)) / denom
        w_ok = (g >= 1) & np.isfinite(p)
        w_lo = np.where(w_ok, centre - half, np.nan)
        w_hi = np.where(w_ok, centre + half, np.nan)
    lo = np.clip(np.fmin(cr1_lo, w_lo), 0.0, 1.0)
    hi = np.clip(np.fmax(cr1_hi, w_hi), 0.0, 1.0)
    return {
        "p_hat": p,
        "se_cr1": se,
        "cr1_lo": cr1_lo,
        "cr1_hi": cr1_hi,
        "wilson_lo": w_lo,
        "wilson_hi": w_hi,
        "lo": lo,
        "hi": hi,
    }


def lowest_truth(Q: MembershipFn, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """v_low = min(μ_Q(lo), μ_Q(hi)): the exact minimum of a quasi-concave μ_Q on [lo, hi].

    Inputs: quantifier Q on proportions, interval bounds (equal-shaped arrays or scalars).
    NaN bounds give NaN.
    """
    lo, hi = np.asarray(lo, dtype=np.float64), np.asarray(hi, dtype=np.float64)
    return np.minimum(Q(lo), Q(hi))


def evidence_interval(
    mu_S: np.ndarray, clusters: np.ndarray, Q: MembershipFn, level: float = 0.95
) -> dict[str, float]:
    """Evidence of "Q x are S" over its rows: the CI of p̂ and the lowest truth on it.

    Inputs: memberships μ_S in [0, 1] of the summary's rows (segment ∩ R; NaN rows are
    dropped), one cluster id per row (train run), quantifier Q, confidence `level`.
    Returns a dict of floats: n, n_clusters (G), p_hat, se_cr1, cr1_lo, cr1_hi, wilson_lo,
    wilson_hi, lo, hi (the clipped hull) and v_low. A summary passes the evidence check
    (D-032) if G ≥ 2 and v_low ≥ β (`passes_evidence`).
    """
    sums = cluster_sums(mu_S, clusters)
    ci = interval_from_sums(*(sums[k] for k in SUMS), level=level)
    out = {"n": sums["n"], "n_clusters": sums["n_clusters"]}
    out.update({k: float(v) for k, v in ci.items()})
    out["v_low"] = float(lowest_truth(Q, ci["lo"], ci["hi"]))
    return out


def passes_evidence(n_clusters: float, v_low: float, beta: float) -> bool:
    """Evidence check of D-032: at least two clusters and v_low ≥ β."""
    return bool(n_clusters >= 2 and np.isfinite(v_low) and v_low >= beta)
