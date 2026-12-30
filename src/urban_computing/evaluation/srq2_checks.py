"""Descriptive checks next to SRQ2: how certain are the verdicts, and do they last?

They add tables only; no hypothesis, measure or value of `srq2.py` changes. All of them use
the change patterns, counted days, memberships and verdict functions of `srq2`.

- `srq2_firmness`: the interval of p_miss of each pattern (`fuzzy.evidence`, method `cr1_t`,
  every counted day is one cluster; Clopper-Pearson if the memberships do not vary). A
  verdict is *firm* if the decision word is the same at both ends of the interval, and
  *spans* if the ends are `safe` and `risky`. The word is monotone in p_miss, so equal ends
  mean the same word on the whole interval. Rows: all patterns, by word, by day type, by day
  type and word, and the patterns whose crisp and fuzzy words differ.
- `srq2_firmness_cases`: the interval of the worked example, and the smallest number of
  counted days without any shortfall (every mu = 0) whose interval stays in `safe`.
- `srq2_carryover`: the verdicts of the first study half against those of the second, for
  patterns with >= `exact_trip.min_days` counted days in each: share with the same word per
  rule, share of the most common word of the second half (what a constant answer would
  reach), agreement of each first-half word with the second-half crisp change word, and the
  mean absolute error of each first-half share against the second-half crisp share.
- `srq2_carryover_matrix`: first-half word (rows) by second-half word, per rule.
- `srq2_cluster_ci`: percentile bootstrap over arriving trains for the H2.1 share and the
  H2.2 difference. Patterns that share an arriving train share its delays and are not
  independent, as the Wilson interval of H2.1 assumes. The resampled unit is the arriving
  train at a hub (line and train number; weekday and weekend patterns together).
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from urban_computing.assistant.engine import CAUTION, decide, decision_sets
from urban_computing.evaluation.registry import Context, Table, table
from urban_computing.evaluation.srq2 import (
    KEYS,
    LARGE_SPARE_MIN,
    SMALL_SPARE_MAX,
    WORKED_EXAMPLE,
    _study,
    verdicts,
)
from urban_computing.fuzzy.change import ChangeMissed
from urban_computing.fuzzy.evidence import interval_from_sums

RULES = {"train": "p_train", "crisp": "p_crisp", "fuzzy": "p_miss"}  # word column -> share
FIRMNESS = ["n_days", "p_miss", "lo", "hi", "word_lo", "word_hi", "firm", "spans",
            "zero_variation"]  # fmt: skip
HALVES = ("first", "second")


# ---------------------------------------------------------------------------- firmness


def _interval(n: np.ndarray, total: np.ndarray, squares: np.ndarray, level: float) -> dict:
    """`interval_from_sums` with every counted day as its own cluster (n_g = 1)."""
    return interval_from_sums(n, total, n, squares, total, n, level)


def firmness(days: pd.DataFrame, v: pd.DataFrame, missed: ChangeMissed, config: dict
             ) -> pd.DataFrame:  # fmt: skip
    """The patterns of `verdicts` with the interval [lo, hi] of p_miss, the words at both
    ends, firm (same word) and spans (safe at one end, risky at the other)."""
    if v.empty:
        return v.assign(**{c: None for c in FIRMNESS if c not in v})
    d = days.loc[~days["cancelled"]]
    mu = missed(d["change"].to_numpy("float64"), d["required"].to_numpy("float64"))
    sums = d[KEYS].assign(total=mu, squares=np.square(mu)).groupby(KEYS, sort=True)
    sums = sums[["total", "squares"]].sum().reset_index()
    out = v.merge(sums, on=KEYS, how="left", validate="one_to_one")
    level = float(config["mining"]["evidence_ci_level"])
    ci = _interval(*(out[c].to_numpy("float64") for c in ("n_days", "total", "squares")), level)
    sets = decision_sets(config)
    # One counted day (sample mode only) gives no interval: anything is possible.
    out["lo"], out["hi"] = np.nan_to_num(ci["lo"], nan=0.0), np.nan_to_num(ci["hi"], nan=1.0)
    out["zero_variation"] = ci["zero_variation"]
    for end in ("lo", "hi"):
        out[f"word_{end}"] = [decide(float(x), sets) for x in out[end]]
    out["firm"] = out["word_lo"] == out["word_hi"]
    out["spans"] = (out["word_lo"] == CAUTION[0]) & (out["word_hi"] == CAUTION[-1])
    return out.drop(columns=["total", "squares"])


def firmness_groups(f: pd.DataFrame) -> list[dict]:
    """Rows of `srq2_firmness`: counts and shares over groups of patterns."""
    everyone = pd.Series(True, index=f.index)
    groups = [("", "", everyone)]
    groups += [("", w, f["fuzzy"] == w) for w in CAUTION]
    for t in ("weekday", "weekend"):
        groups.append((t, "", f["day_type"] == t))
        groups += [(t, w, (f["day_type"] == t) & (f["fuzzy"] == w)) for w in CAUTION]
    rows = [("all", t, w, sel) for t, w, sel in groups]
    rows.append(("crisp and fuzzy differ", "", "", f["flipped"].astype(bool)))
    out = []
    for subset, day_type, word, sel in rows:
        g = f.loc[sel]
        n = len(g)
        counts = {k: int(g[k].sum()) for k in ("firm", "spans", "zero_variation")}
        # Not firm although no counted day fell short: the record is only too short.
        counts["open_no_shortfall"] = int((~g["firm"].astype(bool) & (g["p_miss"] == 0)).sum())
        out.append({"subset": subset, "day_type": day_type, "word": word, "n": n,
                    **{f"n_{k}": x for k, x in counts.items()},
                    **{f"share_{k}": x / n if n else None for k, x in counts.items()}})  # fmt: skip
    return out


def min_days_firmly_safe(config: dict, limit: int = 10_000) -> int:
    """Smallest n for which n counted days with mu = 0 give an interval inside `safe`."""
    level = float(config["mining"]["evidence_ci_level"])
    sets = decision_sets(config)
    n = np.arange(2, limit + 1, dtype="float64")
    hi = _interval(n, np.zeros_like(n), np.zeros_like(n), level)["hi"]  # falls with n
    return next(int(k) for k, x in zip(n, hi, strict=True) if decide(float(x), sets) == CAUTION[0])


def _firmness(ctx: Context) -> pd.DataFrame:
    if "srq2_firmness" not in ctx.cache:
        s = _study(ctx)
        ctx.cache["srq2_firmness"] = firmness(s.days, s.verdicts, s.missed, s.config)
    return ctx.cache["srq2_firmness"]


@table("srq2_firmness")
def firmness_table(ctx: Context) -> Table:
    """Share of patterns whose decision word is the same over the whole interval."""
    return Table("srq2_firmness", firmness_groups(_firmness(ctx)))


@table("srq2_firmness_cases")
def firmness_cases_table(ctx: Context) -> Table:
    """The interval of the worked example (absent in the synthetic fixture) and the smallest
    number of days without a shortfall that makes `safe` firm."""
    f = _firmness(ctx)
    hub, pattern, day_type = WORKED_EXAMPLE
    sel = (f["hub"] == hub) & (f["pattern"] == pattern) & (f["day_type"] == day_type)
    rows = [{"case": "worked_example", **r} for r in f.loc[sel, FIRMNESS].to_dict("records")]
    n = min_days_firmly_safe(ctx.config)
    level = float(ctx.config["mining"]["evidence_ci_level"])
    ci = _interval(*(np.array([float(x)]) for x in (n, 0, 0)), level)
    lo, hi = float(ci["lo"][0]), float(ci["hi"][0])
    sets = decision_sets(ctx.config)
    rows.append({"case": "min_days_firmly_safe", "n_days": n, "p_miss": 0.0, "lo": lo, "hi": hi,
                 "word_lo": decide(lo, sets), "word_hi": decide(hi, sets), "firm": True,
                 "spans": False, "zero_variation": True})  # fmt: skip
    return Table("srq2_firmness_cases", rows)


# ---------------------------------------------------------------------------- carry-over


def half_verdicts(days: pd.DataFrame, missed: ChangeMissed, config: dict, min_days: int
                  ) -> pd.DataFrame:  # fmt: skip
    """Patterns with >= min_days counted days in both halves of `data.halves`: the shares and
    words of `srq2.verdicts` per half, with the suffixes _first and _second."""
    day = pd.to_datetime(days["operating_day"])
    per_half = []
    for half in HALVES:
        start, end = (pd.Timestamp(date.fromisoformat(str(x)))
                      for x in config["data"]["halves"][half])  # fmt: skip
        v = verdicts(days.loc[day.between(start, end)], missed, config, min_days=min_days)
        per_half.append(v[[*KEYS, "n_days", *RULES, *RULES.values()]])
    return per_half[0].merge(per_half[1], on=KEYS, suffixes=("_first", "_second"),
                             validate="one_to_one")  # fmt: skip


def carryover_rows(x: pd.DataFrame) -> list[dict]:
    """Rows of `srq2_carryover`, one per rule (patterns with a word of the rule in both
    halves)."""
    rows = []
    for rule, share in RULES.items():
        g = x.loc[x[f"{rule}_first"].notna() & x[f"{rule}_second"].notna()]
        n = len(g)
        first, second, target = (g[c] for c in (f"{rule}_first", f"{rule}_second", "crisp_second"))
        common = second.value_counts().reindex(CAUTION, fill_value=0)
        target_common = target.value_counts().reindex(CAUTION, fill_value=0)
        error = g[f"{share}_first"].astype("float64") - g["p_crisp_second"].astype("float64")
        rows.append({
            "rule": rule, "n": n,
            "share_same_word": float((first == second).mean()) if n else None,
            "most_common_word": str(common.idxmax()) if n else None,
            "share_most_common_word": float(common.max() / n) if n else None,
            "share_word_equals_second_crisp": float((first == target).mean()) if n else None,
            "share_most_common_second_crisp": float(target_common.max() / n) if n else None,
            "mae_second_crisp_share": float(error.abs().mean()) if n else None,
        })  # fmt: skip
    return rows


def carryover_matrix(x: pd.DataFrame) -> list[dict]:
    """Rows of `srq2_carryover_matrix`: counts of second-half words per first-half word."""
    rows = []
    for rule in RULES:
        for word in CAUTION:
            second = x.loc[x[f"{rule}_first"] == word, f"{rule}_second"].dropna()
            counts = {w: int((second == w).sum()) for w in CAUTION}
            n = len(second)
            rows.append({"rule": rule, "first": word, "n": n, **counts,
                         "share_same_word": counts[word] / n if n else None})  # fmt: skip
    return rows


def _halves(ctx: Context) -> pd.DataFrame:
    if "srq2_halves" not in ctx.cache:
        s = _study(ctx)
        ctx.cache["srq2_halves"] = half_verdicts(s.days, s.missed, s.config, s.min_days)
    return ctx.cache["srq2_halves"]


@table("srq2_carryover")
def carryover_table(ctx: Context) -> Table:
    """How well the first half's verdicts and shares describe the second half, per rule."""
    return Table("srq2_carryover", carryover_rows(_halves(ctx)))


