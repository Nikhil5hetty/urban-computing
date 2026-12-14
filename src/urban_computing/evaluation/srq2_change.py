"""SRQ2 on the change rule (UC-109, D-045): post-hoc H21c ("H2.1, change rule") and H22c.

H2.1 and H2.2 asked again, with the same statements, metrics, tests and decision rules,
on the rule the app uses (D-045), so the study and the app judge a change the same way. The
crisp and the fuzzy view judge the same quantity (the actual change time) against the same
boundary (the official minimum); they differ only in the soft edge:

- unit: a change pattern = hub, arriving line and train number, departing line and train
  number, planned change time P, day type (weekday / weekend), on pairs the timetable
  offers (T_pair != 999 and T_pair <= P <= 15 min, D-033), with at least
  `exact_trip.min_days` counted days (D-036);
- per counted day: actual change time c = `actual_gap_min`, official minimum T = `t_pair`;
  days on which the departing train was cancelled are left out of both views and counted
  (D-037; `srq2_change_sensitivity` reports them as missed instead);
- crisp official view: missed iff c < T; p_crisp = share of missed days;
  word = `crisp.crisp_decision` (0.075 / 0.25, D-026);
- fuzzy view: mu = `fuzzy.change.ChangeMissed`(c, T): 1 for c <= T - w, 0 for c >= T + w,
  linear in between, w = 1 min (config/vocabulary.yaml `change_missed`); the crisp rule is
  its cut mu > 0.5. p_miss = mean mu (equal day weights: the app's recency weights are a
  presentation choice, D-040); word = `engine.decide`;
- official train view (for the decomposition, not a hypothesis): the feeder's arrival on
  the same counted days, late iff >= 3 min (D-007, `crisp_baseline.punctual_threshold_
  minutes`), word = `crisp_decision` on the late share. "train -> crisp change -> fuzzy
  change" separates the change of object (the train vs the change) from the fuzziness;
- H21c: share of patterns whose two words differ, Wilson 95 % CI (rules of H2.1);
- H22c: flip rate of patterns with spare b = P - T <= 1 min minus b >= 3 min, Fisher exact
  two-sided (rules of H2.2). b uses the pattern's most frequent T (ties: the larger).

Tables: `srq2_change_patterns` (one row per pattern), `srq2_change_sensitivity` (flip rates
with cancelled days left out / counted as missed), `srq2_change_sweep` (H21c and H22c over
the width w in {0.5, 1, 2}, the design choice of D-045) and `srq2_change_cutpoints` (both
views with the same stricter / registered / more lenient cut points).

Inputs: as H21 (`srq2_official.official_inputs`): annotated connections with t_pair and
offered; sample mode builds them from the synthetic fixture.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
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
           "p_miss", "fuzzy", "flipped", "n_train_days", "p_train", "train",
           "flipped_train"]  # fmt: skip
SWEEP_WIDTH = (0.5, 1.0, 2.0)
# (at_risk, risky) cut points applied to both views; the middle row is the registered D-026
CUTPOINTS = ((0.05, 0.20), (0.075, 0.25), (0.10, 1 / 3))


# ---------------------------------------------------------------------------- pure core


def pattern_days(annotated: pd.DataFrame) -> pd.DataFrame:
    """One row per observed day of an offered pair.

    Input: CONNECTIONS annotated by `transfer.with_official` (t_pair, offered). Output:
    DataFrame [hub, pattern, day_type, operating_day, cancelled, change, required,
    planned, arr_delay] (minutes; change = actual_gap_min, NaN if unknown, -inf if the
    departing train was cancelled; arr_delay = the feeder's arrival delay, NaN if not
    measured), sorted for determinism. Rows with an unknown gap that are not cancelled are
    dropped."""
    c = annotated.loc[annotated["offered"].fillna(False).astype(bool)].copy()
    cancelled = c["b_cancelled"].fillna(False).astype(bool)
    gap = c["actual_gap_min"].astype("float64")
    c["change"] = np.where(cancelled, -np.inf, gap)
    c["cancelled"] = cancelled
    c = c.loc[c["change"].notna()]
    c["required"] = c["t_pair"].astype("float64")
    c["planned"] = c["planned_gap_min"].astype("float64")
    c["arr_delay"] = c["arr_delay_min"].astype("float64")
    c["day_type"] = np.where(c["weekday"].isin(WEEKEND), "weekend", "weekday")
    arr_no = c["arr_journey_id"].astype(str).map(train_number)
    dep_no = c["dep_journey_id"].astype(str).map(train_number)
    c["pattern"] = (
        c["arr_line"].astype(str) + "#" + arr_no + ">" + c["dep_line"].astype(str) + "#" + dep_no
        + "@" + c["planned"].map(lambda g: f"{g:g}")
    )  # fmt: skip
    cols = [*KEYS, "operating_day", "cancelled", "change", "required", "planned", "arr_delay"]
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
    planned, t_mode, spare (P - t_mode), p_crisp, crisp, p_miss, fuzzy, flipped (crisp !=
    fuzzy), and the official train view on the same days: n_train_days (days with a measured
    feeder arrival), p_train (share >= the punctuality threshold), train, flipped_train
    (train != fuzzy)."""
    if min_days is None:
        min_days = _min_days(config)
    d = days if cancelled_as_missed else days.loc[~days["cancelled"]]
    if d.empty:
        return pd.DataFrame(columns=COLUMNS)
    change = d["change"].to_numpy(dtype="float64")
    required = d["required"].to_numpy(dtype="float64")
    planned = d["planned"].to_numpy(dtype="float64")
    late_min = float((config.get("crisp_baseline") or {}).get("punctual_threshold_minutes", 3))
    delay = d["arr_delay"].to_numpy(dtype="float64")
    with np.errstate(invalid="ignore"):
        late = np.where(np.isnan(delay), np.nan, (delay >= late_min).astype("float64"))
    d = d.assign(mu=missed(change, required, planned), k=crisp_missed(change, required),
                 late=late)  # fmt: skip
    g = d.groupby(KEYS, sort=True)
    p = g.agg(n_days=("mu", "size"), p_miss=("mu", "mean"), p_crisp=("k", "mean"),
              planned=("planned", "first"), n_train_days=("late", "count"),
              p_train=("late", "mean"))  # fmt: skip
    n_cancelled = days.loc[days["cancelled"]].groupby(KEYS, sort=True).size()
    p["n_cancelled"] = n_cancelled.reindex(p.index).fillna(0).astype(int)
    p["t_mode"] = _mode_required(d).reindex(p.index)
    p = p.loc[p["n_days"] >= min_days].reset_index()
    p["spare"] = p["planned"] - p["t_mode"]
    sets = decision_sets(config)
    p["crisp"] = [crisp_decision(float(x), config) for x in p["p_crisp"]]
    p["fuzzy"] = [decide(float(x), sets) for x in p["p_miss"]]
    p["flipped"] = p["crisp"] != p["fuzzy"]
    p["train"] = [crisp_decision(float(x), config) if x == x else None for x in p["p_train"]]
    p["flipped_train"] = p["train"].notna() & (p["train"] != p["fuzzy"])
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


