"""Evidence of a linguistic summary: is it still valid over the confidence interval of its
fuzzy proportion? (UC-075, UC-077, D-032 revision R2, docs/methods.md §4.1). No I/O; NumPy
arrays plus two quantile functions from `scipy.special`.

Rows x_1 … x_n of one summary (the complete rows of segment ∩ R) carry memberships
μ_i = μ_S(x_i) and belong to clusters g = 1 … G (train runs: one train contributes one row
per stop, and these rows are not independent). With p̂ = (1/n) Σ μ_i and the cluster sums
S_g = Σ_{i∈g} μ_i over n_g rows, the CR1 cluster-robust standard error (standard sandwich
estimator with the G/(G−1) small-sample factor) is

    SE = sqrt( G/(G−1) · Σ_g (S_g − n_g p̂)² ) / n.

Intervals (`method`, config `mining.evidence_interval`):

- `cr1_t` (rule of record since D-032 R2): p̂ ± t_{G−1, 1−α/2} · SE, Student t with G − 1
  degrees of freedom. Zero-variation guard (our convention, D-032 R2): if SE = 0 (every
  cluster has the same mean, in practice p̂ = 0 or 1), the Clopper–Pearson exact interval
  with the n rows as trials is used instead (for p̂ = 0 the upper bound is
  1 − (α/2)^(1/n)), so a tiny sample with no variation cannot pass, without treating a
  whole cluster as one trial.
- `wilson_hull` (the registered Batch E rule, UC-075): hull of the CR1 interval with normal
  z and the Wilson score interval with G trials (one trial per cluster). For G < 2 it is the
  Wilson interval alone.
- `cr1_z` (diagnostic): as `cr1_t` with the normal quantile z instead of t (same guard).
- `wilson` (diagnostic): the Wilson score interval with G trials alone.

CR1-based intervals need G ≥ 2 (G/(G−1)); for G < 2 their bounds are NaN. Every interval is
clipped to [0, 1]. v_low = min(μ_Q(lo), μ_Q(hi)): every trapezoid is quasi-concave, so its
minimum over an interval lies at an endpoint; v_low is the exact lowest truth over [lo, hi].
A summary passes the evidence check if G ≥ 2 and v_low ≥ β (`passes_evidence`).

z = Φ⁻¹(1 − α/2) with α = 1 − level. The sufficient statistics (`cluster_sums`) let callers
compute many summaries at once with `interval_from_sums` (vectorised over arrays).
"""

from __future__ import annotations

from statistics import NormalDist

import numpy as np
from scipy.special import betaincinv, stdtrit

from urban_computing.fuzzy.vocabulary import MembershipFn

SUMS = ("n", "total", "n_clusters", "sum_sg2", "sum_ngsg", "sum_ng2")
INTERVALS = ("cr1_t", "wilson_hull", "cr1_z", "wilson")
DEFAULT_INTERVAL = "cr1_t"  # D-032 revision R2 (9 Dec 2026)
# Σ_g (S_g − n_g p̂)² at or below this multiple of Σ_g n_g² counts as zero (rounding only).
ZERO_VARIATION_RTOL = 1e-20


def z_value(level: float) -> float:
    """Two-sided standard-normal quantile z = Φ⁻¹(1 − (1 − level)/2) for level in (0, 1)."""
    if not 0.0 < float(level) < 1.0:
        raise ValueError(f"confidence level must be in (0, 1), got {level}")
    return NormalDist().inv_cdf(1.0 - (1.0 - float(level)) / 2.0)


def t_value(level: float, df: np.ndarray | float) -> np.ndarray:
    """Two-sided Student-t quantile t_{df, 1 − (1 − level)/2}; NaN where df < 1.

    Inputs: level in (0, 1); degrees of freedom (scalar or array, G − 1 for G clusters).
    """
    z_value(level)  # validates the level
    df = np.asarray(df, dtype=np.float64)
    with np.errstate(invalid="ignore"):
        q = stdtrit(np.where(df >= 1, df, 1.0), 1.0 - (1.0 - float(level)) / 2.0)
    return np.where(df >= 1, q, np.nan)