@table("srq2_carryover_matrix")
def carryover_matrix_table(ctx: Context) -> Table:
    """First-half word by second-half word, per rule."""
    return Table("srq2_carryover_matrix", carryover_matrix(_halves(ctx)))


# ---------------------------------------------------------------------------- bootstrap


def cluster_bootstrap_srq2(v: pd.DataFrame, n_resamples: int, seed: int, alpha: float
                           ) -> list[dict]:  # fmt: skip
    """Percentile intervals of the H2.1 share and the H2.2 difference, resampling the
    arriving trains (hub, line and number) with replacement; verdicts are kept as they are."""
    flipped = v["flipped"].astype(bool)
    small, large = v["spare"] <= SMALL_SPARE_MAX, v["spare"] >= LARGE_SPARE_MIN
    everyone = pd.Series(True, index=v.index)
    columns = {"n": everyone, "k": flipped, "n_small": small, "k_small": small & flipped,
               "n_large": large, "k_large": large & flipped}  # fmt: skip
    train = v["hub"].astype(str) + "|" + v["pattern"].astype(str).str.split(">").str[0]
    counts = pd.DataFrame(columns).astype("float64").groupby(train, sort=True).sum()
    values = counts.to_numpy()

    def measures(total: np.ndarray) -> np.ndarray:
        n, k, n_small, k_small, n_large, k_large = total.T
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.stack([k / n, k_small / n_small - k_large / n_large], axis=1)

    rng = np.random.default_rng(seed)
    clusters = len(values)
    point = measures(values.sum(axis=0, keepdims=True))[0]
    draws = np.array([values[rng.integers(0, clusters, clusters)].sum(axis=0)
                      for _ in range(n_resamples)]) if clusters else np.zeros((0, 6))  # fmt: skip
    stats = measures(draws)
    rows = []
    for j, name in enumerate(("H21_share", "H22_difference")):
        finite = stats[np.isfinite(stats[:, j]), j]
        lo, hi = np.quantile(finite, [alpha / 2, 1 - alpha / 2]) if finite.size else (None, None)
        rows.append({"measure": name, "unit": "arriving train at a hub",
                     "point": float(point[j]) if np.isfinite(point[j]) else None,
                     "ci_low": lo, "ci_high": hi, "n_patterns": len(v), "n_clusters": clusters,
                     "n_resamples": n_resamples})  # fmt: skip
    return rows


@table("srq2_cluster_ci")
def cluster_ci_table(ctx: Context) -> Table:
    """H2.1 and H2.2 with a bootstrap over arriving trains instead of independent patterns."""
    ev = ctx.config["evaluation"]
    n_resamples, alpha = int(ev["bootstrap_resamples"]), float(ev["alpha"])
    rows = cluster_bootstrap_srq2(_study(ctx).verdicts, n_resamples, ctx.seed, alpha)
    return Table("srq2_cluster_ci", rows)
