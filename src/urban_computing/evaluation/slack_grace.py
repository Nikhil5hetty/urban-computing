"""How strict is the official minimum? Post-hoc sensitivity analysis of "missed" (UC-095, D-038).

The pre-registered change-slack word `connection_slack_minutes.missed` is fully true from
half a minute short of the official minimum transfer time (T_pair, D-033) on. The
passenger word `connection_slack_grace_minutes.missed` (config/vocabulary.yaml, rule B)
gives one minute of grace: 0 up to 1 min short, 1 from 3 min short. This module measures
the real slack of every observed change at the study hubs and compares the two words. It
registers tables only, with no hypothesis and no verdict, because the rule was chosen
after the data had been seen (D-038).

Slack s = actual gap - T_pair (minutes), on offered pairs (`transfer.with_official`); a
cancelled departing train gives s = -inf, i.e. missed under both words (the encoder's
research convention; the app's D-037 rule does not apply here).

Tables (results/tables/<name>.csv):
- `slack_grace_shortfall`: per hub and "all": change days, cancelled, short (s < 0) and
  the share of short days less than 0.5 / 1 / 2 / 3 min short.
- `slack_grace_verdicts`: change patterns (hub, arriving and departing line and train
  number, planned gap, weekday / weekend) with at least `exact_trip.min_days` days; per
  word, cancelled-day convention (missed / left out, D-037) and hub the number of Safe /
  At risk / Risky patterns, with p_miss = mean mu_missed(s) and `engine.decide`.
- `slack_grace_flips`: patterns by (official word's verdict, grace word's verdict).
- `slack_grace_sweep`: "missed" starting at g min short and full at g + w (w = the grace
  word's ramp width, 2 min), g in SWEEP_STARTS; the official word as the reference row.
- `slack_grace_histogram`: change days by slack in 0.5-min bins on [-10, 10), with open
  end bins.

    make slack-grace     # real data: writes only these CSVs, results.json is not touched
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from urban_computing.assistant.engine import decide, decision_sets
from urban_computing.assistant.itinerary import train_number
from urban_computing.evaluation.registry import Context, Table, table
from urban_computing.evaluation.srq2_official import official_inputs
from urban_computing.fuzzy.vocabulary import Trapezoid, Vocabulary, load_vocabulary

OFFICIAL = "connection_slack_minutes"  # pre-registered words (methods §1)
GRACE = "connection_slack_grace_minutes"  # rule B (D-038)
RULES = (("official", OFFICIAL), ("grace", GRACE))
SHORT_LIMITS = (0.5, 1.0, 2.0, 3.0)  # "less than x min short"
SWEEP_STARTS = (0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0)  # g: missed starts g min short
HIST_LO, HIST_HI, HIST_STEP = -10.0, 10.0, 0.5
WORDS = ("safe", "at_risk", "risky")
WEEKEND = (5, 6)
DEFAULT_MIN_DAYS = 10


# ---------------------------------------------------------------------------- pure core


def change_days(annotated: pd.DataFrame) -> pd.DataFrame:
    """One row per observed change day on an offered pair: hub, pattern key, day_type and
    slack s (minutes; -inf if the departing train was cancelled). Rows without a known gap
    (and not cancelled) are dropped.

    Input: CONNECTIONS annotated by `transfer.with_official` (t_pair, offered). Output:
    DataFrame [hub, pattern, day_type, cancelled, s], sorted for determinism."""
    c = annotated.loc[annotated["offered"].fillna(False).astype(bool)].copy()
    cancelled = c["b_cancelled"].fillna(False).astype(bool)
    s = c["actual_gap_min"].astype("float64") - c["t_pair"].astype("float64")
    c["s"] = np.where(cancelled, -np.inf, s)
    c["cancelled"] = cancelled
    c = c.loc[c["s"].notna()]
    c["day_type"] = np.where(c["weekday"].isin(WEEKEND), "weekend", "weekday")
    arr_no = c["arr_journey_id"].astype(str).map(train_number)
    dep_no = c["dep_journey_id"].astype(str).map(train_number)
    c["pattern"] = (
        c["arr_line"].astype(str) + "#" + arr_no + ">" + c["dep_line"].astype(str) + "#" + dep_no
        + "@" + c["planned_gap_min"].astype("float64").map(lambda g: f"{g:g}")
    )  # fmt: skip
    out = c[["hub", "pattern", "day_type", "cancelled", "s", "operating_day"]]
    return out.sort_values(["hub", "pattern", "day_type", "operating_day"]).reset_index(drop=True)


def _hubs(days: pd.DataFrame) -> list[tuple[str, pd.DataFrame]]:
    return [("all", days), *((str(h), g) for h, g in days.groupby("hub", sort=True))]


def shortfall_rows(days: pd.DataFrame) -> list[dict]:
    """Per hub and 'all': n_days, n_cancelled, n_short (finite s < 0), share_short (of the
    days), and share_short_lt_<x> = share of the short days less than x min short."""
    rows = []
    for hub, g in _hubs(days):
        s = g["s"].to_numpy(dtype="float64")
        short = s[np.isfinite(s) & (s < 0)]
        row = {
            "hub": hub,
            "n_days": len(s),
            "n_cancelled": int(np.isinf(s).sum()),
            "n_short": len(short),
            "share_short": len(short) / len(s) if len(s) else None,
        }
        for lim in SHORT_LIMITS:
            key = f"share_short_lt_{lim:g}".replace(".", "_")
            row[key] = float(np.mean(short > -lim)) if len(short) else None
        rows.append(row)
    return rows


def _p_miss(days: pd.DataFrame, missed: Trapezoid, min_days: int) -> pd.DataFrame:
    """Patterns with >= min_days days: hub, pattern, day_type, n, p_miss = mean mu_missed."""
    mu = np.asarray(missed(days["s"].to_numpy(dtype="float64")), dtype="float64")
    g = days.assign(mu=mu).groupby(["hub", "pattern", "day_type"], sort=True)["mu"]
    p = g.agg(n="size", p_miss="mean").reset_index()
    return p.loc[p["n"] >= min_days].reset_index(drop=True)


def _decide(p: pd.Series, config: dict) -> pd.Series:
    sets = decision_sets(config)
    return p.map(lambda x: decide(float(x), sets))


def verdict_rows(days: pd.DataFrame, vocab: Vocabulary, config: dict) -> list[dict]:
    """Per rule (official / grace), cancelled-day convention and hub ('all' first):
    n_patterns and the number and share of Safe / At risk / Risky patterns.
    cancelled_days = "missed" (research convention, s = -inf) or "left out" (the app's
    D-037 rule), so the residual risk from cancellations is visible."""
    min_days = _min_days(config)
    rows = []
    for rule, attr in RULES:
        for convention, subset in (("missed", days), ("left out", days.loc[~days["cancelled"]])):
            p = _p_miss(subset, vocab.summarizers[attr]["missed"], min_days)
            p["word"] = _decide(p["p_miss"], config)
            for hub, g in _hubs(p):
                n = len(g)
                row: dict = {"rule": rule, "cancelled_days": convention, "hub": hub,
                             "n_patterns": n}  # fmt: skip
                for w in WORDS:
                    k = int((g["word"] == w).sum())
                    row[f"n_{w}"] = k
                    row[f"share_{w}"] = k / n if n else None
                rows.append(row)
    return rows


def flip_rows(days: pd.DataFrame, vocab: Vocabulary, config: dict) -> list[dict]:
    """Patterns by (official verdict, grace verdict): one row per pair of words, n."""
    min_days = _min_days(config)
    words = {}
    for rule, attr in RULES:
        p = _p_miss(days, vocab.summarizers[attr]["missed"], min_days)
        words[rule] = _decide(p["p_miss"], config).to_numpy()
    return [
        {"official": a, "grace": b,
         "n": int(((words["official"] == a) & (words["grace"] == b)).sum())}
        for a in WORDS for b in WORDS
    ]  # fmt: skip


def sweep_rows(days: pd.DataFrame, vocab: Vocabulary, config: dict) -> list[dict]:
    """The official word (reference, start None) and 'missed' = 0 at g min short, 1 at g + w
    min short (w = ramp width of the grace word's 'missed'), g in SWEEP_STARTS: share of
    Safe / At risk / Risky patterns and the share of short days less than g min short."""
    min_days = _min_days(config)
    grace = vocab.summarizers[GRACE]["missed"]
    width = float(grace.d) - float(grace.c)  # type: ignore[arg-type]
    s = days["s"].to_numpy(dtype="float64")
    short = s[np.isfinite(s) & (s < 0)]
    curves: list[tuple[str, float | None, Trapezoid]] = [
        ("official", None, vocab.summarizers[OFFICIAL]["missed"])
    ]
    curves += [(f"g={g:g}", g, Trapezoid(None, None, -(g + width), -g)) for g in SWEEP_STARTS]
    rows = []
    for name, g, missed in curves:
        p = _p_miss(days, missed, min_days)
        word = _decide(p["p_miss"], config)
        n = len(p)
        row: dict = {
            "rule": name,
            "start_short_min": g,
            "full_short_min": None if g is None else g + width,
            "n_patterns": n,
        }
        for w in WORDS:
            row[f"share_{w}"] = float((word == w).mean()) if n else None
        row["share_short_within_start"] = (
            None if g is None or not len(short) else float(np.mean(short >= -g))
        )
        row["is_rule_b"] = bool(g is not None and math.isclose(g, -float(grace.d)))  # type: ignore[arg-type]
        rows.append(row)
    return rows


def histogram_rows(days: pd.DataFrame) -> list[dict]:
    """Change days by slack: '< -10' (cancelled included), 0.5-min bins on [-10, 10),
    '>= 10'. Keys bin_lo, bin_hi (None for open ends), n."""
    s = days["s"].to_numpy(dtype="float64")
    edges = np.arange(HIST_LO, HIST_HI + HIST_STEP / 2, HIST_STEP)
    counts, _ = np.histogram(s[(s >= HIST_LO) & (s < HIST_HI)], bins=edges)
    rows = [{"bin_lo": None, "bin_hi": HIST_LO, "n": int((s < HIST_LO).sum())}]
    rows += [{"bin_lo": float(lo), "bin_hi": float(lo + HIST_STEP), "n": int(k)}
             for lo, k in zip(edges[:-1], counts, strict=True)]  # fmt: skip
    rows.append({"bin_lo": HIST_HI, "bin_hi": None, "n": int((s >= HIST_HI).sum())})
    return rows


def _min_days(config: dict) -> int:
    return int((config.get("exact_trip") or {}).get("min_days", DEFAULT_MIN_DAYS))


# ---------------------------------------------------------------------------- registry


def _inputs(ctx: Context) -> tuple[pd.DataFrame, Vocabulary]:
    if "slack_grace" not in ctx.cache:
        _, annotated, _, _, _, _ = official_inputs(ctx)
        vocab = load_vocabulary(Path(ctx.paths.get("vocabulary", "config/vocabulary.yaml")))
        ctx.cache["slack_grace"] = (change_days(annotated), vocab)
    return ctx.cache["slack_grace"]


@table("slack_grace_shortfall")
def shortfall_table(ctx: Context) -> Table:
    days, _ = _inputs(ctx)
    return Table("slack_grace_shortfall", shortfall_rows(days))


@table("slack_grace_verdicts")
def verdicts_table(ctx: Context) -> Table:
    days, vocab = _inputs(ctx)
    return Table("slack_grace_verdicts", verdict_rows(days, vocab, ctx.config))


@table("slack_grace_flips")
def flips_table(ctx: Context) -> Table:
    days, vocab = _inputs(ctx)
    return Table("slack_grace_flips", flip_rows(days, vocab, ctx.config))


@table("slack_grace_sweep")
def sweep_table(ctx: Context) -> Table:
    days, vocab = _inputs(ctx)
    return Table("slack_grace_sweep", sweep_rows(days, vocab, ctx.config))


@table("slack_grace_histogram")
def histogram_table(ctx: Context) -> Table:
    days, _ = _inputs(ctx)
    return Table("slack_grace_histogram", histogram_rows(days))


TABLE_FUNCTIONS = (shortfall_table, verdicts_table, flips_table, sweep_table, histogram_table)


# ---------------------------------------------------------------------------- CLI


def real_context(config_path: Path) -> Context:
    """Context for the real-data run, with the paths `evaluation.run` uses (not sample)."""
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    data = config["data"]
    processed = Path(data["processed_dir"])
    paths = {
        "raw_dir": data["raw_dir"],
        "service_points_dir": data["service_points_dir"],
        "interim_dir": data["interim_dir"],
        "processed_dir": str(processed),
        "arrivals": str(processed / "arrivals.parquet"),
        "connections": str(processed / "connections.parquet"),
        "vocabulary": "config/vocabulary.yaml",
        "results_dir": "results",
    }
    return Context(config=config, sample=False, paths=paths, seed=config["study"]["seed"])


def write_tables(ctx: Context, out_dir: Path) -> list[Path]:
    """Write the five tables as CSV into out_dir with the runner's writer (the same files
    as `make eval`); results.json is not touched."""
    from urban_computing.evaluation.run import _write_table

    written = []
    for fn in TABLE_FUNCTIONS:
        t = fn(ctx)
        path = out_dir / f"{t.name}.csv"
        _write_table(t, path)
        written.append(path)
    return written


def main() -> None:
    """`make slack-grace`: the slack-grace tables on the real data into results/tables/."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, default=Path("config/study.yaml"))
    parser.add_argument("--out", type=Path, default=Path("results/tables"))
    args = parser.parse_args()
    for path in write_tables(real_context(args.config), args.out):
        print(path)


if __name__ == "__main__":
    main()
