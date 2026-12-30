"""results.json -> paper/numbers.tex macros, and invariant I6 (no hard-coded numbers)."""

from __future__ import annotations

import csv
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper"
CONFIG = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


i6 = _load("check_paper_numbers")
exp = _load("export_paper_numbers")

SAMPLE = {
    "hypotheses": {
        "H11": {
            "value": 7.0,
            "status": "reported",
            "details": {"n_compared": 40, "n_cases_not_small_n": 5},
        },
        "H12": {"point": 0.62, "ci_low": 0.51, "ci_high": 0.71, "status": "reported"},
        "H21": {"point": 0.14, "ci_low": 0.1149, "ci_high": 0.172, "status": "reported"},
        "H22": {"point": 0.08, "p": 0.0004, "status": "reported"},
    },  # fmt: skip
    "invariants": {"I1": "pass", "I2": "pass", "I3": "pass", "I4": "pass", "I5": "pass"},
    "meta": {
        "git_sha": "14e3e7ab967f580cb7a7",
        "config_hash": "55393a4cc98ac948fcd7",
        "sample": True,
    },  # fmt: skip
    "tables": {},
}


def _macros(tex: str) -> dict[str, str]:
    return dict(re.findall(r"\\newcommand\{\\([A-Za-z]+)\}\{(.*)\}$", tex, re.MULTILINE))


def _render(results: dict) -> dict[str, str]:
    return _macros("\n".join(exp.render(results, CONFIG, None).lines))


def _write(tmp_path: Path, results: dict) -> Path:
    path = tmp_path / "results" / "results.json"
    path.parent.mkdir()
    path.write_text(json.dumps(results), encoding="utf-8")
    return path


# --------------------------------------------------------------------- macros


@pytest.mark.parametrize(
    "ident,base",
    [("H11", "Honeone"), ("H12", "Honetwo"), ("H21", "Htwoone"), ("H22", "Htwotwo"),
     ("I6", "Isix")],
)  # fmt: skip
def test_macro_names_derive_from_ids(ident, base):
    assert exp.macro_base(ident) == base


@pytest.mark.parametrize("bad", ["1H", "H-1", "H 1", ""])
def test_invalid_ids_raise(bad):
    with pytest.raises(ValueError):
        exp.macro_base(bad)


def test_every_hypothesis_and_invariant_gets_macros():
    spec = yaml.safe_load((ROOT / "eval" / "hypotheses.yaml").read_text())
    m = _render(exp.placeholder_results())
    for h in spec["hypotheses"]:
        base = exp.macro_base(h["id"])
        for suffix in ("Point", "CI", "P", "Value", "PointPct", "CIPct"):
            assert f"{base}{suffix}" in m
        assert f"{base}Verdict" not in m  # findings only, no verdict labels (D-048)
    for n in ("one", "two", "three", "four", "five"):
        assert f"I{n}Status" in m
    assert "ResultsBanner" in m and m["ResultsSample"] == "yes"


def test_values_from_sample_results():
    m = _render(SAMPLE)
    assert m["HoneoneValue"] == "7"
    assert m["HoneoneNCompared"] == "40"
    assert m["HtwoonePoint"] == "0.14"
    assert m["HtwotwoP"] == "$<$ 0.001"
    assert "Synthetic sample" in m["ResultsBanner"]
    assert m["ResultsGitSha"] == "14e3e7a"


def test_render_is_deterministic():
    assert exp.render(SAMPLE, CONFIG, None).lines == exp.render(SAMPLE, CONFIG, None).lines


def test_real_results_without_banner_and_missing_details_block_export(tmp_path, capsys):
    real = {**SAMPLE, "meta": {**SAMPLE["meta"], "sample": False}}
    assert _render(real)["ResultsBanner"] == ""
    out = tmp_path / "paper" / "numbers.tex"
    out.parent.mkdir()
    assert exp.export(_write(tmp_path, real), out) == 2  # SRQ2 tables are missing
    assert "missing" in capsys.readouterr().err
    assert not out.exists()


def test_failed_invariant_blocks_real_export_but_not_sample(tmp_path):
    out = tmp_path / "paper" / "numbers.tex"
    out.parent.mkdir()
    failed = {**SAMPLE, "invariants": {**SAMPLE["invariants"], "I4": "fail"}}
    real = {**failed, "meta": {**SAMPLE["meta"], "sample": False}}
    assert exp.export(_write(tmp_path, real), out) == 2
    assert not out.exists()
    (tmp_path / "results" / "results.json").write_text(json.dumps(failed))
    exp.export(tmp_path / "results" / "results.json", out)
    assert _macros(out.read_text())["IfourStatus"] == "fail"