def clopper_pearson(
    n: np.ndarray | float, successes: np.ndarray | float, level: float
) -> tuple[np.ndarray, np.ndarray]:
    """Clopper–Pearson exact interval for `successes` out of `n` trials (vectorised).

    lo = B⁻¹(α/2; x, n − x + 1) (0 for x = 0), hi = B⁻¹(1 − α/2; x + 1, n − x) (1 for x = n),
    α = 1 − level; for x = 0, hi = 1 − (α/2)^(1/n). `successes` may be fractional (Σ μ: the
    beta quantiles extend continuously). NaN where n ≤ 0. Returns (lo, hi).
    """
    alpha = 1.0 - float(level)
    z_value(level)  # validates the level
    n = np.asarray(n, dtype=np.float64)
    x = np.clip(np.asarray(successes, dtype=np.float64), 0.0, np.maximum(n, 0.0))
    ok = n > 0
    with np.errstate(invalid="ignore", divide="ignore"):
        lo_raw = betaincinv(np.where(x > 0, x, 1.0), np.where(ok, n - x + 1.0, 1.0), alpha / 2)
        hi_raw = betaincinv(
            np.where(ok, x + 1.0, 1.0), np.where(x < n, n - x, 1.0), 1.0 - alpha / 2
        )
    lo = np.where(ok, np.where(x > 0, lo_raw, 0.0), np.nan)
    hi = np.where(ok, np.where(x < n, hi_raw, 1.0), np.nan)
    return lo, hi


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


def select_interval(parts: dict[str, np.ndarray], method: str) -> tuple[np.ndarray, np.ndarray]:
    """(lo, hi) of interval `method` (one of `INTERVALS`) from the parts returned by
    `interval_from_sums`, clipped to [0, 1]; NaN where the method is undefined (G < 2 for
    the CR1-based intervals)."""
    if method == "wilson_hull":
        lo = np.fmin(parts["cr1_lo"], parts["wilson_lo"])
        hi = np.fmax(parts["cr1_hi"], parts["wilson_hi"])
    elif method == "wilson":
        lo, hi = parts["wilson_lo"], parts["wilson_hi"]
    elif method in ("cr1_t", "cr1_z"):
        guard = parts["zero_variation"]
        lo_key, hi_key = ("t_lo", "t_hi") if method == "cr1_t" else ("cr1_lo", "cr1_hi")
        lo = np.where(guard, parts["cp_lo"], parts[lo_key])
        hi = np.where(guard, parts["cp_hi"], parts[hi_key])
    else:
        raise ValueError(f"unknown evidence interval {method!r}; expected one of {INTERVALS}")
    return np.clip(lo, 0.0, 1.0), np.clip(hi, 0.0, 1.0)