def _direction(v: pd.DataFrame, base: str = "crisp", other: str = "fuzzy") -> dict:
    rank = {w: i for i, w in enumerate(CAUTION)}
    a = v[base].map(rank)
    b = v[other].map(rank)
    return {"n_fuzzy_more_cautious": int((b > a).sum()),
            "n_fuzzy_more_lenient": int((b < a).sum())}  # fmt: skip


def _compare(v: pd.DataFrame, base: str, other: str) -> dict:
    """Flip count, Wilson 95 % CI, matrix and direction between two word columns over the
    patterns where both are defined."""
    v = v.loc[v[base].notna() & v[other].notna()]
    n, k = len(v), int((v[base] != v[other]).sum())
    point, low, high = wilson_ci(k, n) if n else (None,) * 3
    matrix = {a: {b: int(((v[base] == a) & (v[other] == b)).sum()) for b in CAUTION}
              for a in CAUTION}  # fmt: skip
    return {"n": n, "n_flips": k, "flip_rate": point, "ci_low": low, "ci_high": high,
            "matrix": matrix, **_direction(v, base, other),
            "share_base": _shares(v, base), "share_other": _shares(v, other)}  # fmt: skip


def _with_cutpoints(config: dict, at_risk: float, risky: float) -> dict:
    """A copy of the config whose crisp decision thresholds are (at_risk, risky)."""
    cb = dict(config.get("crisp_baseline") or {})
    cb["decision_thresholds"] = {"at_risk": at_risk, "risky": risky}
    return {**config, "crisp_baseline": cb}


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
        "membership": {"width_min": s.missed.width_min},
        # decomposition on the same patterns and days (descriptive, not a hypothesis):
        # official train view (3-minute rule on the feeder) -> crisp change -> fuzzy change
        "train_vs_fuzzy": _compare(v, "train", "fuzzy"),
        "train_vs_crisp": _compare(v, "train", "crisp"),
        "train_vs_fuzzy_small": _compare(v.loc[v["spare"] <= SMALL_SPARE_MAX], "train", "fuzzy"),
        "train_vs_fuzzy_large": _compare(v.loc[v["spare"] >= LARGE_SPARE_MIN], "train", "fuzzy"),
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