QUALITY = """# Data-quality report

## Cumulative filters

| Filter | Before | After |
| --- | --- | --- |
| period | 1000 | 1000 |
| scope_products | 1000 | 200 |
| measurable_real_arrival | 200 | 100 |

## Arrival status by operator and product

| Operator | Product | Status | Rows | Share |
| --- | --- | --- | --- | --- |
| ES | Zug | REAL | 42 | 42.00% |
"""


def _evidence(line: str, half: str, quantifier: str, holds: bool, n_segment: int) -> dict:
    return {"segment_key": f"CJ/Zug/{line}", "half": half, "restriction_family": "none",
            "summarizer": "arrival_delay_minutes:on_time", "quantifier": quantifier,
            "n_segment": n_segment, "n_clusters": 10, "coverage_ok": True, "holds": holds,
            "holds_wilson_hull": False}  # fmt: skip


def _tables(tmp_path: Path, **tables: list[dict]) -> Path:
    for name, rows in tables.items():
        with (tmp_path / f"{name}.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    return tmp_path


def _with_details(i5: int = 100, **details: dict) -> dict:
    hyps = {k: {**v, "details": {**v.get("details", {}), **details.get(k, {})}}
            for k, v in SAMPLE["hypotheses"].items()}  # fmt: skip
    return {**SAMPLE, "hypotheses": hyps, "invariant_details": {"I5": {"arrivals": i5}}}


def test_filter_table_only_for_the_report_of_the_same_period(tmp_path):
    tables = _tables(tmp_path, srq1_evidence_summaries=[
        _evidence("R36", "first", "about_half", True, 50),
        _evidence("R36", "second", "about_half", False, 40)])  # fmt: skip
    results = _with_details(H12={"n_line_segments": 2, "n_rows_without_line_key": 0})
    sink = exp.render(results, CONFIG, tables, QUALITY)
    text, m = sink.tables["data_filters.tex"], _macros("\n".join(sink.lines))
    assert "\\label{tab:filters}" in text and "scope" not in text
    assert "Trains & \\num{200} & 20.0\\% \\\\" in text
    assert "Stop in Switzerland (SRQ1) & \\num{90} & 90.0\\% \\\\" in text
    assert m["RawRows"] == "1000" and m["SwissArrivals"] == "90"
    assert m["MeasuredShareESPct"] == "42\\%"
    # another period (or the sample): the committed report does not belong to these results
    other = exp.render({**results, "invariant_details": {"I5": {"arrivals": 7}}}, CONFIG,
                       tables, QUALITY)  # fmt: skip
    assert "\\num{200}" not in other.tables["data_filters.tex"]
    assert _macros("\n".join(other.lines))["RawRows"] == "--"
    assert any("data_filters" in x for x in other.missing)
    # a segment without any valid sentence would make the sum too small: not exported
    results["hypotheses"]["H12"]["details"]["n_line_segments"] = 3
    m = _macros("\n".join(exp.render(results, CONFIG, tables, QUALITY).lines))
    assert m["SwissArrivals"] == "--"


def _worked(sum_mu: float) -> dict[str, list[dict]]:
    key = dict(exp.WORKED)
    return {
        "srq2_patterns": [{**key, "n_days": 10, "planned": 6.0, "t_mode": 5.0, "p_crisp": 0.3,
                           "p_miss": 0.35, "p_train": 0.1, "crisp": "risky", "fuzzy": "risky",
                           "train": "at_risk", "flipped": False}],
        "srq2_worked_example": [
            {**key, "margin_low": "", "margin_high": -1.0, "n_days": 3, "n_crisp": 3,
             "sum_mu": 3.0},
            {**key, "margin_low": 0.0, "margin_high": 1.0, "n_days": 2, "n_crisp": 0,
             "sum_mu": sum_mu},
            {**key, "margin_low": 1.0, "margin_high": "", "n_days": 5, "n_crisp": 0, "sum_mu": 0.0},
        ],
    }  # fmt: skip


def test_worked_example_macros_and_table(tmp_path):
    sink = exp.render(SAMPLE, CONFIG, _tables(tmp_path, **_worked(0.5)))
    m, text = _macros("\n".join(sink.lines)), sink.tables["worked_example.tex"]
    assert (m["WorkedDays"], m["WorkedCrispDays"], m["WorkedCrispPct"]) == ("10", "3", "30\\%")
    assert (m["WorkedCrispShare"], m["WorkedFuzzyShare"]) == ("0.30", "0.35")
    assert (m["WorkedMinT"], m["WorkedPlanned"], m["WorkedTrainWord"]) == ("5", "6", "at risk")
    assert "$c - T \\leq -1$ & 3 & 3 & 3.00" in text and "Sum & 10 & 3 & 3.50" in text


@pytest.mark.parametrize("case", ["absent", "disagrees"])
def test_worked_example_missing_or_inconsistent(tmp_path, case):
    """Sample builds lack the pattern; groups that do not give the pattern's share are refused."""
    tables = None if case == "absent" else _tables(tmp_path, **_worked(0.9))
    sink = exp.render(SAMPLE, CONFIG, tables)
    m = {k: v for k, v in _macros("\n".join(sink.lines)).items() if k.startswith("Worked")}
    assert len(m) == 14 and set(m.values()) == {"--"}
    text = sink.tables["worked_example.tex"]
    assert "Sum" not in text and "\\label{tab:worked}" in text and "\\end{table}" in text
    assert any("worked_example.tex" in x for x in sink.missing)


def test_worked_example_is_the_pattern_of_the_evaluation():
    from urban_computing.evaluation.srq2 import WORKED_EXAMPLE

    assert tuple(exp.WORKED[k] for k in ("hub", "pattern", "day_type")) == WORKED_EXAMPLE


def test_masking_table_marks_the_halves_that_hold(tmp_path):
    case = {"restriction": "line=R36", "family": "line",
            "summarizer": "arrival_delay_minutes:on_time", "network_quantifier_first": "most",
            "local_quantifier_first": "about_half", "local_quantifier_second": "about_half",
            "network_truth": 0.99, "local_truth": 1.0, "local_n": 50}  # fmt: skip
    tables = _tables(tmp_path, srq1_masking_cases=[
        case, {**case, "restriction": "operator=CJ", "family": "operator", "local_n": 60}],
        srq1_evidence_summaries=[_evidence("R36", "first", "about_half", True, 50),
                                 _evidence("R36", "second", "about_half", False, 40)])  # fmt: skip
    text = exp.render(SAMPLE, CONFIG, tables).tables["masking_cases.tex"]
    assert "line R36 & on time & most (0.99) & about half (1.00) & \\num{50} & first" in text
    assert "operator CJ & on time & most (0.99) & about half (1.00) & \\num{60} & --" in text


def test_evidence_flips_and_hub_tables(tmp_path):
    words = ("safe", "at_risk", "risky")
    matrix = {a: {b: 10 * i + j for j, b in enumerate(words)} for i, a in enumerate(words)}
    results = _with_details(
        H12={"n_valid": 2, "n_hold": 1},
        H21={"flip_matrix": matrix, "train_vs_crisp": {"matrix": matrix},
             "flip_rate_by_hub_spare": {"Bern": {"0": {"n": 10, "n_flips": 1}},
                                        "Olten": {"0": {"n": 30, "n_flips": 1},
                                                  "6+": {"n": 10, "n_flips": 0}}}},
    )  # fmt: skip
    tables = _tables(tmp_path, srq1_evidence_summaries=[
        _evidence("R36", "first", "few", True, 50),
        _evidence("R36", "second", "about_half", False, 40)])  # fmt: skip
    sink = exp.render(results, CONFIG, tables)
    evidence = sink.tables["evidence_groups.tex"]
    assert "All & \\num{2} & 50.0\\% & 0.0\\% & 100.0\\%" in evidence
    assert "about half & \\num{1} & 0.0\\%" in evidence and "time band & \\num{0} & --" in evidence
    assert not any("evidence_groups" in x for x in sink.missing)
    assert "at risk & \\num{10} & \\textbf{11} & \\num{12} & \\num{33}" in sink.tables[
        "verdict_flips.tex"]  # fmt: skip
    hubs = sink.tables["hub_spare.tex"]
    assert "0 & 3.3\\% (\\num{30}) & 10.0\\% (\\num{10}) & 5.0\\% (\\num{40})" in hubs
    assert "All & 2.5\\% (\\num{40}) & 10.0\\% (\\num{10}) & 4.0\\% (\\num{50})" in hubs


def test_robustness_table_uses_h21_for_the_study_setting(tmp_path):
    """The default row of srq2_cutpoints lacks the tie rule of the verdict; it is not shown."""
    rates = {"flip_rate": 0.2, "flip_rate_small": 0.3, "flip_rate_large": 0.1, "n": 50}
    tables = _tables(
        tmp_path,
        srq2_sweep=[{"width_min": w, **rates, "train_flip_rate": 0.4} for w in (0.5, 1.0, 2.0)],
        srq2_cutpoints=[{"at_risk": a, "risky": r, **rates, "train_flip_rate": 0.4}
                        for a, r in ((0.05, 0.2), (0.075, 0.25), (0.1, 1 / 3))],
        srq2_sensitivity=[{"cancelled_days": c, **rates} for c in ("left out", "missed")],
    )  # fmt: skip
    sink = exp.render(_with_details(H21={"n_patterns": 40}), CONFIG, tables)
    text = sink.tables["robustness.tex"]
    assert "Study setting & \\num{40} & 14.0\\%" in text
    assert text.count("\\num{50} & 20.0\\% & 30.0\\% & 10.0\\%") == 5
    assert "10\\% / 33\\%" in text and "as missed" in text
    assert not any("robustness" in x for x in sink.missing)


def _check_tables(n: int = 100, n_pairs: int = 50) -> dict[str, list[dict]]:
    word = "arrival_delay_minutes:on_time"
    firm = [("all", "", "", n, 0.41, 0.066), ("all", "", "safe", 70, 0.44, 0.0),
            ("all", "", "at_risk", 20, 0.066, 0.0), ("all", "", "risky", 10, 0.61, 0.0),
            ("all", "weekday", "", 60, 0.64, 0.0), ("all", "weekend", "", 40, 0.13, 0.0),
            ("all", "weekday", "safe", 40, 0.73, 0.0), ("all", "weekend", "safe", 30, 0.11, 0.0),
            ("crisp and fuzzy differ", "", "", 4, 0.03, 0.0)]  # fmt: skip
    rate = {"n": 80, "most_common_word": "safe"}
    case = {"restriction": "line=R36", "family": "line", "summarizer": word,
            "network_quantifier_first": "most", "network_quantifier_second": "most",
            "local_quantifier_first": "about_half", "local_quantifier_second": "about_half",
            "network_truth": 0.99, "local_truth": 1.0, "local_n": 50}  # fmt: skip
    return {
        "srq1_masking_cases": [case],
        "srq1_masking_bound": [
            {"summarizer": "all", "n_pairs": n_pairs, "n_dropped": 10, "n_dropped_below_most": 9},
            {"summarizer": word, "n_pairs": 20, "n_dropped": 5, "n_dropped_below_most": 3}],
        "srq1_masking_punctuality": [
            {"restriction": "network", "share_punctual": 0.935},
            {"restriction": "line=R36", "share_punctual": 0.6956}],
        "srq2_firmness": [dict(zip(("subset", "day_type", "word", "n", "share_firm",
                                    "share_spans"), r, strict=True),
                               n_firm=41, n_open_no_shortfall=29) for r in firm],
        "srq2_firmness_cases": [
            {"case": "worked_example", "n_days": 65, "lo": 0.21, "hi": 0.403},
            {"case": "min_days_firmly_safe", "n_days": 48, "lo": 0.0, "hi": 0.074}],
        "srq2_carryover": [
            {"rule": r, **rate, "share_same_word": a, "share_most_common_word": 0.74,
             "share_word_equals_second_crisp": b, "share_most_common_second_crisp": 0.75,
             "mae_second_crisp_share": e}
            for r, a, b, e in (("train", 0.69, 0.645, 0.086), ("crisp", 0.84, 0.84, 0.0374),
                               ("fuzzy", 0.86, 0.85, 0.0368))],
        "srq2_carryover_matrix": [
            {"rule": "fuzzy", "first": w, "share_same_word": x}
            for w, x in (("safe", 0.92), ("at_risk", 0.51), ("risky", 0.86))],
        "srq2_cluster_ci": [
            {"measure": "H21_share", "point": 0.14, "ci_low": 0.12, "ci_high": 0.16,
             "n_clusters": 30},
            {"measure": "H22_difference", "point": 0.08, "ci_low": 0.06, "ci_high": 0.1,
             "n_clusters": 30}],
    }  # fmt: skip


def _check_results() -> dict:
    view = {"flip_rate": 0.32, "ci_low": 0.315, "ci_high": 0.322, "n": 100, "n_flips": 32}
    spare = {"small": {"flip_rate": 0.13}, "large": {"flip_rate": 0.01}}
    return _with_details(H21={"n_patterns": 100, "train_vs_crisp": view}, H22=spare)


def test_macros_of_the_descriptive_checks(tmp_path):
    m = _macros("\n".join(exp.render(_check_results(), CONFIG,
                                     _tables(tmp_path, **_check_tables())).lines))  # fmt: skip
    expected = {
        "FirmPct": "41\\%", "FirmAtRiskPct": "6.6\\%", "FirmWeekendSafePct": "11\\%",
        "FirmWeekdayPct": "64\\%", "FirmWeekendPct": "13\\%",
        "FirmSpanPct": "6.6\\%", "FirmShortRecordPct": "49\\%", "FirmDifferPct": "3.0\\%",
        "FirmSafeMinDays": "48",
        "WorkedCILow": "0.21", "WorkedCIHigh": "0.40",
        "CarryN": "80", "CarrySamePct": "86\\%", "CarryCrispSamePct": "84\\%",
        "CarryBaseSafePct": "74\\%", "CarryAtRiskPct": "51\\%", "CarryFuzzyErrPp": "3.7",
        "CarryTrainErrPp": "8.6", "CarryTrainWordPct": "64\\%", "CarryFuzzyWordPct": "85\\%",
        "MaskAllPairs": "50", "MaskDroppedPairs": "10", "MaskOntimePairs": "20",
        "MaskOntimeBelow": "3", "MaskOntimeCases": "1", "MaskOntimeFail": "4",
        "MaskOntimeFailPct": "20\\%", "PunctualRegionalPct": "70\\%", "TrainCrispFlipPct": "32\\%",
        "TrainCrispCIPct": "[31.5\\%, 32.2\\%]", "TrainCrispNFlips": "32",
        "HtwooneClusterCIPct": "[12.0\\%, 16.0\\%]", "HtwotwoClusterCIPp": "[6.0, 10.0]",
        "HtwotwoRatio": "13",
    }  # fmt: skip
    assert {k: m[k] for k in expected} == expected


def test_train_to_crisp_step_by_spare(tmp_path):
    base = {"day_type": "weekday", "n_days": 10, "flipped": "False", "fuzzy": "safe"}
    words = [(0, "safe", "risky"), (1, "safe", "safe"), (2, "safe", "risky"), (3, "risky", "safe"),
             (5, "at_risk", "safe"), (6, "safe", "safe"), (7, "", "safe")]  # fmt: skip
    rows = [{**base, "spare": b, "train": t, "crisp": c} for b, t, c in words]
    m = _macros("\n".join(exp.render(SAMPLE, CONFIG,
                                     _tables(tmp_path, srq2_patterns=rows)).lines))  # fmt: skip
    assert (m["TrainCrispSmallFlipPct"], m["TrainCrispSmallNMoreCautious"]) == ("50\\%", "1")
    assert (m["TrainCrispLargeFlipPct"], m["TrainCrispLargeNMoreLenient"]) == ("67\\%", "2")


def test_check_tables_of_other_data_are_not_exported(tmp_path):
    """Tables that do not fit results.json (pairs compared, patterns) give missing macros."""
    tables = _tables(tmp_path, **_check_tables(n=99, n_pairs=51))
    results = _check_results()
    results["hypotheses"]["H21"]["point"] = 0.2
    sink = exp.render(results, CONFIG, tables)
    m = _macros("\n".join(sink.lines))
    for name in ("FirmPct", "MaskAllPairs", "MaskOntimeFail", "HtwooneClusterCIPct"):
        assert m[name] == "--" and any(x.startswith(f"\\{name} ") for x in sink.missing)


def test_pooled_patterns_have_more_days_than_the_period(tmp_path):
    rows = [{"day_type": t, "n_days": n, "flipped": f} for t, n, f in
            (("weekday", 65, True), ("weekday", 66, True), ("weekend", 26, False),
             ("weekend", 900, False))]  # fmt: skip
    m = _macros("\n".join(exp.render(SAMPLE, CONFIG, _tables(tmp_path, srq2_patterns=[
        {**dict.fromkeys(exp.WORKED, "x"), **r} for r in rows])).lines))  # fmt: skip
    assert (m["PooledPatternsN"], m["PooledPatternsNFlips"]) == ("2", "1")


def test_missing_results_file(tmp_path):
    assert exp.export(tmp_path / "none.json", tmp_path / "numbers.tex") == 2


def test_paper_uses_only_defined_macros(tmp_path):
    out = tmp_path / "paper" / "numbers.tex"
    out.parent.mkdir()
    exp.export(tmp_path / "none.json", out, placeholder=True)
    defined = set(re.findall(r"\\newcommand\{\\(\w+)\}", out.read_text()))
    used = set()
    for path in [PAPER / "main.tex", *sorted((PAPER / "sections").glob("*.tex"))]:
        used |= set(re.findall(r"\\((?:H(?:one|two)|I(?:one|two|three|four|five|six)|TrainView"
                               r"|Study|Results|CILevel|Width|Cut|Cancelled|Worked|Measured|Raw"
                               r"|Swiss|Share|Flips|TrainFlips|Pooled)[A-Za-z]*)",
                               path.read_text()))  # fmt: skip
    assert used and used <= defined, used - defined


def test_make_targets_reproduce_the_paper():
    text = (ROOT / "Makefile").read_text()
    for target in ("reproduce:", "reproduce-sample:", "paper-numbers:", "paper:"):
        assert target in text
    dry = subprocess.run(["make", "-n", "paper-numbers"], cwd=ROOT, capture_output=True,
                         text=True, check=True)  # fmt: skip
    assert "export_paper_numbers.py" in dry.stdout


# --------------------------------------------------------------------- I6 and paper


def test_i6_flags_decimals_outside_numbers_and_tables(tmp_path):
    (tmp_path / "sections").mkdir()
    (tmp_path / "tables").mkdir()
    (tmp_path / "sections" / "a.tex").write_text(
        "Truth was 0.74 here.\n"  # flagged
        "Share 3,5 and .5 too.\n"  # flagged twice
        "% a comment with 0.99 is ignored\n"
        "Escaped 12\\% then 1.5 after.\n"  # \\% is not a comment: both flagged
        "In 2026, Section 3 and the 3-minute rule are fine.\n"
    )
    (tmp_path / "numbers.tex").write_text("\\newcommand{\\X}{0.74}\n")
    (tmp_path / "tables" / "t.tex").write_text("0.12 & 0.34\n")
    found = [(v.line, v.text) for v in i6.check(tmp_path)]
    assert found == [(1, "0.74"), (2, "3,5"), (2, ".5"), (4, "12\\%"), (4, "1.5")]
    assert i6.main(["--paper-dir", str(tmp_path)]) == 1
    (tmp_path / "sections" / "a.tex").write_text("No numbers: \\HtwoonePoint.\n")
    assert i6.main(["--paper-dir", str(tmp_path)]) == 0


def test_repository_paper_passes_i6():
    assert i6.check(PAPER) == []


def _tex_sources() -> str:
    return "\n".join(p.read_text() for p in sorted(PAPER.rglob("*.tex")) if p.name != "numbers.tex")


def test_generated_tables_used_in_the_paper_are_exported(tmp_path):
    out = tmp_path / "paper" / "numbers.tex"
    out.parent.mkdir()
    exp.export(tmp_path / "none.json", out, placeholder=True)
    used = set(re.findall(r"\\input\{tables/(\w+)\}", "\n".join(
        p.read_text() for p in (PAPER / "sections").glob("*.tex"))))  # fmt: skip
    written = {p.stem for p in (out.parent / "tables").glob("*.tex")}
    assert used and used <= written, used - written
    ignored = (PAPER / ".gitignore").read_text().splitlines()
    assert all(f"tables/{name}.tex" in ignored for name in written)


def test_skeleton_structure():
    """The final report: two-column, structured as Pincay et al. (2021), with a Prototype
    section and the appendices after the bibliography (D-049)."""
    main = (PAPER / "main.tex").read_text()
    assert "\\documentclass[sigconf" in main and "{acmart}" in main
    assert "\\citestyle{acmauthoryear}" in main and "\\input{numbers}" in main
    src = _tex_sources()
    for title in ("Introduction", "Background and Related Work", "Method and Artifact Design",
                  "Prototype", "Results", "User Feedback", "Discussion", "Limitations",
                  "Lessons Learned", "Conclusion",
                  "Declaration on the Use of Generative AI"):  # fmt: skip
        assert re.search(r"\\(sub)?section\*?\{" + re.escape(title), src), title
    order = [main.index(x) for x in (
        "sections/method}", "sections/prototype}", "sections/results}", "sections/discussion}",
        "\\bibliography{", "\\appendix", "sections/appendix}")]  # fmt: skip
    assert order == sorted(order)
    assert not re.search(r"SRQ3|H3[abc123]", src)  # SRQ3 left out of the report (UC-110)
    assert not re.search(r"\\(sub)?paragraph\{|\\subsubsubsection", src)  # <= 3 levels


def test_abstract_about_150_words_and_keywords():
    main = (PAPER / "main.tex").read_text()
    abstract = main.split("\\begin{abstract}")[1].split("\\end{abstract}")[0]
    words = re.sub(r"\\placeholder\{[^}]*\}|%.*", "", abstract).split()
    assert 130 <= len(words) <= 180, len(words)
    assert re.search(r"\\keywords\{[^}]+,", main)


def test_cited_keys_exist_in_bibliography():
    bib = (PAPER / "references.bib").read_text()
    keys = set(re.findall(r"@\w+\{([^,]+),", bib))
    cited = {k.strip() for c in re.findall(r"\\cite[pt]?\{([^}]*)\}", _tex_sources())
             for k in c.split(",")}  # fmt: skip
    assert cited and cited <= keys
    literature = (ROOT / "docs" / "literature.md").read_text()
    assert all(f"| {k} |" in literature for k in keys)  # only documented references


@pytest.mark.parametrize(
    "line,hit",
    [
        ("About 52\\% of arrivals were late, based on 38 trains.", "52\\%"),
        ("About 52 \\% of arrivals.", "52 \\%"),
        ("About 52 percent of arrivals.", "52 percent"),
        ("About 52 per cent of arrivals.", "52 per cent"),
        ("About 52.5\\% of arrivals.", "52.5\\%"),  # one hit, not two
    ],
)
def test_i6_flags_hand_typed_percentages(tmp_path, line, hit):
    (tmp_path / "r.tex").write_text(line + "\n")
    assert [v.text for v in i6.check(tmp_path)] == [hit]


def test_citednum_escape_for_cited_literature(tmp_path):
    (tmp_path / "r.tex").write_text(
        "The operator reports \\citednum{94\\%} punctuality \\citep{x} and "
        "\\citednum{2.5} min average delay; our share is \\HtwoonePoint.\n"
        "Counts like 38 trains are not checked (review).\n"
    )
    assert i6.check(tmp_path) == []
    (tmp_path / "r.tex").write_text("\\citednum{94\\%} but also 61\\% hand-typed.\n")
    assert [v.text for v in i6.check(tmp_path)] == ["61\\%"]
    assert "\\newcommand{\\citednum}" in (PAPER / "main.tex").read_text()
    readme = (PAPER / "README.md").read_text()
    assert "\\citednum" in readme and "integer counts" in readme.lower()


@pytest.mark.parametrize("line,hit", [("About 95\\,\\% of trains.", "95\\,\\%"),
                                      ("About 95~\\% of trains.", "95~\\%")])  # fmt: skip
def test_i6_flags_percentages_with_thin_space(tmp_path, line, hit):
    (tmp_path / "s.tex").write_text(line + "\n")
    assert [v.text for v in i6.check(tmp_path)] == [hit]


def test_i6_ignores_tex_lengths_but_not_numbers_next_to_them(tmp_path):
    (tmp_path / "s.tex").write_text(
        "\\begin{column}{0.48\\textwidth} \\vspace{0.5em} \\\\[0.3em] width=.9\\linewidth\n"
        "a share of 0.48 and 0.5 of trains\n"
    )
    assert [v.text for v in i6.check(tmp_path)] == ["0.48", "0.5"]


def test_toolversion_escape_for_model_versions(tmp_path):
    (tmp_path / "g.tex").write_text("Claude Opus \\toolversion{5.5} and GPT \\toolversion{6.2}.\n")
    assert i6.check(tmp_path) == []
    (tmp_path / "g.tex").write_text("GPT 6.2 typed by hand.\n")
    assert [v.text for v in i6.check(tmp_path)] == ["6.2"]
    assert "\\newcommand{\\toolversion}" in (PAPER / "main.tex").read_text()
