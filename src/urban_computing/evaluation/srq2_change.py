"""SRQ2 on the change rule (UC-109, D-045): post-hoc H21c ("H2.1, change rule") and H22c.

H2.1 and H2.2 asked again, with the same statements, metrics, tests and decision rules,
on the rule the app uses (D-045), so the study and the app judge a change the same way:

- unit: a change pattern = hub, arriving line and train number, departing line and train
  number, planned change time P, day type (weekday / weekend), on pairs the timetable
  offers (T_pair != 999 and T_pair <= P <= 15 min, D-033), with at least
  `exact_trip.min_days` counted days (D-036);
- per counted day: actual change time c = `actual_gap_min`, official minimum T = `t_pair`;
  days on which the departing train was cancelled are left out of both views and counted
  (D-037; `srq2_change_sensitivity` reports them as missed instead);
- crisp official view: missed iff c < T; p_crisp = share of missed days;
  word = `crisp.crisp_decision` (0.075 / 0.25, D-026);
- fuzzy view: mu = `fuzzy.change.ChangeMissed`(c, T, P) (config/vocabulary.yaml
  `change_missed`), p_miss = mean mu (equal day weights: the app's recency weights are a
  presentation choice, D-040); word = `engine.decide`;
- H21c: share of patterns whose two words differ, Wilson 95 % CI (rules of H2.1);
- H22c: flip rate of patterns with spare b = P - T <= 1 min minus b >= 3 min, Fisher exact
  two-sided (rules of H2.2). b uses the pattern's most frequent T (ties: the larger).

Tables: `srq2_change_patterns` (one row per pattern), `srq2_change_sensitivity` (flip rates
with cancelled days left out / counted as missed) and `srq2_change_sweep` (H21c and H22c
points over the membership's three parameters, the design choices of D-045).

Inputs: as H21 (`srq2_official.official_inputs`): annotated connections with t_pair and
offered; sample mode builds them from the synthetic fixture.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from urban_computing.assistant.crisp import crisp_decision
from urban_computing.assistant.engine import CAUTION, decide, decision_sets
from urban_computing.assistant.itinerary import train_number
from urban_computing.evaluation.registry import Context, Result, Table, experiment, table
from urban_computing.evaluation.srq2_official import official_inputs
from urban_computing.evaluation.stats import fisher_exact, wilson_ci
from urban_computing.fuzzy.change import ChangeMissed, crisp_missed
from urban_computing.fuzzy.vocabulary import load_vocabulary

SMALL_SPARE_MAX = 1.0  # H22c: b <= 1 min (the threshold of H2.2)
LARGE_SPARE_MIN = 3.0  # H22c: b >= 3 min
DEFAULT_MIN_DAYS = 10  # exact_trip.min_days (D-036)
SAMPLE_MIN_DAYS = 1  # sample mode only (synthetic fixture: one day per pattern)
WEEKEND = (5, 6)
KEYS = ["hub", "pattern", "day_type"]
COLUMNS = [*KEYS, "n_days", "n_cancelled", "planned", "t_mode", "spare", "p_crisp", "crisp",
           "p_miss", "fuzzy", "flipped"]  # fmt: skip
SWEEP_FULL_SHORT = (2.0, 3.0, 4.0)
SWEEP_GRACE = (0.5, 1.0, 1.5)
SWEEP_KNEE = (0.25, 0.5, 0.75)


# ---------------------------------------------------------------------------- pure core


def pattern_days(annotated: pd.DataFrame) -> pd.DataFrame:
    """One row per observed day of an offered pair.

    Input: CONNECTIONS annotated by `transfer.with_official` (t_pair, offered). Output:
    DataFrame [hub, pattern, day_type, operating_day, cancelled, change, required,
    planned] (minutes; change = actual_gap_min, NaN if unknown, -inf if the departing train
    was cancelled), sorted for determinism. Rows with an unknown gap that are not cancelled
    are dropped."""
    c = annotated.loc[annotated["offered"].fillna(False).astype(bool)].copy()
    cancelled = c["b_cancelled"].fillna(False).astype(bool)
    gap = c["actual_gap_min"].astype("float64")
    c["change"] = np.where(cancelled, -np.inf, gap)
    c["cancelled"] = cancelled
    c = c.loc[c["change"].notna()]
    c["required"] = c["t_pair"].astype("float64")
    c["planned"] = c["planned_gap_min"].astype("float64")
    c["day_type"] = np.where(c["weekday"].isin(WEEKEND), "weekend", "weekday")
    arr_no = c["arr_journey_id"].astype(str).map(train_number)
    dep_no = c["dep_journey_id"].astype(str).map(train_number)
    c["pattern"] = (
        c["arr_line"].astype(str) + "#" + arr_no + ">" + c["dep_line"].astype(str) + "#" + dep_no
        + "@" + c["planned"].map(lambda g: f"{g:g}")
    )  # fmt: skip
    cols = [*KEYS, "operating_day", "cancelled", "change", "required", "planned"]
    return c[cols].sort_values([*KEYS, "operating_day"]).reset_index(drop=True)


def _mode_required(days: pd.DataFrame) -> pd.Series:
    """Per pattern the most frequent T (ties: the larger)."""
    counts = days.groupby([*KEYS, "required"], sort=True).size().rename("k").reset_index()
    counts = counts.sort_values([*KEYS, "k", "required"], ascending=[True] * 3 + [False, False])
    return counts.drop_duplicates(KEYS).set_index(KEYS)["required"]


def verdicts(
    days: pd.DataFrame,
    missed: ChangeMissed,
    config: dict,
    *,
    cancelled_as_missed: bool = False,
    min_days: int | None = None,
) -> pd.DataFrame:
    """Patterns with >= min_days counted days and both verdicts (min_days defaults to
    `exact_trip.min_days`).

    Counted days: not cancelled (or, with `cancelled_as_missed`, cancelled days count with
    mu = 1 in both views). Output columns: hub, pattern, day_type, n_days, n_cancelled,
    planned, t_mode, spare (P - t_mode), p_crisp, crisp, p_miss, fuzzy, flipped."""
    if min_days is None:
        min_days = _min_days(config)
    d = days if cancelled_as_missed else days.loc[~days["cancelled"]]
    if d.empty:
        return pd.DataFrame(columns=COLUMNS)
    change = d["change"].to_numpy(dtype="float64")
    required = d["required"].to_numpy(dtype="float64")
    planned = d["planned"].to_numpy(dtype="float64")
    d = d.assign(mu=missed(change, required, planned), k=crisp_missed(change, required))
    g = d.groupby(KEYS, sort=True)
    p = g.agg(n_days=("mu", "size"), p_miss=("mu", "mean"), p_crisp=("k", "mean"),
              planned=("planned", "first"))  # fmt: skip
    n_cancelled = days.loc[days["cancelled"]].groupby(KEYS, sort=True).size()
    p["n_cancelled"] = n_cancelled.reindex(p.index).fillna(0).astype(int)
    p["t_mode"] = _mode_required(d).reindex(p.index)
    p = p.loc[p["n_days"] >= min_days].reset_index()
    p["spare"] = p["planned"] - p["t_mode"]
    sets = decision_sets(config)
    p["crisp"] = [crisp_decision(float(x), config) for x in p["p_crisp"]]
    p["fuzzy"] = [decide(float(x), sets) for x in p["p_miss"]]
    p["flipped"] = p["crisp"] != p["fuzzy"]
    return p[COLUMNS]


def _min_days(config: dict) -> int:
    return int((config.get("exact_trip") or {}).get("min_days", DEFAULT_MIN_DAYS))


def _rate(v: pd.DataFrame) -> dict:
    n, k = len(v), int(v["flipped"].sum())
    return {"n": n, "n_flips": k, "flip_rate": k / n if n else None}


def _groups(v: pd.DataFrame) -> tuple[dict, dict]:
    small = _rate(v.loc[v["spare"] <= SMALL_SPARE_MAX])
    large = _rate(v.loc[v["spare"] >= LARGE_SPARE_MIN])
    return small, large


def _spare_bin(b: float) -> str:
    """Whole-minute bin of the spare: '0' ... '5', '6+' (planned times are whole minutes)."""
    return str(int(np.floor(b))) if b < 6 else "6+"


def _direction(v: pd.DataFrame) -> dict:
    rank = {w: i for i, w in enumerate(CAUTION)}
    crisp = v["crisp"].map(rank)
    fuzzy = v["fuzzy"].map(rank)
    return {"n_fuzzy_more_cautious": int((fuzzy > crisp).sum()),
            "n_fuzzy_more_lenient": int((fuzzy < crisp).sum())}  # fmt: skip


def _shares(v: pd.DataFrame, column: str) -> dict:
    n = len(v)
    return {w: (int((v[column] == w).sum()) / n if n else None) for w in CAUTION}


# ---------------------------------------------------------------------------- registry


@dataclass
class _Study:
    days: pd.DataFrame
    missed: ChangeMissed
    config: dict
    min_days: int
    verdicts: pd.DataFrame


def _study(ctx: Context) -> _Study:
    if "srq2_change" in ctx.cache:
        return ctx.cache["srq2_change"]
    _, annotated, config, _, _, _ = official_inputs(ctx)
    vocab = load_vocabulary(Path(ctx.paths.get("vocabulary", "config/vocabulary.yaml")))
    days = pattern_days(annotated)
    # The synthetic fixture has one day per pattern: sample mode counts every pattern so the
    # whole path runs; real runs use exact_trip.min_days (D-036).
    min_days = SAMPLE_MIN_DAYS if ctx.sample else _min_days(ctx.config)
    v = verdicts(days, vocab.change_missed, ctx.config, min_days=min_days)
    study = _Study(days, vocab.change_missed, ctx.config, min_days, v)
    ctx.cache["srq2_change"] = study
    return study


@experiment("H21c")
def h21c(ctx: Context) -> Result:
    """Flip proportion (Wilson 95 % CI) between the crisp official-minimum rule and the fuzzy
    change rule over the change patterns (D-045)."""
    s = _study(ctx)
    v = s.verdicts
    matrix = {c: {f: int(((v["crisp"] == c) & (v["fuzzy"] == f)).sum()) for f in CAUTION}
              for c in CAUTION}  # fmt: skip
    by_hub_spare: dict[str, dict[str, dict]] = {}
    for hub, g in v.groupby("hub", sort=True):
        bins = g["spare"].map(_spare_bin)
        order = sorted(set(bins), key=lambda x: float(x.rstrip("+")))
        by_hub_spare[str(hub)] = {b: _rate(g.loc[bins == b]) for b in order}
    counted = s.days.loc[~s.days["cancelled"]]
    rate = _rate(v)
    point, low, high = wilson_ci(rate["n_flips"], rate["n"]) if rate["n"] else (None,) * 3
    details = {
        "n_patterns": rate["n"],
        "n_flips": rate["n_flips"],
        "flip_matrix": matrix,
        **_direction(v),
        "flip_rate_by_hub_spare": by_hub_spare,
        "share_crisp": _shares(v, "crisp"),
        "share_fuzzy": _shares(v, "fuzzy"),
        "n_days": int(v["n_days"].sum()) if len(v) else 0,
        "n_change_days_all_patterns": len(counted),
        "n_cancelled_days_left_out": int(s.days["cancelled"].sum()),
        "n_patterns_all": int(counted.groupby(KEYS).ngroups) if len(counted) else 0,
        "min_days": s.min_days,
        "membership": {
            "full_short_min": s.missed.full_short_min,
            "grace_min": s.missed.grace_min,
            "knee": s.missed.knee,
        },  # fmt: skip
        "by_day_type": {str(t): _rate(g) for t, g in v.groupby("day_type", sort=True)},
        "spare_counts": dict(sorted(Counter(v["spare"].map(_spare_bin)).items())),
    }
    return Result(point=point, ci_low=low, ci_high=high, details=details)


@experiment("H22c")
def h22c(ctx: Context) -> Result:
    """Flip rate at small spare (b <= 1) minus large spare (b >= 3), Fisher exact two-sided."""
    v = _study(ctx).verdicts
    small, large = _groups(v)
    details = {
        "small": small,
        "large": large,
        "n_between": len(v) - small["n"] - large["n"],
        **{f"{k}_{name}": g[k] for name, g in (("small", small), ("large", large)) for k in g},
        **{f"{k}_small": x for k, x in _direction(v.loc[v["spare"] <= SMALL_SPARE_MAX]).items()},
        **{f"{k}_large": x for k, x in _direction(v.loc[v["spare"] >= LARGE_SPARE_MIN]).items()},
    }
    if not small["n"] or not large["n"]:
        return Result(details=details)
    counts = [[g["n_flips"], g["n"] - g["n_flips"]] for g in (small, large)]
    return Result(
        point=small["flip_rate"] - large["flip_rate"], p=fisher_exact(counts), details=details
    )


@table("srq2_change_patterns")
def patterns_table(ctx: Context) -> Table:
    """One row per change pattern: counts, P, T, spare, both shares and words, flipped."""
    v = _study(ctx).verdicts
    rows = [{k: (val.item() if hasattr(val, "item") else val) for k, val in r.items()}
            for r in v.to_dict(orient="records")]  # fmt: skip
    return Table("srq2_change_patterns", rows)


@table("srq2_change_sensitivity")
def sensitivity_table(ctx: Context) -> Table:
    """Flip rates (all, small spare, large spare) with cancelled days left out (the
    hypotheses) and counted as missed in both views."""
    s = _study(ctx)
    rows = []
    for convention, v in (
        ("left out", s.verdicts),
        (
            "missed",
            verdicts(s.days, s.missed, s.config, cancelled_as_missed=True, min_days=s.min_days),
        ),
    ):
        small, large = _groups(v)
        rows.append({"cancelled_days": convention, **_rate(v),
                     "flip_rate_small": small["flip_rate"], "flip_rate_large": large["flip_rate"],
                     **{f"share_crisp_{w}": x for w, x in _shares(v, "crisp").items()},
                     **{f"share_fuzzy_{w}": x
                        for w, x in _shares(v, "fuzzy").items()}})  # fmt: skip
    return Table("srq2_change_sensitivity", rows)


@table("srq2_change_sweep")
def sweep_table(ctx: Context) -> Table:
    """H21c flip rate and H22c difference for every (full_short, grace, knee) in the sweep
    grids; `is_rule` marks the configured membership."""
    s = _study(ctx)
    rows = []
    for f, g, k in product(SWEEP_FULL_SHORT, SWEEP_GRACE, SWEEP_KNEE):
        m = ChangeMissed(full_short_min=f, grace_min=g, knee=k)
        v = verdicts(s.days, m, s.config, min_days=s.min_days)
        small, large = _groups(v)
        diff = (None if small["flip_rate"] is None or large["flip_rate"] is None
                else small["flip_rate"] - large["flip_rate"])  # fmt: skip
        rows.append({"full_short_min": f, "grace_min": g, "knee": k, **_rate(v),
                     "flip_rate_small": small["flip_rate"], "flip_rate_large": large["flip_rate"],
                     "small_minus_large": diff, **_direction(v),
                     "is_rule": m == s.missed})  # fmt: skip
    return Table("srq2_change_sweep", rows)


# ---------------------------------------------------------------------------- CLI


def main() -> None:
    """`make srq2-change`: H21c / H22c and their tables on the real data, without touching
    results.json: tables as CSV into --out, the two results into <out>/../srq2_change.json.
    `make eval` computes the same through the runner."""
    import argparse
    import json

    from urban_computing.evaluation.run import _write_table
    from urban_computing.evaluation.slack_grace import real_context

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, default=Path("config/study.yaml"))
    parser.add_argument("--out", type=Path, default=Path("results/tables"))
    args = parser.parse_args()
    ctx = real_context(args.config)
    args.out.mkdir(parents=True, exist_ok=True)
    for fn in (patterns_table, sensitivity_table, sweep_table):
        t = fn(ctx)
        _write_table(t, args.out / f"{t.name}.csv")
        print(args.out / f"{t.name}.csv")
    summary = {}
    for hid, fn in (("H21c", h21c), ("H22c", h22c)):
        r = fn(ctx)
        summary[hid] = {"point": r.point, "ci_low": r.ci_low, "ci_high": r.ci_high, "p": r.p,
                        "details": r.details}  # fmt: skip
    path = args.out.parent / "srq2_change.json"
    path.write_text(json.dumps(summary, indent=1, sort_keys=True, default=str), encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