def interval_from_sums(
    n: np.ndarray,
    total: np.ndarray,
    n_clusters: np.ndarray,
    sum_sg2: np.ndarray,
    sum_ngsg: np.ndarray,
    sum_ng2: np.ndarray,
    level: float,
    method: str = DEFAULT_INTERVAL,
) -> dict[str, np.ndarray]:
    """Evidence intervals of p̂ = total / n, vectorised over arrays.

    Inputs: the sums of `cluster_sums` (scalars or equal-shaped arrays); `level` in (0, 1);
    `method` in `INTERVALS`. Returns float arrays (proportions) p_hat, se_cr1, cr1_lo,
    cr1_hi (normal z), t_lo, t_hi (Student t, G − 1 df), wilson_lo, wilson_hi (G trials),
    cp_lo, cp_hi (Clopper–Pearson, n rows), the boolean array zero_variation (G ≥ 2 and
    SE = 0: where the CR1 intervals use the guard) and lo, hi of `method`. p_hat is NaN
    where n = 0; CR1 and t values are NaN where G < 2.
    """
    if method not in INTERVALS:
        raise ValueError(f"unknown evidence interval {method!r}; expected one of {INTERVALS}")
    z = z_value(level)
    n, total, g = (np.asarray(a, dtype=np.float64) for a in (n, total, n_clusters))
    sg2, ngsg, ng2 = (np.asarray(a, dtype=np.float64) for a in (sum_sg2, sum_ngsg, sum_ng2))
    with np.errstate(divide="ignore", invalid="ignore"):
        p = np.where(n > 0, total / n, np.nan)
        # Σ_g (S_g − n_g p̂)² expanded; clipped at 0 against rounding.
        ss = np.maximum(sg2 - 2.0 * p * ngsg + p * p * ng2, 0.0)
        se = np.where(g >= 2, np.sqrt(g / (g - 1.0) * ss) / n, np.nan)
        cr1_lo, cr1_hi = p - z * se, p + z * se
        t = t_value(level, g - 1.0)
        t_lo, t_hi = p - t * se, p + t * se
        denom = 1.0 + z * z / g
        centre = (p + z * z / (2.0 * g)) / denom
        half = z * np.sqrt(p * (1.0 - p) / g + z * z / (4.0 * g * g)) / denom
        w_ok = (g >= 1) & np.isfinite(p)
        w_lo = np.where(w_ok, centre - half, np.nan)
        w_hi = np.where(w_ok, centre + half, np.nan)
    zero_variation = (g >= 2) & np.isfinite(p) & (ss <= ZERO_VARIATION_RTOL * ng2)
    cp_lo, cp_hi = clopper_pearson(n, np.where(np.isfinite(p), total, 0.0), level)
    parts = {
        "p_hat": p,
        "se_cr1": se,
        "cr1_lo": cr1_lo,
        "cr1_hi": cr1_hi,
        "t_lo": t_lo,
        "t_hi": t_hi,
        "wilson_lo": w_lo,
        "wilson_hi": w_hi,
        "cp_lo": cp_lo,
        "cp_hi": cp_hi,
        "zero_variation": zero_variation,
    }
    parts["lo"], parts["hi"] = select_interval(parts, method)
    return parts


def lowest_truth(Q: MembershipFn, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """v_low = min(μ_Q(lo), μ_Q(hi)): the exact minimum of a quasi-concave μ_Q on [lo, hi].

    Inputs: quantifier Q on proportions, interval bounds (equal-shaped arrays or scalars).
    NaN bounds give NaN.
    """
    lo, hi = np.asarray(lo, dtype=np.float64), np.asarray(hi, dtype=np.float64)
    return np.minimum(Q(lo), Q(hi))


def evidence_interval(
    mu_S: np.ndarray,
    clusters: np.ndarray,
    Q: MembershipFn,
    level: float = 0.95,
    method: str = DEFAULT_INTERVAL,
) -> dict[str, float]:
    """Evidence of "Q x are S" over its rows: the CI of p̂ and the lowest truth on it.

    Inputs: memberships μ_S in [0, 1] of the summary's rows (segment ∩ R; NaN rows are
    dropped), one cluster id per row (train run), quantifier Q, confidence `level`, interval
    `method` (`INTERVALS`; default `cr1_t`, D-032 R2). Returns a dict: n, n_clusters (G),
    the parts of `interval_from_sums` as floats (zero_variation as bool), lo, hi (the
    clipped interval of `method`) and v_low. A summary passes the evidence check if G ≥ 2
    and v_low ≥ β (`passes_evidence`).
    """
    sums = cluster_sums(mu_S, clusters)
    ci = interval_from_sums(*(sums[k] for k in SUMS), level=level, method=method)
    out: dict[str, float] = {"n": sums["n"], "n_clusters": sums["n_clusters"]}
    for k, v in ci.items():
        out[k] = bool(v) if k == "zero_variation" else float(v)
    out["v_low"] = float(lowest_truth(Q, ci["lo"], ci["hi"]))
    return out


def passes_evidence(n_clusters: float, v_low: float, beta: float) -> bool:
    """Evidence check of D-032: at least two clusters and v_low ≥ β."""
    return bool(n_clusters >= 2 and np.isfinite(v_low) and v_low >= beta)
