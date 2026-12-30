"""Descriptive checks next to SRQ2 (small hand-made patterns and the fixture)."""

from __future__ import annotations

import copy
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from tests.factories import sample_context as _ctx
from tests.test_srq2 import CONFIG, _annotated
from urban_computing.evaluation import srq2
from urban_computing.evaluation import srq2_checks as checks
from urban_computing.fuzzy.change import ChangeMissed
from urban_computing.fuzzy.evidence import evidence_interval
from urban_computing.fuzzy.vocabulary import Trapezoid

MISSED = ChangeMissed()


def _firm(patterns, **kw):
    days = srq2.pattern_days(_annotated(patterns, **kw))
    f = checks.firmness(days, srq2.verdicts(days, MISSED, CONFIG), MISSED, CONFIG)
    return f.set_index(f["pattern"].str.extract(r">IR35#(\d+)@")[0])


def test_firmness_interval_is_the_evidence_interval_with_days_as_clusters():
    gaps = [5.0] * 4 + [6.0] * 2 + [9.0] * 14  # T = 6: mu 1 x4, 0.5 x2, 0 x14
    row = _firm([("1", 9.0, 6.0, gaps)]).loc["1"]
    mu = np.array([1.0] * 4 + [0.5] * 2 + [0.0] * 14)
    ci = evidence_interval(mu, np.arange(20), Trapezoid(0.0, 0.1, 0.9, 1.0), 0.95)
    assert row["p_miss"] == pytest.approx(0.25)
    assert (row["lo"], row["hi"]) == pytest.approx((ci["lo"], ci["hi"]))
    # one row per day: the usual t interval of a mean
    half = 2.093024 * mu.std(ddof=1) / np.sqrt(20)
    assert (row["lo"], row["hi"]) == pytest.approx((0.25 - half, 0.25 + half))
    assert row["fuzzy"] == "risky" and not row["firm"]


def test_firm_and_spanning_verdicts():
    f = _firm([
        ("1", 9.0, 6.0, [9.0] * 10),  # never short: 0 of 10 days, upper bound 31 %
        ("2", 9.0, 6.0, [9.0] * 48),  # 0 of 48 days, upper bound below 7.5 %
        ("3", 9.0, 6.0, [3.0] * 10),  # always short
        ("4", 9.0, 6.0, [3.0] * 5 + [9.0] * 6),  # risky, lower bound above safe
    ], cancelled_last=False)  # fmt: skip
    assert f["zero_variation"].tolist() == [True, True, True, False]
    assert f.loc["1", "hi"] == pytest.approx(1 - 0.025 ** (1 / 10))
    assert not f.loc["1", "firm"] and f.loc["1", "spans"]
    assert f.loc["2", "firm"] and f.loc["2", "fuzzy"] == "safe"
    assert f.loc["3", "firm"] and f.loc["3", "word_lo"] == "risky"
    assert not f.loc["4", "spans"] and f.loc["4", "word_lo"] == "at_risk"
    rows = {(r["subset"], r["day_type"], r["word"]): r
            for r in checks.firmness_groups(f.reset_index(drop=True))}  # fmt: skip
    total = rows[("all", "", "")]
    assert (total["n"], total["n_firm"], total["n_spans"]) == (4, 2, 1)
    short = ~f["firm"].astype(bool) & (f["p_miss"] == 0)
    assert total["n_open_no_shortfall"] == int(short.sum()) == 1
    assert rows[("all", "weekday", "safe")]["share_firm"] == 0.5
    assert rows[("all", "weekend", "")]["share_firm"] is None


def test_cancelled_days_do_not_count():
    row = _firm([("1", 9.0, 6.0, [9.0] * 11)], cancelled_last=True).loc["1"]
    assert row["n_days"] == 10 and row["hi"] == pytest.approx(1 - 0.025 ** (1 / 10))


def test_min_days_firmly_safe_solves_the_clopper_pearson_bound():
    n = checks.min_days_firmly_safe(CONFIG)
    cut = CONFIG["crisp_baseline"]["decision_thresholds"]["at_risk"]
    assert 1 - 0.025 ** (1 / n) < cut <= 1 - 0.025 ** (1 / (n - 1))