def _sweep_row(v: pd.DataFrame) -> dict:
    small, large = _groups(v)
    diff = (None if small["flip_rate"] is None or large["flip_rate"] is None
            else small["flip_rate"] - large["flip_rate"])  # fmt: skip
    return {**_rate(v), "flip_rate_small": small["flip_rate"],
            "flip_rate_large": large["flip_rate"], "small_minus_large": diff, **_direction(v),
            **{f"share_fuzzy_{w}": x for w, x in _shares(v, "fuzzy").items()},
            "train_flip_rate": _compare(v, "train", "fuzzy")["flip_rate"]}  # fmt: skip


@table("srq2_change_sweep")
def sweep_table(ctx: Context) -> Table:
    """H21c flip rate and H22c difference for every width w in the sweep; `is_rule` marks
    the configured membership."""
    s = _study(ctx)
    rows = []
    for w in SWEEP_WIDTH:
        m = ChangeMissed(width_min=w)
        v = verdicts(s.days, m, s.config, min_days=s.min_days)
        rows.append({"width_min": w, **_sweep_row(v), "is_rule": m == s.missed})
    return Table("srq2_change_sweep", rows)


@table("srq2_change_cutpoints")
def cutpoints_table(ctx: Context) -> Table:
    """H21c / H22c with the same (at_risk, risky) cut points on both views: stricter,
    registered (D-026), more lenient. The fuzzy decision words' argmax equals these cut
    points at their crossovers, so both views use `crisp_decision` here."""
    s = _study(ctx)
    base = s.verdicts
    rows = []
    for at_risk, risky in CUTPOINTS:
        cfg = _with_cutpoints(s.config, at_risk, risky)
        v = base.copy()
        v["crisp"] = [crisp_decision(float(x), cfg) for x in v["p_crisp"]]
        v["fuzzy"] = [crisp_decision(float(x), cfg) for x in v["p_miss"]]
        v["train"] = [crisp_decision(float(x), cfg) if x == x else None for x in v["p_train"]]
        v["flipped"] = v["crisp"] != v["fuzzy"]
        registered = (at_risk, risky) == (0.075, 0.25)
        rows.append({"at_risk": at_risk, "risky": risky, "is_registered": registered,
                     **_sweep_row(v)})  # fmt: skip
    return Table("srq2_change_cutpoints", rows)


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
    for fn in (patterns_table, sensitivity_table, sweep_table, cutpoints_table):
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
