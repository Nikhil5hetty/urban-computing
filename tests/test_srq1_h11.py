"""UC-075 / UC-077 / D-032 (R2): SRQ1 revision H1.1 (id H11), citizen-relative quality."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from tests import factories
from urban_computing.evaluation import srq1_h11
from urban_computing.evaluation.registry import Context, Result
from urban_computing.evaluation.run import run, verdict
from urban_computing.fuzzy import quality
from urban_computing.fuzzy.evidence import INTERVALS, evidence_interval, passes_evidence
from urban_computing.fuzzy.truth import truth_restricted, truth_simple
from urban_computing.fuzzy.vocabulary import load_vocabulary

ROOT = Path(__file__).resolve().parents[1]
SPECS = {
    h["id"]: h for h in yaml.safe_load((ROOT / "eval/hypotheses.yaml").read_text())["hypotheses"]
}
VOCAB = load_vocabulary(ROOT / "config/vocabulary.yaml")
FIRST, SECOND = date(2026, 10, 5), date(2026, 10, 20)  # a Monday in each half


def _config() -> dict:
    return yaml.safe_load((ROOT / "config/study.yaml").read_text(encoding="utf-8"))


def _ctx(arrivals: pd.DataFrame, config: dict | None = None, seed: int = 7) -> Context:
    ctx = Context(config or _config(), False, {"vocabulary": str(ROOT / "config/vocabulary.yaml")},
                  seed)  # fmt: skip
    ctx.cache["i4_tables"] = (arrivals, None, None)
    return ctx


def _line(delays, *, line="S7", operator="BLS", product="S", day=FIRST, bands=None,
          journeys=None, **kw) -> pd.DataFrame:  # fmt: skip
    df = factories.arrivals(list(delays), operating_day=day, line=line, operator_abbr=operator,
                            product=product, every_min=1, **kw)  # fmt: skip
    if bands is not None:
        df["time_band"] = list(bands)
    df["journey_id"] = [f"{operator}-{line}-{j}" for j in (journeys or range(len(df)))]
    return df


def _rows(ctx: Context) -> list[dict]:
    return srq1_h11.summaries_table(ctx).rows


def _all_rows(ctx: Context) -> list[dict]:
    """Rows with the hidden per-interval fields (`_holds`, `_binding`)."""
    return srq1_h11._summaries(ctx, "line")["rows"]


def _find(rows, key, restriction="", word="on_time", q="most", half="first"):
    hits = [r for r in rows if r["segment_key"] == key and r["restriction"] == restriction
            and r["summarizer"].endswith(":" + word) and r["quantifier"] == q
            and r["half"] == half]  # fmt: skip
    assert len(hits) == 1, (key, restriction, word, q, half, hits)
    return hits[0]


# ----------------------------------------------------------------- 1. segment-relative C


def test_coverage_is_relative_to_the_line_not_the_network():
    # S7 is 1 % of the network (20 of 2000 rows); evening holds 50 % of S7.
    s7 = _line([0.0] * 20, bands=["evening"] * 10 + ["morning_peak"] * 10)
    ic1 = _line([0.0] * 1980, line="IC1", operator="SBB", product="IC")
    arrivals = pd.concat([s7, ic1], ignore_index=True)
    row = _find(_rows(_ctx(arrivals)), "BLS/S/S7", "time_band=evening")
    assert row["coverage"] == 1.0 and row["r_share"] == 0.5

    mining = _config()["mining"]
    on_time = VOCAB.summarizers["arrival_delay_minutes"]["on_time"]
    net_mask = ((arrivals["line"] == "S7") & (arrivals["time_band"] == "evening")).to_numpy()
    network_c = quality.coverage(net_mask.astype(float), on_time(arrivals["delay_min"]), mining)
    assert network_c == 0.0  # i_C = 10 / 2000 = 0.005 < r1


# ----------------------------------------------------------------- engine cross-check


@pytest.fixture
def mixed_arrivals():
    rng = np.random.default_rng(3)
    frames = []
    for day in (FIRST, SECOND):
        for line, op, prod, n_runs, scale in (("S7", "BLS", "S", 40, 2.0),
                                              ("IC1", "SBB", "IC", 60, 4.0)):  # fmt: skip
            stops = 4  # one train run arrives at 4 stops: 4 rows per cluster
            delays = np.round(rng.exponential(scale, n_runs * stops), 1)
            bands = rng.choice(["morning_peak", "midday", "evening", "night"], n_runs * stops)
            journeys = np.repeat(np.arange(n_runs), stops)
            frames.append(_line(delays, line=line, operator=op, product=prod, day=day,
                                bands=bands, journeys=list(journeys)))  # fmt: skip
    arrivals = pd.concat(frames, ignore_index=True)
    arrivals.loc[[3, 50], "delay_min"] = np.nan  # missing delays are dropped row-wise
    return arrivals


def test_vectorised_values_equal_the_truth_coverage_and_evidence_engines(mixed_arrivals):
    ctx = _ctx(mixed_arrivals)
    config = ctx.config
    rows = _all_rows(ctx)
    assert rows
    mining = config["mining"]
    assert mining["evidence_interval"] == "cr1_t"  # D-032 R2
    for r in rows:
        seg = mixed_arrivals.loc[
            (mixed_arrivals["half"] == r["half"])
            & (
                mixed_arrivals[["operator_abbr", "product", "line"]].agg("/".join, axis=1)
                == r["segment_key"]
            )  # fmt: skip
        ]
        word = r["summarizer"].split(":", 1)[1]
        mu_s = VOCAB.summarizers["arrival_delay_minutes"][word](seg["delay_min"].to_numpy())
        q = VOCAB.quantifiers["core"][r["quantifier"]]
        if r["restriction"]:
            fam, val = r["restriction"].split("=", 1)
            if fam == "time_band":
                mask = (seg["time_band"] == val).to_numpy()
            else:
                days = srq1_h11.weekday_group_masks(seg)[r["restriction"]] > 0
                mask = np.asarray(days)
            mu_r = mask.astype(float)
            truth = truth_restricted(mu_r, mu_s, q, config["mining"]["tnorm"])
            cov = quality.coverage(mu_r, mu_s, config["mining"])
        else:
            mask = np.ones(len(seg), bool)
            truth, cov = truth_simple(mu_s, q), 1.0
        clusters = (seg["operating_day"].astype(str) + "|" + seg["journey_id"]).to_numpy()[mask]
        ev = evidence_interval(mu_s[mask], clusters, q, mining["evidence_ci_level"],
                               mining["evidence_interval"])  # fmt: skip
        for m in INTERVALS:  # every interval of the same pass equals the scalar engine
            ev_m = evidence_interval(mu_s[mask], clusters, q, mining["evidence_ci_level"], m)
            assert r["_holds"][m] == passes_evidence(ev_m["n_clusters"], ev_m["v_low"], 0.6), m
        assert r["holds_wilson_hull"] == r["_holds"]["wilson_hull"]
        assert r["holds"] == r["_holds"]["cr1_t"]
        assert r["zero_variation"] == ev["zero_variation"]
        assert r["truth"] == pytest.approx(truth, abs=1e-12)
        assert r["coverage"] == pytest.approx(cov, abs=1e-12)
        assert r["n_clusters"] == ev["n_clusters"]
        for mine, ref in (("p_hat", "p_hat"), ("ci_lo", "lo"), ("ci_hi", "hi"),
                          ("v_low", "v_low")):  # fmt: skip
            assert r[mine] == pytest.approx(ev[ref], abs=1e-9), (mine, r)


def test_holds_is_validity_and_evidence_and_coverage_is_only_reported(mixed_arrivals):
    ctx = _ctx(mixed_arrivals)
    beta = ctx.config["mining"]["beta"]
    rows = _rows(ctx)
    for r in rows:
        assert r["truth"] >= beta
        assert r["coverage_ok"] == (r["coverage"] >= 0.5)
        assert r["evidence"] == (r["n_clusters"] >= 2 and r["v_low"] >= beta)
        assert r["holds"] == r["evidence"]  # coverage is not a gate (D-032 revision)
        assert r["fail_reason"] == ("" if r["holds"] else "evidence")
        assert "relevance" not in r
        assert not any(k.startswith("_") for k in r)
    result = srq1_h11.h11(ctx)
    d = result.details
    assert d["n_valid"] == d["n_hold"] + d["n_fail_evidence"]
    assert d["n_line_segments"] == 4 and d["n_lines"] == 2  # 2 lines x 2 halves
    assert sum(v["n_valid"] for v in d["by_half"].values()) == d["n_valid"]
    assert sum(v["n_valid"] for v in d["by_protoform"].values()) == d["n_valid"]
    assert set(d["secondary"]) == {"operator", "canton"}
    assert sum(v["n_valid"] for v in d["by_quantifier"].values()) == d["n_valid"]
    assert len(d["examples_hold"]) <= 10 and len(d["examples_fail"]) <= 10
    assert [e["n"] for e in d["examples_hold"]] == sorted(
        (e["n"] for e in d["examples_hold"]), reverse=True)  # fmt: skip
    assert all(e["fail_reason"] == "evidence" for e in d["examples_fail"])
    assert result.point == pytest.approx(d["n_hold"] / d["n_valid"])

    # Coverage within the line, reported overall and by quantifier.
    assert d["n_valid_coverage_ok"] == sum(r["coverage_ok"] for r in rows)
    hold = [r for r in rows if r["holds"]]
    assert d["n_hold_coverage_ok"] == sum(r["coverage_ok"] for r in hold)
    assert d["share_hold_coverage_ok"] == pytest.approx(d["n_hold_coverage_ok"] / len(hold))
    by_q = d["by_quantifier_coverage"]
    assert set(by_q) == {"few", "about_half", "most"}
    for q, counts in by_q.items():
        sub = [r for r in rows if r["quantifier"] == q]
        sub_hold = [r for r in sub if r["holds"]]
        assert counts["n_valid"] == len(sub) and counts["n_hold"] == len(sub_hold)
        assert counts["n_valid_coverage_ok"] == sum(r["coverage_ok"] for r in sub)
        expected = sum(r["coverage_ok"] for r in sub_hold) / len(sub_hold) if sub_hold else None
        assert counts["share_hold_coverage_ok"] == pytest.approx(expected)


def test_valid_restricted_few_summary_with_zero_coverage_holds():
    # 1000 on-time train runs at midday: "Few of the S7 arrivals at midday are late" has
    # p̂ = 0 (a narrow CI inside the plateau of "few") but i_C = 0, so C = 0.
    s7 = _line([0.0] * 1000, bands=["midday"] * 1000)
    row = _find(_rows(_ctx(s7)), "BLS/S/S7", "time_band=midday", word="late", q="few")
    assert row["coverage"] == 0.0 and not row["coverage_ok"]
    assert row["ci_hi"] < 0.01 and row["v_low"] == 1.0
    assert row["holds"] and row["fail_reason"] == ""


def test_evidence_fails_for_a_valid_summary_with_few_train_runs():
    # S7: 10 runs, 8 on time: p̂ = 0.8 is "most" at the point (v = 0.86) but the CI is wide.
    s7 = _line([0.0] * 8 + [6.0] * 2, bands=["midday"] * 10)
    row = _find(_rows(_ctx(s7)), "BLS/S/S7")
    assert row["truth"] >= 0.6 and row["coverage"] == 1.0
    assert row["v_low"] < 0.6 and row["fail_reason"] == "evidence" and not row["holds"]


def test_day_clusters_give_intervals_at_least_as_wide_as_train_runs():
    # 10 days x 20 runs; on 4 days every train is very late (a disruption), else on time.
    frames = [
        _line([12.0 if d in (1, 4, 7, 9) else 0.0] * 20, day=date(2026, 10, d + 1),
              bands=["midday"] * 20)
        for d in range(10)
    ]  # fmt: skip
    arrivals = pd.concat(frames, ignore_index=True)
    by_run = _find(_rows(_ctx(arrivals)), "BLS/S/S7", q="about_half", word="very_late")
    config = _config()
    config["mining"]["evidence_cluster"] = ["operating_day"]
    by_day = _find(_rows(_ctx(arrivals, config)), "BLS/S/S7", q="about_half", word="very_late")
    assert config["mining"]["evidence_cluster"] != _config()["mining"]["evidence_cluster"]
    assert (by_run["n_clusters"], by_day["n_clusters"]) == (200, 10)
    assert by_day["p_hat"] == by_run["p_hat"] == pytest.approx(0.4)
    assert by_day["ci_hi"] - by_day["ci_lo"] >= by_run["ci_hi"] - by_run["ci_lo"]
    assert by_day["ci_hi"] - by_day["ci_lo"] > 2 * (by_run["ci_hi"] - by_run["ci_lo"])


# ----------------------------------------------------------------- vocabulary gap


def test_vocabulary_gap_count_matches_a_hand_built_example():
    # One line, one half, all rows Monday midday: 4 restrictions with data (none, midday,
    # weekday, monday) x 4 delay words = 16 cells. 7 on time (0 min), 3 very late (12 min):
    # on_time p = 0.7 -> few 0, about_half 0, most 0.57 < β: gap.
    # very_late p = 0.3 -> few 0.2, about_half 0: gap.
    # slightly_late and late p = 0 -> few 1: no gap.
    s7 = _line([0.0] * 7 + [12.0] * 3, bands=["midday"] * 10)
    d = srq1_h11.h11(_ctx(s7)).details
    assert d["n_cells"] == 16
    assert d["n_gap_by_word"] == {"on_time": 4, "slightly_late": 0, "late": 0, "very_late": 4}
    assert d["n_gap_total"] == 8


# ----------------------------------------------------------------- 4. structural bound


def test_structural_restrictions_are_counted_and_never_coverage_ok():
    # 5 of 100 S7 arrivals are at night: |R| / n_segment = 5 % < (r1 + r2)/2 = 8.5 %.
    s7 = _line([0.0] * 100, bands=["night"] * 5 + ["midday"] * 95)
    ctx = _ctx(s7)
    rows = _rows(ctx)
    night = _find(rows, "BLS/S/S7", "time_band=night")
    assert night["structural"] and night["r_share"] == 0.05
    assert night["coverage"] < 0.5 and not night["coverage_ok"]
    structural = [r for r in rows if r["structural"]]
    assert structural and not any(r["coverage_ok"] for r in structural)
    d = srq1_h11.h11(ctx).details
    assert d["n_structural"] == len(structural)
    assert d["n_structural_hold"] == sum(r["holds"] for r in structural)
    assert d["settings"]["structural_share"] == pytest.approx(0.085)
    assert _find(rows, "BLS/S/S7", "time_band=midday")["holds"]  # 95 % of the line


# ----------------------------------------------------------------- 5. line key


def test_same_line_label_under_two_operators_gives_two_segments():
    sbb = _line([0.0] * 40, line="S1", operator="SBB")
    bls = _line([12.0] * 40, line="S1", operator="BLS")
    arrivals = pd.concat([sbb, bls], ignore_index=True)
    ctx = _ctx(arrivals)
    rows = _rows(ctx)
    assert {r["segment_key"] for r in rows} == {"SBB/S/S1", "BLS/S/S1"}
    assert _find(rows, "SBB/S/S1")["n"] == 40
    assert _find(rows, "BLS/S/S1", word="very_late")["n"] == 40
    assert _find(rows, "SBB/S/S1")["sentence"] == "Most of the SBB S1 arrivals are on time."
    assert srq1_h11.multi_operator_labels(arrivals) == ["S1"]
    assert srq1_h11.h11(ctx).details["n_line_labels_multi_operator"] == 1


def test_rows_without_a_complete_line_key_are_left_out_and_counted():
    ok = _line([0.0] * 10)
    blank = _line([0.0] * 3, line="  ")
    d = srq1_h11.h11(_ctx(pd.concat([ok, blank], ignore_index=True))).details
    assert d["n_rows_without_line_key"] == 3 and d["n_line_segments"] == 1


# ----------------------------------------------------------------- 6. verdict rules


@pytest.mark.parametrize(
    ("point", "ci_low", "expected"),
    [
        (0.6, 0.45, "supported"),
        (0.5, 0.4, "supported"),  # both bounds inclusive
        (0.6, 0.39, "inconclusive"),
        (0.4, 0.3, "inconclusive"),
        (0.25, 0.1, "inconclusive"),
        (0.2, 0.1, "not_supported"),
        (None, None, "inconclusive"),
    ],
)
def test_h11_verdict_rules(point, ci_low, expected):
    spec = SPECS["H11"]
    assert spec["post_hoc"] is True and spec["decision"] == "D-032" and spec["rq"] == "SRQ1"
    assert verdict(spec, Result(point=point, ci_low=ci_low, ci_high=None)) == expected


# ----------------------------------------------------------------- 8. bootstrap


def test_bootstrap_ci_is_deterministic_and_resamples_lines(mixed_arrivals):
    first = srq1_h11.h11(_ctx(mixed_arrivals, seed=11))
    again = srq1_h11.h11(_ctx(mixed_arrivals, seed=11))
    assert (first.ci_low, first.ci_high) == (again.ci_low, again.ci_high)
    assert first.ci_low <= first.point <= first.ci_high

    valid, hold = np.array([10, 20, 5, 8]), np.array([10, 2, 5, 0])
    a = srq1_h11.cluster_bootstrap(valid, hold, 500, seed=1)
    assert a == srq1_h11.cluster_bootstrap(valid, hold, 500, seed=1)
    assert a != srq1_h11.cluster_bootstrap(valid, hold, 500, seed=2)
    assert srq1_h11.cluster_bootstrap(np.array([4]), np.array([3]), 50, 1) == (0.75, 0.75)
    assert srq1_h11.cluster_bootstrap(np.array([]), np.array([]), 50, 1) == (None, None)


def test_no_valid_summaries_give_no_estimate():
    s7 = _line([0.0, 6.0, 12.0, 1.5, 4.0])  # mixed: few words valid
    result = srq1_h11.h11(_ctx(s7.iloc[:0]))
    assert result.point is None and result.ci_low is None
    assert verdict(SPECS["H11"], result) == "inconclusive"


# ----------------------------------------------------------------- 7. regression (fixture)

# Snapshot of the sample run (`make eval-sample`) on main at 0674c32, before UC-075:
# H1a–H1c entries of results.json and the SRQ1 / baseline tables, and the ablation rows
# other than H11 (canonical JSON, floats to 10 significant digits, SHA-256).
BEFORE = {
    "H1a": "c9e6e34915ba8d0b95164b9830d5a0d6756ac34c3b56c99ece4e635bbfb12305",
    "H1b": "d473adbfa3cbee1541390a08c06bc3b996f3b99dd6a544869da7f5f7ef9a013e",
    "H1c": "0564a7248509191efa2e82b446fa9f37ba12cc8a76b0502f0c2b9a848c22606c",
    "baseline_pincay": "0889310d2100d7c4c359e7df83cc23c2c96d99f0e678eb86a7f24fdcb2e013c8",
    "baseline_pincay_first": "0889310d2100d7c4c359e7df83cc23c2c96d99f0e678eb86a7f24fdcb2e013c8",
    "baseline_pincay_second": "627ac17c78d447430bdde538db82905f193da5b8b2c3629a745e768831932e9a",
    "srq1_coverage_breakdown": "20b735babac3f86f5640985b308bd0b0acad44f9778699f8d483cf6e44b47b8a",
    "srq1_masking_cases": "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945",
    "ablations": "00b80424abc3e7dd283c584286c29ec69f359ce3b7d3362531bf1816e02fef24",
}
# UC-077 (D-032 R2): H2a–H3c of the sample run on main at 8a072a2, before R2.
# UC-103 (D-041) drew eval/questions*.jsonl again from the 13 weeks; the sample run's SRQ2
# reads eval/questions.jsonl, so only its SRQ2 entries changed. Before updating them the
# old values were confirmed with the October question files of 4d049ed (code unchanged).
# Updated: the H2a/H2b ablation rows, H2a and H2b.
BEFORE_SRQ23 = {
    "H2a": "4a31154afefacf55e0cfae0c1f8ad429845340441f812ed2190678bf20a5583d",
    "H2b": "8bed0688dd901af81f343ad152d9d6d8367d17fae75e398f5edaccfd11d6b621",
    "H3a": "6ce43594889e955fb2461a82a351a3c6fd2136529e08247128d085703b7d3895",
    "H3b": "7b0e17a53db162c4dc482d7218b2cbf078bdf5c8954abeb51d6caed95b76a414",
    "H3c": "f19cc6bbf32d567cf810a6eb14987e7488cb8700da8dc2d5548497b3a8c6379b",
}
# H11 of the same run under the registered wilson_hull rule (UC-075), and its
# evidence_cluster = operating_day ablation value.
BEFORE_H11 = {"point": 0.1276595744680851, "ci_low": 0.0, "ci_high": 0.3, "n_valid": 47,
              "n_hold": 6, "days_wilson_hull": 0.0}  # fmt: skip


def _round(x):
    if isinstance(x, float):
        return float(f"{x:.10g}")
    if isinstance(x, dict):
        return {k: _round(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_round(v) for v in x]
    if isinstance(x, str):
        try:
            return f"{float(x):.10g}"
        except ValueError:
            return x
    return x


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(_round(obj), sort_keys=True).encode()).hexdigest()


def _csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


@pytest.fixture(scope="module")
def sample_run(tmp_path_factory):
    workspace = tmp_path_factory.mktemp("h11_sample")
    for directory in ("config", "eval", "tests/fixtures"):
        shutil.copytree(ROOT / directory, workspace / directory)
    cwd = os.getcwd()
    os.chdir(workspace)
    try:
        results = run(Path("config/study.yaml"), sample=True)
    finally:
        os.chdir(cwd)
    return workspace, results


def test_existing_srq1_baseline_and_ablation_outputs_are_unchanged(sample_run):
    workspace, results = sample_run
    tables = workspace / "results" / "tables"
    after = {h: _digest(results["hypotheses"][h]) for h in ("H1a", "H1b", "H1c")}
    for name in ("baseline_pincay", "baseline_pincay_first", "baseline_pincay_second",
                 "srq1_coverage_breakdown", "srq1_masking_cases"):  # fmt: skip
        after[name] = _digest(_csv(tables / f"{name}.csv"))
    ablation_rows = _csv(tables / "ablations.csv")
    later = ("H11", "H31", "H32", "H33")  # post-hoc rows added after the digest (D-032, D-034)
    after["ablations"] = _digest([r for r in ablation_rows if r["hypothesis"] not in later])
    assert after == BEFORE
    assert {h: _digest(results["hypotheses"][h]) for h in BEFORE_SRQ23} == BEFORE_SRQ23


def test_sample_run_reports_h11_and_its_ablations(sample_run):
    workspace, results = sample_run
    h11 = results["hypotheses"]["H11"]
    assert h11["verdict"] == "blocked_by_invariant"  # the fixture fails I5 by design
    assert h11["details"]["n_valid"] > 0
    tables = workspace / "results" / "tables"
    assert results["tables"]["srq1_h11_summaries"] == "tables/srq1_h11_summaries.csv"
    assert {r["segment_family"] for r in _csv(tables / "srq1_h11_runtime.csv")} == {
        "line", "operator", "canton"}  # fmt: skip
    assert "runtime_s" not in json.dumps(h11)  # results.json stays deterministic
    rows = [r for r in _csv(tables / "ablations.csv") if r["hypothesis"] == "H11"]
    assert {(r["ablation"], r["setting"]) for r in rows} == {
        ("beta", "0.5"), ("beta", "0.7"), ("coverage_r2", "0.1"), ("coverage_r2", "0.2"),
        ("delay_breakpoints", "-1"), ("delay_breakpoints", "+1"),
        ("evidence_ci_level", "0.9"), ("evidence_ci_level", "0.99"),
        ("delay_words_3", "merged_late"), ("evidence_cluster", "operating_day"),
        ("evidence_interval", "wilson_hull"),  # UC-077: the registered Batch E rule
    }  # fmt: skip
    old = next(r for r in rows if r["ablation"] == "evidence_interval")
    assert float(old["value"]) == pytest.approx(BEFORE_H11["point"], abs=1e-12)


def test_registered_wilson_hull_reproduces_the_uc075_value_on_the_fixture(sample_run):
    """Test 4 (UC-077): the Batch E rule computed in the same run equals H11 before R2."""
    _, results = sample_run
    reg = results["hypotheses"]["H11"]["details"]["registered_wilson_hull"]
    assert reg["interval"] == "wilson_hull"
    for key in ("point", "ci_low", "ci_high", "n_valid", "n_hold"):
        assert reg[key] == pytest.approx(BEFORE_H11[key], abs=1e-12), key
    assert reg["verdict"] == "not_supported"  # decision rule only (no invariant gate)


def test_interval_diagnostic_a_equals_the_registered_result(sample_run):
    """Test 5 (UC-077): diagnostic (a) = details.registered_wilson_hull.point, and the day
    clustering under (a) equals the UC-075 evidence_cluster ablation value."""
    workspace, results = sample_run
    assert results["tables"]["srq1_h11_interval_diagnostic"] == (
        "tables/srq1_h11_interval_diagnostic.csv")  # fmt: skip
    diag = _csv(workspace / "results" / "tables" / "srq1_h11_interval_diagnostic.csv")

    def share(clustering, interval, subset="all"):
        (row,) = [r for r in diag if (r["clustering"], r["interval"], r["measure"], r["subset"])
                  == (clustering, interval, "share_hold", subset)]  # fmt: skip
        return float(row["value"])

    h11 = results["hypotheses"]["H11"]
    assert share("train_runs", "wilson_hull") == pytest.approx(
        h11["details"]["registered_wilson_hull"]["point"], abs=1e-12)  # fmt: skip
    assert share("train_runs", "cr1_t") == pytest.approx(h11["point"], abs=1e-12)
    assert share("days", "wilson_hull") == pytest.approx(BEFORE_H11["days_wilson_hull"], abs=1e-12)


# ----------------------------------------------------------------- UC-077: cr1_t (D-032 R2)


def test_fourteen_similar_days_hold_under_cr1_t_but_not_under_the_wilson_hull():
    """Test 3 (UC-077): day clusters (G = 14) with similar shares of late trains."""
    late = [2, 3, 2, 3, 2, 2, 3, 2, 3, 2, 2, 3, 2, 3]
    frames = [_line([6.0] * k + [0.0] * (50 - k), day=date(2026, 10, 1 + d),
                    bands=["midday"] * 50) for d, k in enumerate(late)]  # fmt: skip
    config = _config()
    config["mining"]["evidence_cluster"] = ["operating_day"]
    ctx = _ctx(pd.concat(frames, ignore_index=True), config)
    (row,) = [r for r in _all_rows(ctx) if r["half"] == "first" and r["restriction"] == ""
              and r["summarizer"].endswith(":late") and r["quantifier"] == "few"]  # fmt: skip
    assert row["n_clusters"] == 14 and row["truth"] == 1.0
    assert row["holds"] and row["_holds"]["cr1_t"]
    assert not row["holds_wilson_hull"] and row["_binding"] == "wilson"


def test_interval_setting_switches_the_headline_rule(mixed_arrivals):
    ctx = _ctx(mixed_arrivals)
    new = srq1_h11.h11(ctx)
    config = _config()
    config["mining"]["evidence_interval"] = "wilson_hull"
    old = srq1_h11.h11(_ctx(mixed_arrivals, config))
    reg = new.details["registered_wilson_hull"]
    assert (old.point, old.ci_low, old.ci_high) == (reg["point"], reg["ci_low"], reg["ci_high"])
    assert new.details["settings"]["evidence_interval"] == "cr1_t"
    assert old.details["settings"]["evidence_interval"] == "wilson_hull"
    config["mining"]["evidence_interval"] = "bootstrap"
    with pytest.raises(ValueError):
        srq1_h11.h11(_ctx(mixed_arrivals, config))


def test_interval_diagnostic_table_is_consistent(mixed_arrivals):
    ctx = _ctx(mixed_arrivals)
    diag = srq1_h11.interval_diagnostic_table(ctx).rows
    assert {r["clustering"] for r in diag} == {"train_runs", "days"}
    assert "verdict" not in diag[0]
    for name, cols in srq1_h11.DIAGNOSTIC_CLUSTERINGS.items():
        rows = srq1_h11._summaries(ctx, "line", cols)["rows"]
        sub = [r for r in diag if r["clustering"] == name]
        shares = {(r["interval"], r["subset"]): r for r in sub if r["measure"] == "share_hold"}
        assert {i for i, _ in shares} == set(srq1_h11.DIAGNOSTIC_INTERVALS)
        for interval in srq1_h11.DIAGNOSTIC_INTERVALS:
            total = shares[(interval, "all")]
            assert total["n"] == len(rows)
            assert total["k"] == sum(r["_holds"][interval] for r in rows)
            assert total["k"] == sum(shares[(interval, q)]["k"] for q in ("few", "about_half",
                                                                         "most"))  # fmt: skip
        binding = [r for r in sub if r["measure"] == "binding_side"]
        n_fail = sum(not r["_holds"]["wilson_hull"] for r in rows)
        assert {r["n"] for r in binding} == {n_fail}
        assert sum(r["k"] for r in binding) == n_fail
        g = {r["subset"]: r["value"] for r in sub if r["measure"] == "clusters_per_summary"}
        assert g["min"] <= g["median"] <= g["max"]
        guards = {r["subset"]: r for r in sub if r["measure"] == "zero_variation_guard"}
        assert set(guards) == {"all", "p_hat_0_or_1", "p_hat_other"}
        assert guards["all"]["k"] == sum(r["zero_variation"] for r in rows)
        # UC-078: the split by p̂ adds up to the total fallback count.
        assert guards["p_hat_0_or_1"]["k"] + guards["p_hat_other"]["k"] == guards["all"]["k"]
        assert guards["p_hat_0_or_1"]["k"] == sum(
            r["zero_variation"] and r["p_hat"] in (0.0, 1.0) for r in rows
        )
        assert {g["n"] for g in guards.values()} == {len(rows)}
    days_g = [r["value"] for r in diag if r["clustering"] == "days" and r["subset"] == "max"
              and r["measure"] == "clusters_per_summary"]  # fmt: skip
    assert days_g == [1.0]  # mixed_arrivals: one day per half
