"""UC-109 (D-045): post-hoc H21c / H22c on the change rule (synthetic data and fixture only).

Rule: missed iff c < T (crisp) vs mu = clip((T + 1 - c) / 2, 0, 1) (fuzzy, w = 1 min)."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from tests.test_srq2_official import _ctx
from urban_computing.evaluation import srq2_change
from urban_computing.evaluation.registry import Result
from urban_computing.evaluation.run import verdict
from urban_computing.fuzzy.change import ChangeMissed

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
SPECS = {
    h["id"]: h
    for h in yaml.safe_load((ROOT / "eval" / "hypotheses.yaml").read_text())["hypotheses"]
}


def _annotated(
    patterns: list[tuple[str, float, float, list[float]]], cancelled_last: bool = False
) -> pd.DataFrame:
    """Annotated CONNECTIONS rows: one pattern per (dep train, P, T, actual gaps by day)."""
    rows = []
    for k, (dep, planned, t_pair, gaps) in enumerate(patterns):
        for i, gap in enumerate(gaps):
            day = date(2026, 10, 1) + timedelta(days=i)
            rows.append({
                "hub": "Bern", "operating_day": day,
                "arr_journey_id": f"ch:1:sjyid:100001:{2500 + k}-001",
                "dep_journey_id": f"ch:1:sjyid:100002:{dep}-001",
                "arr_line": "S52", "dep_line": "IR35",
                "arr_product": "S", "dep_product": "IR", "planned_gap_min": planned,
                "actual_gap_min": gap, "arr_delay_min": planned - gap, "dep_delay_min": 0.0,
                "b_cancelled": bool(cancelled_last and i == len(gaps) - 1),
                "time_band": "midday", "weekday": 1, "half": "first",
                "t_pair": t_pair, "offered": True,
            })  # fmt: skip
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------- rules


@pytest.mark.parametrize("new,old", [("H21c", "H21"), ("H22c", "H22")])
def test_same_rules_as_h21_h22(new, old):
    for key in ("metric", "test", "supported_if", "not_supported_if"):
        if key == "metric":
            continue  # renamed metric, same computation on another unit
        assert SPECS[new][key] == SPECS[old][key], (new, key)
    assert SPECS[new]["post_hoc"] is True and SPECS[new]["decision"] == "D-045"
    assert SPECS[new]["rq"] == "SRQ2" and SPECS[new]["ticket"] == "UC-109"


@pytest.mark.parametrize(
    "result,expected",
    [(Result(point=0.18, ci_low=0.17), "supported"), (Result(point=0.12, ci_low=0.02),
     "inconclusive"), (Result(point=0.01, ci_low=0.0), "not_supported")],
)  # fmt: skip
def test_h21c_verdict_rules(result, expected):
    assert verdict(SPECS["H21c"], result) == expected


# ---------------------------------------------------------------------------- core


def test_pattern_days_and_verdicts_match_the_membership():
    gaps = [12, 12, 12, 12, 12, 12, 12, 8, 6, 5]  # Bern 12/6: mu 0 x8, 0.5 at T, 1 at T - 1
    days = srq2_change.pattern_days(_annotated([("2535", 12.0, 6.0, gaps)]))
    assert len(days) == 10 and set(days["day_type"]) == {"weekday"}
    assert days["pattern"].iloc[0] == "S52#2500>IR35#2535@12"
    v = srq2_change.verdicts(days, ChangeMissed(), CONFIG)
    row = v.iloc[0]
    assert row["n_days"] == 10 and row["spare"] == 6.0
    assert row["p_miss"] == pytest.approx((0.5 + 1.0) / 10)
    assert row["p_crisp"] == pytest.approx(0.1)  # only c = 5 < 6
    assert row["crisp"] == "at_risk" and row["fuzzy"] == "at_risk" and not row["flipped"]
    # the official train view on the same days: feeder 4, 6 and 7 min late (>= 3) on 3 days
    assert row["n_train_days"] == 10 and row["p_train"] == pytest.approx(0.3)
    assert row["train"] == "risky" and row["flipped_train"]


def test_flips_go_both_ways_near_the_minimum():
    """Seconds short of T on one day: crisp at risk, fuzzy safe (more lenient). Seconds above
    T on three days: crisp safe, fuzzy at risk (more cautious). Same rule, soft edge only."""
    short = [5.8] + [8.0] * 9  # mu(5.8) = 0.6 -> p = 0.06; crisp 1/10
    above = [6.2] * 3 + [8.0] * 7  # mu(6.2) = 0.4 -> p = 0.12; crisp 0
    days = srq2_change.pattern_days(_annotated([("1", 8.0, 6.0, short),
                                                ("2", 8.0, 6.0, above)]))  # fmt: skip
    v = srq2_change.verdicts(days, ChangeMissed(), CONFIG).set_index("pattern")
    a, b = v.loc["S52#2500>IR35#1@8"], v.loc["S52#2501>IR35#2@8"]
    assert (a["crisp"], a["fuzzy"]) == ("at_risk", "safe") and a["p_miss"] == pytest.approx(0.06)
    assert (b["crisp"], b["fuzzy"]) == ("safe", "at_risk") and b["p_miss"] == pytest.approx(0.12)
    assert srq2_change._direction(v.reset_index()) == {"n_fuzzy_more_cautious": 1,
                                                       "n_fuzzy_more_lenient": 1}  # fmt: skip


def test_planned_time_does_not_change_missed():
    gaps = [5.5] * 3 + [9.0] * 7
    p6 = srq2_change.verdicts(srq2_change.pattern_days(_annotated([("1", 9.0, 6.0, gaps)])),
                              ChangeMissed(), CONFIG)  # fmt: skip
    p15 = srq2_change.verdicts(srq2_change.pattern_days(_annotated([("1", 15.0, 6.0, gaps)])),
                               ChangeMissed(), CONFIG)  # fmt: skip
    assert p6["p_miss"].iloc[0] == pytest.approx(p15["p_miss"].iloc[0]) == pytest.approx(0.225)


def test_cancelled_days_left_out_or_missed_and_min_days():
    days = srq2_change.pattern_days(_annotated([("1", 8.0, 6.0, [8.0] * 11)], cancelled_last=True))
    assert days["cancelled"].sum() == 1 and np.isneginf(days["change"]).sum() == 1
    left = srq2_change.verdicts(days, ChangeMissed(), CONFIG)
    assert left.iloc[0]["n_days"] == 10 and left.iloc[0]["n_cancelled"] == 1
    assert left.iloc[0]["p_miss"] == 0.0
    missed = srq2_change.verdicts(days, ChangeMissed(), CONFIG, cancelled_as_missed=True)
    assert missed.iloc[0]["p_miss"] == pytest.approx(1 / 11)
    assert srq2_change.verdicts(days, ChangeMissed(), CONFIG, min_days=11).empty


def test_h22c_groups_by_spare(monkeypatch, tmp_path):
    patterns = [(str(i), 6.0 + b, 6.0, [5.5] * 3 + [6.0 + b] * 7)
                for i, b in enumerate([0, 0, 1, 2, 4, 5])]  # fmt: skip
    days = srq2_change.pattern_days(_annotated(patterns))
    v = srq2_change.verdicts(days, ChangeMissed(), CONFIG)
    study = srq2_change._Study(days, ChangeMissed(), CONFIG, 10, v)
    ctx = _ctx(tmp_path)
    ctx.cache["srq2_change"] = study
    r = srq2_change.h22c(ctx)
    assert r.details["small"]["n"] == 3 and r.details["large"]["n"] == 2
    assert r.details["n_between"] == 1
    assert r.point == pytest.approx(r.details["flip_rate_small"] - r.details["flip_rate_large"])
    h = srq2_change.h21c(ctx)
    assert h.details["n_patterns"] == 6
    assert sum(sum(row.values()) for row in h.details["flip_matrix"].values()) == 6


# ---------------------------------------------------------------------------- fixture


def test_h21c_h22c_and_tables_on_the_fixture(tmp_path):
    ctx = _ctx(tmp_path)
    r = srq2_change.h21c(ctx)
    assert r.details["n_patterns"] > 0 and r.details["min_days"] == srq2_change.SAMPLE_MIN_DAYS
    assert 0.0 <= r.point <= 1.0 and r.ci_low <= r.point <= r.ci_high
    srq2_change.h22c(ctx)
    patterns = srq2_change.patterns_table(ctx).rows
    assert len(patterns) == r.details["n_patterns"]
    assert {"p_crisp", "p_miss", "crisp", "fuzzy", "flipped", "spare"} <= set(patterns[0])
    sens = srq2_change.sensitivity_table(ctx).rows
    assert [x["cancelled_days"] for x in sens] == ["left out", "missed"]
    sweep = srq2_change.sweep_table(ctx).rows
    assert [x["width_min"] for x in sweep] == [0.5, 1.0, 2.0]
    assert sum(x["is_rule"] for x in sweep) == 1
    rule = next(x for x in sweep if x["is_rule"])
    assert rule["flip_rate"] == pytest.approx(r.point)
    cuts = srq2_change.cutpoints_table(ctx).rows
    assert len(cuts) == 3 and sum(x["is_registered"] for x in cuts) == 1
    registered = next(x for x in cuts if x["is_registered"])
    assert registered["flip_rate"] == pytest.approx(r.point)  # argmax = the crisp cut points
    assert {"train_vs_fuzzy", "train_vs_crisp"} <= set(r.details)
    assert r.details["membership"] == {"width_min": 1.0}


def test_deterministic(tmp_path):
    a = srq2_change.patterns_table(_ctx(tmp_path / "a")).rows
    b = srq2_change.patterns_table(_ctx(tmp_path / "b")).rows
    assert a == b