def _two_halves(first: list[float], second: list[float], pattern: str) -> pd.DataFrame:
    halves = CONFIG["data"]["halves"]
    frames = []
    for half, gaps in (("first", first), ("second", second)):
        a = _annotated([(pattern, 9.0, 6.0, gaps)])
        start = date.fromisoformat(str(halves[half][0]))
        a["operating_day"] = [start + timedelta(days=i) for i in range(len(gaps))]
        frames.append(a)
    return pd.concat(frames, ignore_index=True)


def test_carryover_compares_the_halves_of_the_config():
    days = srq2.pattern_days(pd.concat([
        _two_halves([9.0] * 10, [9.0] * 10, "1"),  # safe, safe
        _two_halves([9.0] * 10, [3.0] * 5 + [9.0] * 5, "2"),  # safe, risky
        _two_halves([9.0] * 10, [9.0] * 9, "3"),  # too few days in the second half
        _two_halves([6.0] * 2 + [9.0] * 8, [3.0] + [9.0] * 9, "4"),  # mu 0.5 x2: at risk twice
    ], ignore_index=True))  # fmt: skip
    x = checks.half_verdicts(days, MISSED, CONFIG, min_days=10)
    assert len(x) == 3
    rows = {r["rule"]: r for r in checks.carryover_rows(x)}
    assert rows["fuzzy"]["n"] == 3
    assert rows["fuzzy"]["share_same_word"] == pytest.approx(2 / 3)
    assert rows["crisp"]["share_same_word"] == pytest.approx(1 / 3)
    assert rows["fuzzy"]["share_most_common_word"] == pytest.approx(1 / 3)
    assert rows["fuzzy"]["share_word_equals_second_crisp"] == pytest.approx(2 / 3)
    assert rows["fuzzy"]["mae_second_crisp_share"] == pytest.approx(0.5 / 3)
    assert rows["crisp"]["mae_second_crisp_share"] == pytest.approx(0.6 / 3)
    matrix = {(r["rule"], r["first"]): r for r in checks.carryover_matrix(x)}
    safe = matrix[("fuzzy", "safe")]
    assert (safe["n"], safe["safe"], safe["risky"], safe["share_same_word"]) == (2, 1, 1, 0.5)
    assert matrix[("fuzzy", "risky")]["share_same_word"] is None


def test_halves_come_from_the_config():
    config = copy.deepcopy(CONFIG)
    config["data"]["halves"] = {"first": ["2026-10-01", "2026-10-10"],
                                "second": ["2026-10-11", "2026-10-20"]}  # fmt: skip
    days = srq2.pattern_days(_annotated([("1", 9.0, 6.0, [9.0] * 20)]))
    x = checks.half_verdicts(days, MISSED, config, min_days=10)
    assert x["n_days_first"].tolist() == x["n_days_second"].tolist() == [10]


def test_cluster_bootstrap_resamples_arriving_trains():
    v = pd.DataFrame({
        "hub": "Bern", "pattern": ["A#1>B#1@6", "A#1>B#2@6", "A#2>B#1@9", "A#2>B#3@9"],
        "flipped": [True, True, False, False], "spare": [0.0, 1.0, 3.0, 4.0],
    })  # fmt: skip
    share, diff = checks.cluster_bootstrap_srq2(v, 500, seed=1, alpha=0.05)
    assert share["n_clusters"] == 2 and share["point"] == 0.5 and diff["point"] == 1.0
    # the two patterns of a train move together: the share is 0, 1/2 or 1 in every resample
    assert (share["ci_low"], share["ci_high"]) == (0.0, 1.0)
    # resamples with one train only have no patterns in one of the groups and are left out
    assert (diff["ci_low"], diff["ci_high"]) == (1.0, 1.0)
    again = checks.cluster_bootstrap_srq2(v, 500, seed=1, alpha=0.05)
    assert again[0] == share


def test_tables_on_the_fixture(tmp_path):
    ctx = _ctx(tmp_path)
    n = srq2.h21(ctx).details["n_patterns"]
    rows = checks.firmness_table(ctx).rows
    assert rows[0]["n"] == n and 0 <= rows[0]["n_firm"] <= n
    cases = checks.firmness_cases_table(ctx).rows
    assert [r["case"] for r in cases] == ["min_days_firmly_safe"]
    assert [r["rule"] for r in checks.carryover_table(ctx).rows] == ["train", "crisp", "fuzzy"]
    assert len(checks.carryover_matrix_table(ctx).rows) == 9
    share, _ = checks.cluster_ci_table(ctx).rows
    assert share["n_patterns"] == n and share["n_resamples"] == 2000
