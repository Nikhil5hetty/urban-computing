"""UC-070: results.json -> paper/numbers.tex macros, and invariant I6 (no hard-coded numbers)."""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper"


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
        "H1a": {
            "point": 0.14,
            "ci_low": 0.1149,
            "ci_high": 0.172,
            "p": 0.0004,
            "value": None,
            "verdict": "not_supported",
        },
        "H1b": {
            "point": None,
            "ci_low": None,
            "ci_high": None,
            "p": None,
            "value": 7.0,
            "verdict": "supported",
        },
        "H3c": {
            "point": 0.231,
            "ci_low": 0.18,
            "ci_high": 0.29,
            "p": 0.0312,
            "value": None,
            "verdict": "inconclusive",
        },
    },  # fmt: skip
    "invariants": {"I1": "pass", "I2": "pass", "I3": "not run"},
    "meta": {
        "git_sha": "14e3e7ab967f580cb7a7",
        "config_hash": "55393a4cc98ac948fcd7",
        "sample": False,
    },  # fmt: skip
    "tables": {},
}


def _macros(tex: str) -> dict[str, str]:
    return dict(re.findall(r"\\newcommand\{\\([A-Za-z]+)\}\{(.*)\}$", tex, re.MULTILINE))


# --------------------------------------------------------------------- macro names


@pytest.mark.parametrize(
    "ident,base",
    [("H1a", "Honea"), ("H2b", "Htwob"), ("H3c", "Hthreec"), ("I6", "Isix"), ("I10", "Ionezero")],
)
def test_macro_names_derive_from_ids(ident, base):
    assert exp.macro_base(ident) == base


@pytest.mark.parametrize("bad", ["1H", "H-1", "H 1", ""])
def test_invalid_ids_raise(bad):
    with pytest.raises(ValueError):
        exp.macro_base(bad)


def test_every_preregistered_id_gets_macros():
    spec = yaml.safe_load((ROOT / "eval" / "hypotheses.yaml").read_text())
    m = _macros(exp.render(exp.placeholder_results()))
    for h in spec["hypotheses"]:
        base = exp.macro_base(h["id"])
        for suffix in ("Point", "CILow", "CIHigh", "CI", "P", "Value", "Verdict"):
            assert f"{base}{suffix}" in m
    for inv in spec["invariants"]:
        if inv["id"] != "I6":
            assert f"{exp.macro_base(inv['id'])}Status" in m


# --------------------------------------------------------------------- values


def test_values_from_sample_results():
    m = _macros(exp.render(SAMPLE))
    assert m["HoneaPoint"] == "0.14"
    assert (m["HoneaCILow"], m["HoneaCIHigh"], m["HoneaCI"]) == ("0.11", "0.17", "[0.11, 0.17]")
    assert m["HoneaP"] == "$<$ 0.001" and m["HthreecP"] == "0.031"
    assert m["HoneaVerdict"] == "not supported" and m["HthreecVerdict"] == "inconclusive"
    assert m["HonebValue"] == "7" and m["HonebPoint"] == "--" and m["HonebCI"] == "--"
    assert (m["IoneStatus"], m["IthreeStatus"]) == ("pass", "not run")
    assert m["ResultsGitSha"] == "14e3e7a" and m["ResultsConfigHash"] == "55393a4cc98a"
    assert m["ResultsSample"] == "no" and m["ResultsBanner"] == ""


def test_sample_results_get_a_banner():
    m = _macros(exp.render({**SAMPLE, "meta": {**SAMPLE["meta"], "sample": True}}))
    assert m["ResultsSample"] == "yes" and "not for submission" in m["ResultsBanner"]


def test_render_is_deterministic():
    assert exp.render(SAMPLE) == exp.render(dict(reversed(list(SAMPLE.items()))))


def test_failed_invariant_blocks_export(tmp_path):
    bad = {**SAMPLE, "invariants": {"I1": "pass", "I4": "fail"}}
    with pytest.raises(RuntimeError, match="I4"):
        exp.render(bad)
    import json

    res = tmp_path / "results.json"
    res.write_text(json.dumps(bad))
    out = tmp_path / "paper" / "numbers.tex"
    out.parent.mkdir()
    assert exp.export(res, out) == 2 and not out.exists()


def test_export_end_to_end_and_missing_results(tmp_path):
    import json

    res = tmp_path / "results.json"
    # sample meta: partial results export (with the banner); real results must be complete
    # (UC-079, test_real_export_* below)
    res.write_text(json.dumps({**SAMPLE, "meta": {**SAMPLE["meta"], "sample": True}}))
    out = tmp_path / "paper" / "numbers.tex"
    out.parent.mkdir()
    assert exp.main(["--results", str(res), "--out", str(out)]) == 0
    m = _macros(out.read_text())
    assert m["IsixStatus"] == "pass" and m["HoneaPoint"] == "0.14"
    assert exp.export(tmp_path / "nope.json", out) == 2


def test_make_paper_numbers_target_runs_the_export():
    mk = (ROOT / "Makefile").read_text()
    target = mk[mk.index("\npaper-numbers:") :].split("\n\n")[0]
    assert "scripts/export_paper_numbers.py" in target


# --------------------------------------------------------------------- I6 checker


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
    (tmp_path / "sections" / "a.tex").write_text("No numbers: \\HoneaPoint.\n")
    assert i6.main(["--paper-dir", str(tmp_path)]) == 0


def test_repository_paper_passes_i6():
    assert i6.check(PAPER) == []


# --------------------------------------------------------------------- skeleton


def _tex_sources() -> str:
    return "\n".join(p.read_text() for p in sorted(PAPER.rglob("*.tex")) if p.name != "numbers.tex")


def test_skeleton_structure():
    """UC-110: the final report, two-column, structured as Pincay et al. (2021), no appendix."""
    main = (PAPER / "main.tex").read_text()
    assert "\\documentclass[sigconf" in main and "{acmart}" in main
    assert "\\citestyle{acmauthoryear}" in main and "\\input{numbers}" in main
    src = _tex_sources()
    for title in ("Introduction", "Theoretical Background", "Method and Artifact Design",
                  "Results", "User Evaluation", "Discussion", "Limitations", "Lessons Learned",
                  "Conclusion", "Declaration on the Use of Generative AI"):  # fmt: skip
        assert re.search(r"\\(sub)?section\*?\{" + re.escape(title), src), title
    assert "\\appendix" not in main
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


# --------------------------------------------------------------------- review #48


def _blocked(sample: bool) -> dict:
    hyps = {k: {**v, "verdict": "blocked_by_invariant"} for k, v in SAMPLE["hypotheses"].items()}
    return {**SAMPLE, "hypotheses": hyps,
            "invariants": {"I1": "pass", "I2": "pass", "I3": "pass"},
            "meta": {**SAMPLE["meta"], "sample": sample}}  # fmt: skip


def test_blocked_real_results_are_not_exported(tmp_path, capsys):
    import json

    res = tmp_path / "results.json"
    res.write_text(json.dumps(_blocked(sample=False)))
    out = tmp_path / "paper" / "numbers.tex"
    out.parent.mkdir()
    assert exp.export(res, out) == 2 and not out.exists()
    err = capsys.readouterr().err
    assert "H1a" in err and "I4 (missing)" in err and "I5 (missing)" in err
    with pytest.raises(RuntimeError, match="blocked"):
        exp.render(_blocked(sample=False))


def test_blocked_sample_results_still_export_with_banner(tmp_path):
    import json

    res = tmp_path / "results.json"
    res.write_text(json.dumps(_blocked(sample=True)))
    out = tmp_path / "paper" / "numbers.tex"
    out.parent.mkdir()
    assert exp.export(res, out) == 0
    m = _macros(out.read_text())
    assert m["ResultsSample"] == "yes" and "not for submission" in m["ResultsBanner"]
    assert m["HoneaVerdict"] == "blocked by invariant"


def test_real_results_with_all_invariants_export():
    ok = {**SAMPLE, "invariants": {i: "pass" for i in exp.REQUIRED_REAL}}
    assert "\\newcommand{\\HoneaPoint}{0.14}" in exp.render(ok)


def test_ci_level_from_config_alpha():
    assert _macros(exp.render(SAMPLE))["CILevel"] == "95\\%"
    assert _macros(exp.render(SAMPLE, alpha=0.1))["CILevel"] == "90\\%"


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
        "\\citednum{2.5} min average delay; our share is \\HoneaPoint.\n"
        "Counts like 38 trains are not checked (review).\n"
    )
    assert i6.check(tmp_path) == []
    (tmp_path / "r.tex").write_text("\\citednum{94\\%} but also 61\\% hand-typed.\n")
    assert [v.text for v in i6.check(tmp_path)] == ["61\\%"]
    assert "\\newcommand{\\citednum}" in (PAPER / "main.tex").read_text()
    readme = (PAPER / "README.md").read_text()
    assert "\\citednum" in readme and "integer counts" in readme.lower()


# --- UC-072: detail macros and the data-filter table -------------------------------------


def test_detail_macros_always_defined_even_without_details():
    tex = exp.render(SAMPLE)
    for hid, keys in exp.HYPOTHESIS_DETAILS.items():
        for key in keys:
            assert f"\\newcommand{{\\{exp.macro_base(hid)}{exp.camel(key)}}}" in tex
    assert "\\newcommand{\\IfourVocabularyGapAnswers}{--}" in tex
    assert "\\newcommand{\\IfourVocabularyGapPct}{--}" in tex


def test_detail_macros_take_values_from_details_and_invariant_details():
    results = {
        **SAMPLE,
        "hypotheses": {
            **SAMPLE["hypotheses"],
            "H1a": {**SAMPLE["hypotheses"]["H1a"], "details": {"n_valid": 49, "n_low_coverage": 7}},
            "H3a": {
                "point": 0.2,
                "ci_low": 0.1,
                "ci_high": 0.3,
                "verdict": "supported",
                "details": {"unverifiable_rate": 0.05, "n_claims": 72},
            },
        },  # fmt: skip
        "invariant_details": {
            "I4": {"answers": 120, "vocabulary_gap_answers": 18},
            "I5": {"arrivals": 1000, "value": 0.93},
        },  # fmt: skip
    }
    tex = exp.render(results)
    assert "\\newcommand{\\HoneaNValid}{49}" in tex
    assert "\\newcommand{\\HoneaNLowCoverage}{7}" in tex
    assert "\\newcommand{\\HoneaPointPct}{14\\%}" in tex
    assert "\\newcommand{\\HoneaCIPct}{[11\\%, 17\\%]}" in tex
    assert "\\newcommand{\\HthreeaUnverifiableRatePct}{5.0\\%}" in tex
    assert "\\newcommand{\\IfourVocabularyGapAnswers}{18}" in tex
    assert "\\newcommand{\\IfourVocabularyGapPct}{15\\%}" in tex
    assert "\\newcommand{\\IfiveValuePct}{93\\%}" in tex


def test_h11_macros_for_the_post_hoc_srq1_revision():
    """UC-075 (D-032): H11 ("H1.1" in the paper) exports point, CI, verdict and counts."""
    details = {"n_valid": 200, "n_hold": 130, "n_fail_evidence": 70, "n_valid_coverage_ok": 90,
               "n_hold_coverage_ok": 60, "n_structural": 12, "n_gap_total": 33,
               "n_cells": 400}  # fmt: skip
    h11 = {"point": 0.65, "ci_low": 0.55, "ci_high": 0.74, "verdict": "supported",
           "details": details}  # fmt: skip
    m = _macros(exp.render({**SAMPLE, "hypotheses": {**SAMPLE["hypotheses"], "H11": h11}}))
    assert exp.macro_base("H11") == "Honeone"
    assert (m["HoneonePoint"], m["HoneoneCI"], m["HoneoneVerdict"]) == (
        "0.65", "[0.55, 0.74]", "supported")  # fmt: skip
    assert (m["HoneonePointPct"], m["HoneoneCIPct"]) == ("65\\%", "[55\\%, 74\\%]")
    for key, value in details.items():
        assert m[f"Honeone{exp.camel(key)}"] == str(value)
    h11["details"] = {**details, "share_hold_coverage_ok": 60 / 130}
    m = _macros(exp.render({**SAMPLE, "hypotheses": {**SAMPLE["hypotheses"], "H11": h11}}))
    assert (m["HoneoneShareHoldCoverageOk"], m["HoneoneShareHoldCoverageOkPct"]) == (
        "0.46", "46\\%")  # fmt: skip


def test_h11_registered_wilson_hull_macros():
    """UC-077 (D-032 R2): the registered Batch E rule is exported next to the cr1_t headline."""
    reg = {"interval": "wilson_hull", "point": 0.742, "ci_low": 0.717, "ci_high": 0.767,
           "verdict": "supported", "n_valid": 22662, "n_hold": 16817}  # fmt: skip
    h11 = {"point": 0.9, "ci_low": 0.88, "ci_high": 0.92, "verdict": "supported",
           "details": {"registered_wilson_hull": reg}}  # fmt: skip
    m = _macros(exp.render({**SAMPLE, "hypotheses": {**SAMPLE["hypotheses"], "H11": h11}}))
    assert m["HoneonePoint"] == "0.90"
    assert (m["HoneoneWilsonHullPoint"], m["HoneoneWilsonHullCI"]) == ("0.74", "[0.72, 0.77]")
    assert (m["HoneoneWilsonHullPointPct"], m["HoneoneWilsonHullCIPct"]) == (
        "74\\%", "[72\\%, 77\\%]")  # fmt: skip
    assert m["HoneoneWilsonHullVerdict"] == "supported"
    assert (m["HoneoneWilsonHullNValid"], m["HoneoneWilsonHullNHold"]) == ("22662", "16817")
    m = _macros(exp.render(SAMPLE))  # missing: always defined, "--"
    assert (m["HoneoneWilsonHullPoint"], m["HoneoneWilsonHullCI"]) == ("--", "--")
    assert m["HoneoneWilsonHullVerdict"] == "not run"


def test_h21_h22_macros_for_the_post_hoc_srq2_realignment():
    """UC-076 (D-033): H21 / H22 ("H2.1" / "H2.2") export point, CI, p, verdict and counts."""
    d21 = {"n_cells": 450, "n_compared": 440, "n_flips": 88, "n_fallback": 30,
           "n_cells_lt20_usable": 35, "n_excluded_t_pair_above_margin": 1200,
           "n_below_official_minimum": 0, "h2a_point": 0.31, "flip_rate_fixed_2min": 0.27,
           "arrival_match_rate": 0.97}  # fmt: skip
    d22 = {"n_small": 176, "n_flips_small": 50, "flip_rate_small": 50 / 176, "n_large": 176,
           "n_flips_large": 20, "flip_rate_large": 20 / 176, "n_between": 88}  # fmt: skip
    hyps = {**SAMPLE["hypotheses"],
            "H21": {"point": 0.2, "ci_low": 0.16, "ci_high": 0.24, "verdict": "supported",
                    "details": d21},
            "H22": {"point": 0.17, "p": 0.0004, "verdict": "supported",
                    "details": d22}}  # fmt: skip
    m = _macros(exp.render({**SAMPLE, "hypotheses": hyps}))
    assert (exp.macro_base("H21"), exp.macro_base("H22")) == ("Htwoone", "Htwotwo")
    assert (m["HtwoonePoint"], m["HtwooneCI"], m["HtwooneVerdict"]) == (
        "0.20", "[0.16, 0.24]", "supported")  # fmt: skip
    assert (m["HtwoonePointPct"], m["HtwooneCIPct"]) == ("20\\%", "[16\\%, 24\\%]")
    assert (m["HtwotwoP"], m["HtwotwoVerdict"]) == ("$<$ 0.001", "supported")
    assert m["HtwooneNCells"] == "450" and m["HtwooneHtwoaPointPct"] == "31\\%"
    assert m["HtwooneArrivalMatchRatePct"] == "97\\%" and m["HtwotwoNSmall"] == "176"
    assert m["HtwotwoFlipRateLargePct"] == "11\\%"


def test_h31_h33_macros_for_the_post_hoc_srq3_on_the_revised_rules():
    """UC-080 (D-034): H31-H33 ("H3.1"-"H3.3") export the details keys of H3a-H3c."""
    for new, old in (("H31", "H3a"), ("H32", "H3b"), ("H33", "H3c")):
        assert exp.HYPOTHESIS_DETAILS[new] == exp.HYPOTHESIS_DETAILS[old]
    hyps = {**SAMPLE["hypotheses"],
            "H31": {"point": 0.4, "ci_low": 0.35, "ci_high": 0.45, "verdict": "supported",
                    "details": {"n_outputs": 244, "n_claims": 600, "n_unverifiable": 300,
                                "unverifiable_rate": 0.5}},
            "H32": {"point": -0.21, "p": 0.0001, "verdict": "supported",
                    "details": {"n_paired_questions": 120, "wilcoxon_p": 0.002}},
            "H33": {"point": 0.05, "ci_low": 0.04, "ci_high": 0.06, "verdict": "inconclusive",
                    "details": {"n_compared": 500, "n_disagreements": 25,
                                "crisp_false_fuzzy_true": 5,
                                "crisp_true_fuzzy_false": 20}}}  # fmt: skip
    m = _macros(exp.render({**SAMPLE, "hypotheses": hyps}))
    assert (m["HthreeonePointPct"], m["HthreeoneCIPct"]) == ("40\\%", "[35\\%, 45\\%]")
    assert m["HthreeoneNOutputs"] == "244" and m["HthreeoneUnverifiableRatePct"] == "50\\%"
    assert (m["HthreetwoP"], m["HthreetwoWilcoxonP"]) == ("$<$ 0.001", "0.002")
    assert m["HthreethreePointPct"] == "5.0\\%" and m["HthreethreeVerdict"] == "inconclusive"
    sink = exp.result_tables({"hypotheses": hyps}, None, CONFIG_FOR_TABLES)
    assert _macros("\n".join(sink.lines))["HthreetwoPointPp"] == "$-21$"


CONFIG_FOR_TABLES = yaml.safe_load((ROOT / "config" / "study.yaml").read_text())


@pytest.mark.parametrize(("key", "suffix"), [("n_low_coverage", "NLowCoverage"), ("r1", "Rone"),
                                             ("wilcoxon_p", "WilcoxonP")])  # fmt: skip
def test_camel_macro_suffix(key, suffix):
    assert exp.camel(key) == suffix


def test_data_table_from_quality_json_and_placeholder():
    quality = {"filters": [{"filter": "scope_products", "before": 67, "after": 60},
                           {"filter": "keep_status", "before": 60, "after": 32}]}  # fmt: skip
    table = exp.data_table(quality)
    assert "scope\\_products & 67 & 60 \\\\" in table and "\\label{tab:data-filters}" in table
    assert "\\placeholder{run make data-quality}" in exp.data_table(None)


def test_export_writes_the_data_table(tmp_path):
    out = tmp_path / "paper" / "numbers.tex"
    out.parent.mkdir()
    quality = tmp_path / "quality.json"
    quality.write_text('{"filters": [{"filter": "period", "before": 5, "after": 4}]}')
    results = tmp_path / "results.json"
    import json as _json

    results.write_text(_json.dumps({**SAMPLE, "meta": {**SAMPLE["meta"], "sample": True}}))
    assert exp.export(results, out, quality_path=quality) == 0
    assert "period & 5 & 4" in (out.parent / "tables" / "data_filters.tex").read_text()
    assert "\\newcommand{\\LlmModelId}" in out.read_text()


def test_paper_uses_only_defined_macros(tmp_path):
    """Every result macro the report uses is defined by the placeholder export (UC-110: all
    sections and the abstract; hypothesis, invariant, change-rule and study macros)."""
    out = tmp_path / "paper" / "numbers.tex"
    out.parent.mkdir()
    exp.export(tmp_path / "none.json", out, placeholder=True, slides_dir=None)
    defined = set(re.findall(r"\\newcommand\{\\(\w+)\}", out.read_text()))
    used = set()
    sources = [PAPER / "main.tex", *sorted((PAPER / "sections").glob("*.tex"))]
    for path in sources:
        src = path.read_text()
        used |= set(re.findall(r"\\((?:H(?:one|two|three)|I(?:one|two|three|four|five|six)"
                               r"|ChangeRule|Study)[A-Za-z]*)", src))  # fmt: skip
    assert used and used <= defined, used - defined


# --- UC-079: result tables, config macros, example answers, I6 on the slides ---------------

HUBS = ("Zürich HB", "Bern", "Olten")
META = {"git_sha": "aaaa111", "config_hash": "c0ffee", "timestamp": "2026-12-10T00:00:00",
        "sample": False}  # fmt: skip


def _write_csv(path: Path, rows: list[dict]) -> None:
    import csv

    keys = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def _real_results() -> dict:
    """Complete synthetic real results: every hypothesis, detail and invariant."""
    spec = yaml.safe_load((ROOT / "eval" / "hypotheses.yaml").read_text())
    hyps = {}
    for h in spec["hypotheses"]:
        details = {k: 3 for k in exp.HYPOTHESIS_DETAILS.get(h["id"], ())}
        hyps[h["id"]] = {"point": 0.25, "ci_low": 0.2, "ci_high": 0.3, "p": 0.01,
                         "value": None, "verdict": "supported", "details": details}  # fmt: skip
    hyps["H2b"]["point"], hyps["H3b"]["point"], hyps["H22"]["point"] = 0.119, -0.5, 0.339
    h11 = hyps["H11"]["details"]
    h11["by_quantifier"] = {"few": {"point": 0.9, "n_hold": 9, "n_valid": 10},
                            "about_half": {"point": 0.2, "n_hold": 1, "n_valid": 5},
                            "most": {"point": 0.85, "n_hold": 17, "n_valid": 20}}  # fmt: skip
    h11["n_gap_by_word"] = {"on_time": 4, "slightly_late": 6, "late": 2, "very_late": 1}
    h11["registered_wilson_hull"] = {
        "point": 0.7,
        "ci_low": 0.6,
        "ci_high": 0.8,
        "verdict": "supported",
        "n_valid": 35,
        "n_hold": 24,
    }
    h21 = hyps["H21"]["details"]
    h21["flip_matrix"] = {"safe": {"safe": 10, "at_risk": 12, "risky": 2},
                          "at_risk": {"safe": 3, "at_risk": 8, "risky": 4},
                          "risky": {"safe": 1, "at_risk": 2, "risky": 3}}  # fmt: skip
    h21["flip_rate_by_hub_buffer"] = {
        hub: {"0": {"flip_rate": 0.8 + i / 20, "n": 10, "n_flips": 8 + i},
              "3": {"flip_rate": 0.3 + i / 10, "n": 10, "n_flips": 3 + i}}
        for i, hub in enumerate(HUBS)}  # fmt: skip
    h21c = hyps["H21c"]["details"]
    h21c["flip_matrix"] = {"safe": {"safe": 20, "at_risk": 2, "risky": 0},
                           "at_risk": {"safe": 5, "at_risk": 6, "risky": 0},
                           "risky": {"safe": 3, "at_risk": 4, "risky": 1}}  # fmt: skip
    h21c["share_crisp"] = {"safe": 0.54, "at_risk": 0.27, "risky": 0.19}
    h21c["share_fuzzy"] = {"safe": 0.68, "at_risk": 0.29, "risky": 0.03}
    h21c["flip_rate_by_hub_spare"] = {
        hub: {b: {"flip_rate": 0.5 / (j + 1), "n": 10, "n_flips": 5}
              for j, b in enumerate(exp.SPARE_BINS)} for hub in HUBS}  # fmt: skip
    for i, (key, _) in enumerate(exp.TRAIN_VIEWS):  # UC-110: the official train view
        h21c[key] = {"flip_rate": 0.334 - i / 10, "ci_low": 0.331 - i / 10,
                     "ci_high": 0.338 - i / 10, "n": 65507 - i, "n_flips": 21887 - i,
                     "n_fuzzy_more_cautious": 9896 - i, "n_fuzzy_more_lenient": 11991 - i,
                     "share_base": {"safe": 0.7, "at_risk": 0.24, "risky": 0.06}}  # fmt: skip
    return {
        "hypotheses": hyps,
        "invariants": {i: "pass" for i in exp.REQUIRED_REAL},
        "invariant_details": {"I4": {"answers": 40, "explanation_sentences": 90,
                                     "vocabulary_gap_answers": 4},
                              "I5": {"arrivals": 100, "punctual": 94, "value": 0.94}},
        "meta": dict(META),
        "tables": {},
    }  # fmt: skip


def _diagnostic_rows() -> list[dict]:
    rows = []
    for cl, cols, scale in (("train_runs", "operating_day+journey_id", 1.0),
                            ("days", "operating_day", 0.5)):  # fmt: skip
        for j, interval in enumerate(("wilson_hull", "cr1_z", "cr1_t", "wilson")):
            for subset, n in (("all", 35), ("few", 10), ("about_half", 5), ("most", 20)):
                k = int(n * scale * (0.6 + j / 10))
                rows.append({"clustering": cl, "cluster_columns": cols, "interval": interval,
                             "measure": "share_hold", "subset": subset, "n": n, "k": k,
                             "value": k / n})  # fmt: skip
        for stat, v in (("min", 1), ("median", 12 if cl == "days" else 116),
                        ("max", 14 if cl == "days" else 4102)):  # fmt: skip
            rows.append({"clustering": cl, "cluster_columns": cols, "interval": "",
                         "measure": "clusters_per_summary", "subset": stat, "n": 35, "k": "",
                         "value": v})  # fmt: skip
        rows.append({"clustering": cl, "cluster_columns": cols, "interval": "wilson_hull",
                     "measure": "binding_side", "subset": "wilson", "n": 11, "k": 10,
                     "value": 10 / 11})  # fmt: skip
        for subset, k in (("all", 5), ("p_hat_0_or_1", 4), ("p_hat_other", 1)):
            rows.append({"clustering": cl, "cluster_columns": cols, "interval": "cr1_t",
                         "measure": "zero_variation_guard", "subset": subset, "n": 35, "k": k,
                         "value": k / 35})  # fmt: skip
    return rows


def _example_file(meta: dict, sample: bool = False) -> dict:
    def answer(qid, margin, badge, flag, explanations):
        return {"question_id": qid, "question": {"hub": "Bern", "margin_min": margin},
                "decision_label": badge, "official_label": "Safe",
                "official_min_transfer_min": 6.0, "below_official_minimum": flag,
                "official_note": "not offered" if flag else None, "fallback": False,
                "explanations": explanations}  # fmt: skip

    own = {"sentence": "With 7 minutes to change, few of your connections at Bern are missed.",
           "truth": 0.9, "n": 40, "evidence": None}  # fmt: skip
    extra = {"sentence": "Few of the IR35 arrivals are late_ok & 50% on time.", "truth": 1.0,
             "n": 60, "evidence": {"lo": 0.031, "hi": 0.0904, "v_low": 0.9, "n_clusters": 40,
                                   "level": 0.95, "interval": "cr1_t"}}  # fmt: skip

    def ranged(lo, hi):  # UC-083: bounds below 1 % get one decimal
        return {**extra, "evidence": {**extra["evidence"], "lo": lo, "hi": hi}}

    return {"sample": sample,
            "results_fingerprint": {k: meta.get(k) for k in ("git_sha", "config_hash",
                                                              "timestamp")},
            "answers": [answer("example_main", 7.0, "At risk", False,
                               [own, extra, ranged(0.0066, 0.0086), ranged(0.004, 0.02)]),
                        answer("example_flag", 4.0, "Risky", True, [own])]}  # fmt: skip


def _breakdown_rows(pooled: tuple) -> list[dict]:
    """srq3(_revised)_breakdown rows: per condition a pooled row (no temperature, no seed)
    with `pooled` = (unverifiable_rate, n_claims, n_unverifiable), plus per-temperature and
    per-seed rows with other values that the export must ignore."""
    rows = []
    for condition, (rate, claims, unverifiable) in zip(exp.SRQ3_CONDITIONS, pooled, strict=True):
        rows.append({"condition": condition, "temperature": "", "seed": "",
                     "unverifiable_rate": rate, "n_claims": claims,
                     "n_unverifiable": unverifiable})  # fmt: skip
        rows += [{"condition": condition, "temperature": t, "seed": s, "unverifiable_rate": 0.1,
                  "n_claims": 10, "n_unverifiable": 1}
                 for t, s in (("0.0", ""), ("0.7", ""), ("0.7", "1"))]  # fmt: skip
    return rows


def _write_slack_grace(tables: Path) -> None:
    import yaml

    from tests import factories
    from urban_computing.evaluation import slack_grace as sg
    from urban_computing.evaluation.registry import Context
    from urban_computing.fuzzy.vocabulary import load_vocabulary

    config = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
    ctx = Context(config=config, sample=True, paths={}, seed=0)
    days = sg.change_days(factories.slack_grace_connections())
    ctx.cache["slack_grace"] = (days, load_vocabulary(ROOT / "config" / "vocabulary.yaml"))
    sg.write_tables(ctx, tables)


def _write_srq2_change(tables: Path) -> None:
    """The three check tables of srq2_change.py (width sweep, cut points, cancelled days)."""
    _write_csv(tables / "srq2_change_sweep.csv",
               [{"width_min": w, "flip_rate": r, "is_rule": str(w == 1.0)}
                for w, r in ((0.5, 0.021), (1.0, 0.042), (2.0, 0.117))])  # fmt: skip
    _write_csv(tables / "srq2_change_cutpoints.csv",
               [{"at_risk": a, "risky": r, "flip_rate": f}
                for a, r, f in ((0.05, 0.2, 0.055), (0.075, 0.25, 0.042),
                                (0.1, 1 / 3, 0.038))])  # fmt: skip
    _write_csv(tables / "srq2_change_sensitivity.csv",
               [{"cancelled_days": "left out", "flip_rate": 0.042},
                {"cancelled_days": "missed", "flip_rate": 0.0376}])  # fmt: skip


def _write_real(tmp_path: Path, drop: str | None = None, example: dict | None = None) -> tuple:
    """results.json + results/tables + quality.json in tmp_path; `drop` leaves one source out."""
    import json

    results = _real_results()
    base = tmp_path / "results"
    tables = base / "tables"
    tables.mkdir(parents=True)
    (base / "results.json").write_text(json.dumps(results))
    cells = [{"hub": hub, "buffer_min": b, "t_cell_min": t, "t_cell_source": "stop",
              "flipped": str(b == 0.0), "crisp_decision": "safe",
              "fixed_rule_decision": "safe" if b else "at_risk"}
             for hub, t in zip(HUBS, (7.0, 6.0, 5.0), strict=True) for b in (0.0, 3.0)]  # fmt: skip
    pairs = [{"measure": "hub_summary", "hub": hub, "n_pairs": 100 * (i + 1),
              "share_offered": 0.7 + i / 10, "share_below_t": 0.3 - i / 10,
              "share_offered_line_or_operator": 0.01 * i, "n_blocked_999": i,
              "arrival_match_rate": 0.9 + i / 100} for i, hub in enumerate(HUBS)]  # fmt: skip
    pairs += [{"measure": "match_rate", "hub": "Bern", "operator": op, "side": side, "n": 10,
               "n_matched": 9, "match_rate": rate}
              for op, rate in (("RBS", 1.0), ("BLS-bls", 0.993), ("SBB", 0.862))
              for side in ("arrival", "departure")]  # fmt: skip
    pairs.append({"measure": "operator_rule_share", "hub": "Bern", "operator": "RBS->RBS",
                  "n_pairs": 300, "n_rule": 25, "share": 25 / 300})  # fmt: skip
    sources = {
        "srq1_h11_interval_diagnostic": _diagnostic_rows(),
        "ablations": [{"ablation": "beta", "setting": "0.5", "hypothesis": "H11",
                       "value": 0.9, "baseline_value": 0.88, "verdict": "supported",
                       "verdict_changes": "False"},
                      {"ablation": "evidence_interval", "setting": "wilson_hull",
                       "hypothesis": "H11", "value": 0.74, "baseline_value": 0.88,
                       "verdict": "supported", "verdict_changes": "False"},
                      {"ablation": "tnorm", "setting": "min", "hypothesis": "H1a",
                       "value": 0.98, "baseline_value": 0.98, "verdict": "supported",
                       "verdict_changes": "False"}],
        "srq2_official_cells": cells,
        "srq2_official_pairs": pairs,
        "baseline_pincay": [{"quantifier": q, "summarizer": w, "truth": float(q == "most"),
                             "valid": "True"} for q in exp.QUANTIFIERS
                            for w in exp.DELAY_WORDS],
        "srq3_breakdown": _breakdown_rows(((0.81, 600, 486), (0.79, 600, 474))),
        "srq3_revised_breakdown": _breakdown_rows(((0.773, 500, 386), (0.759, 520, 395))),
    }  # fmt: skip
    for name, rows in sources.items():
        if name != drop:
            _write_csv(tables / f"{name}.csv", rows)
    if drop != "slack_grace":  # UC-095: the five slack-grace tables, as `make slack-grace`
        _write_slack_grace(tables)
    if drop != "srq2_change":  # UC-110: the change-rule checks, as `make srq2-change`
        _write_srq2_change(tables)
    if drop != "example_answers":
        (tables / exp.EXAMPLE_ANSWERS).write_text(json.dumps(example or _example_file(META)))
    quality = tmp_path / "quality.json"
    if drop != "quality":
        quality.write_text('{"filters": [{"filter": "period", "before": 5, "after": 4}]}')
    out = tmp_path / "paper" / "numbers.tex"
    out.parent.mkdir()
    return base / "results.json", out, quality


def test_name_part_for_hubs_operators_and_rules():
    assert exp.name_part("Zürich HB") == "ZurichHB"
    assert exp.name_part("BLS-bls") == "BLS" and exp.name_part("RBS->RBS") == "RBStoRBS"
    assert exp.name_part("S1") == "Sone"
    with pytest.raises(ValueError):
        exp.name_part("--")


def test_fmt_prints_zero_counts_as_zero():
    assert exp.fmt(0) == "0" and exp.fmt(0.0) == "0" and exp.fmt(3.0) == "3"
    assert exp.fmt(0.004) == "0.00" and exp.fmt(0.25) == "0.25"


def test_real_export_with_complete_results(tmp_path):
    res, out, quality = _write_real(tmp_path)
    assert exp.export(res, out, quality_path=quality) == 0
    m = _macros(out.read_text())
    # H1.1
    assert (m["HoneoneFewPct"], m["HoneoneFewNHold"], m["HoneoneAboutHalfPct"]) == (
        "90\\%",
        "9",
        "20\\%",
    )
    assert m["HoneoneNGapSlightlyLate"] == "6"
    assert m["HoneoneWilsonHullFewPct"] == "60\\%" and m["HoneoneWilsonHullFewNValid"] == "10"
    assert m["HoneoneDiagDaysCrOneTPct"] == "40\\%"  # int(35 * 0.5 * 0.8) = 14 of 35
    assert (
        m["HoneoneDiagDaysClustersMax"] == "14" and m["HoneoneDiagTrainRunsClustersMedian"] == "116"
    )
    assert m["HoneoneDiagDaysWilsonBindingPct"] == "91\\%"
    assert (m["HoneoneZeroSeDaysAll"], m["HoneoneZeroSeDaysPhatZeroOne"],
            m["HoneoneZeroSeDaysPhatOther"]) == ("5", "4", "1")  # fmt: skip
    assert m["HoneoneDiagDaysWilsonUpperAtZero"] == "0.215"  # z(0.95)^2 / (14 + z^2)
    assert (m["HoneoneAblationN"], m["HoneoneAblationVerdictChanges"]) == ("2", "0")
    assert (m["HoneoneAblationMinPct"], m["HoneoneAblationMaxPct"]) == ("74\\%", "90\\%")
    assert m["HoneoneAblationMinSetting"] == "evidence interval = wilson hull"
    # H2.1 / H2.2
    assert m["HtwooneSafeToAtRisk"] == "12" and m["HtwooneNAgree"] == "21"
    assert (m["HtwooneNFlipsFuzzyStricter"], m["HtwooneNFlipsFuzzyLaxer"]) == ("18", "6")
    assert (m["HtwooneTcellZurichHB"], m["HtwooneTcellBern"], m["HtwooneTcellOlten"]) == (
        "7",
        "6",
        "5",
    )
    assert (m["HtwooneZeroBufferMinPct"], m["HtwooneZeroBufferMaxPct"]) == ("80\\%", "90\\%")
    assert (m["HtwooneLargeBufferMinPct"], m["HtwooneLargeBufferMaxPct"]) == ("30\\%", "50\\%")
    assert m["PairsBernMatchRBSPct"] == "100\\%" and m["PairsBernMatchSBBPct"] == "86\\%"
    assert m["PairsBernMatchBLSDepPct"] == "99\\%"
    assert m["PairsBernRuleRBStoRBSSharePct"] == "8.3\\%" and m["PairsOltenNBlocked"] == "2"
    assert (m["HtwobPointPp"], m["HthreebPointPp"], m["HtwotwoPointPp"]) == (
        "$+12$",
        "$-50$",
        "$+34$",
    )
    # SRQ3: unverifiable-claim share per condition, pooled rows only (UC-082)
    assert (m["SrqthreeStatsOnlyUnverifiablePct"], m["SrqthreeFuzzyGroundedUnverifiablePct"]) == (
        "81\\%",
        "79\\%",
    )
    assert (m["SrqthreeStatsOnlyNUnverifiable"], m["SrqthreeStatsOnlyNClaims"]) == ("486", "600")
    assert m["SrqthreeRevisedStatsOnlyUnverifiablePct"] == "77\\%"
    assert m["SrqthreeRevisedFuzzyGroundedUnverifiablePct"] == "76\\%"
    assert m["SrqthreeRevisedFuzzyGroundedNUnverifiable"] == "395"
    # config
    assert m["CoverageStructuralBoundPct"] == "8.5\\%" and m["CoverageThreshold"] == "0.50"
    # example answers (text escaped for TeX; ranges as in the app's caption)
    assert (m["ExampleMainBadge"], m["ExampleMainOfficial"], m["ExampleMainNotOffered"]) == (
        "At risk",
        "Safe",
        "no",
    )
    assert m["ExampleFlagNotOffered"] == "yes" and m["ExampleFlagOfficialNote"] == "not offered"
    assert m["ExampleMainMargin"] == "7" and m["ExampleMainOfficialMinimum"] == "6"
    assert m["ExampleMainNSentences"] == "4" and m["ExampleMainRangeOne"] == ""
    assert (
        m["ExampleMainSentenceTwo"] == "Few of the IR35 arrivals are late\\_ok \\& 50\\% on time."
    )
    assert m["ExampleMainRangeTwo"] == "3--9\\%" and m["ExampleMainTruthTwo"] == "1"
    # UC-083: the app's range format (one decimal below 1 %), with a TeX dash
    assert (m["ExampleMainRangeThree"], m["ExampleMainRangeFour"]) == ("0.7--0.9\\%", "0.4--2\\%")
    assert m["ExampleFlagSentenceTwo"] == "" and m["ExampleFlagRangeTwo"] == ""
    # generated tables
    tables = out.parent / "tables"
    flips = (tables / "h21_flips.tex").read_text()
    assert "Safe & 10 & 12 & 2 \\\\" in flips and "\\label{tab:h21-flips}" in flips
    buffers = (tables / "h21_buffers.tex").read_text()
    assert (
        "Zürich HB & 7 & 80\\% & 30\\% \\\\" in buffers and "All hubs &  & 90\\% & 40\\%" in buffers
    )
    pairs = (tables / "srq2_pairs.tex").read_text()
    assert "Bern & 200 & 80\\% & 20\\% & 1.0\\% & 1 & 91\\% \\\\" in pairs
    intervals = (tables / "h11_intervals.tex").read_text()
    assert "CR1, $t$ (rule) & 80\\%" in intervals and "median and maximum" in intervals
    assert (
        "evidence\\_interval & wilson\\_hull & 74\\% & supported"
        in (tables / "h11_ablations.tex").read_text()
    )
    assert "On time & 0.00 & 0.00 & 1.00 \\\\" in (tables / "baseline_pincay.tex").read_text()
    for name in ("h11_intervals", "h11_ablations", "h21_flips", "h21_buffers", "srq2_pairs",
                 "baseline_pincay", "data_filters"):  # fmt: skip
        assert "\\placeholder" not in (tables / f"{name}.tex").read_text(), name
    assert i6.check(out.parent) == []


@pytest.mark.parametrize(
    "drop,needle",
    [
        ("srq1_h11_interval_diagnostic", "srq1_h11_interval_diagnostic.csv"),
        ("ablations", "ablations.csv"),
        ("srq2_official_cells", "srq2_official_cells.csv"),
        ("srq2_official_pairs", "srq2_official_pairs.csv"),
        ("baseline_pincay", "baseline_pincay.tex"),
        ("srq3_breakdown", "tables/srq3_breakdown.csv"),
        ("srq3_revised_breakdown", "tables/srq3_revised_breakdown.csv"),
        ("example_answers", "example_answers.json missing"),
        ("quality", "make data-quality"),
    ],
)
def test_real_export_refuses_missing_sources(tmp_path, capsys, drop, needle):
    res, out, quality = _write_real(tmp_path, drop=drop)
    assert exp.export(res, out, quality_path=quality) == 2 and not out.exists()
    err = capsys.readouterr().err
    assert "not exported" in err and needle in err


@pytest.mark.parametrize(
    "example,needle",
    [
        (_example_file(META, sample=True), "made on the synthetic sample"),
        (_example_file({**META, "timestamp": "2026-12-11T00:00:00"}), "made for other results"),
        (_example_file({**META, "git_sha": "bbbb222"}), "made for other results"),
    ],
)
def test_real_export_refuses_sample_or_mismatched_example_file(tmp_path, capsys, example, needle):
    res, out, quality = _write_real(tmp_path, example=example)
    assert exp.export(res, out, quality_path=quality) == 2 and not out.exists()
    err = capsys.readouterr().err
    assert needle in err and "make example-answers" in err


def test_real_export_refuses_missing_detail_but_not_na_fields(tmp_path, capsys):
    import json

    res, out, quality = _write_real(tmp_path)
    results = json.loads(res.read_text())
    assert results["hypotheses"]["H11"]["p"] is not None
    results["hypotheses"]["H11"]["p"] = None  # a field: "--" = not applicable, allowed
    res.write_text(json.dumps(results))
    assert exp.export(res, out, quality_path=quality) == 0
    del results["hypotheses"]["H21"]["details"]["n_fallback"]  # a detail: required
    res.write_text(json.dumps(results))
    assert exp.export(res, out, quality_path=quality) == 2
    assert "\\HtwooneNFallback" in capsys.readouterr().err


def test_sample_export_keeps_dashes_and_placeholder_tables(tmp_path):
    import json

    res = tmp_path / "results.json"
    res.write_text(json.dumps({**SAMPLE, "meta": {**SAMPLE["meta"], "sample": True}}))
    out = tmp_path / "paper" / "numbers.tex"
    out.parent.mkdir()
    assert exp.export(res, out) == 0
    m = _macros(out.read_text())
    assert m["HoneoneFewPct"] == "--" and m["ExampleMainBadge"] == "--"
    assert "\\placeholder{run `make eval`}" in (out.parent / "tables" / "h21_flips.tex").read_text()


def test_sample_export_uses_a_sample_example_file(tmp_path):
    res, out, quality = _write_real(tmp_path, example=_example_file({}, sample=True))
    import json

    results = json.loads(res.read_text())
    results["meta"]["sample"] = True
    res.write_text(json.dumps(results))
    assert exp.export(res, out, quality_path=quality) == 0
    assert _macros(out.read_text())["ExampleMainBadge"] == "At risk"


def test_wilson_upper_bound_uses_the_evidence_ci_level():
    import tempfile

    config = yaml.safe_load((ROOT / "config" / "study.yaml").read_text())

    with tempfile.TemporaryDirectory() as d:
        _write_csv(Path(d) / "srq1_h11_interval_diagnostic.csv", _diagnostic_rows())
        for level, expected in ((0.95, "0.215"), (0.99, "0.322")):
            cfg = {
                **config,
                "mining": {**config["mining"], "evidence_ci_level": level},
                "evaluation": {**config["evaluation"], "alpha": 0.5},
            }  # alpha is not used
            sink = exp.result_tables(_real_results(), Path(d), cfg)
            assert _macros("\n".join(sink.lines))["HoneoneDiagDaysWilsonUpperAtZero"] == expected


def test_example_problem_rules():
    assert exp.example_problem(None, {"meta": META}) == "missing"
    assert "sample" in exp.example_problem(_example_file(META, sample=True), {"meta": META})
    assert exp.example_problem(_example_file(META), {"meta": META}) is None
    assert exp.example_ids() == ["example_main", "example_flag"]


# --- UC-079: I6 on the slides, lengths and thin spaces ------------------------------------


def test_repository_slides_pass_i6():
    assert i6.check(ROOT / "slides") == []
    assert "\\input{../paper/numbers}" in (ROOT / "slides" / "main.tex").read_text()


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


def test_export_checks_the_slides(tmp_path):
    import json

    slides = tmp_path / "slides"
    slides.mkdir()
    (slides / "main.tex").write_text("Flips in 42\\,\\% of cells.\n")
    res = tmp_path / "results.json"
    res.write_text(json.dumps({**SAMPLE, "meta": {**SAMPLE["meta"], "sample": True}}))
    out = tmp_path / "paper" / "numbers.tex"
    out.parent.mkdir()
    assert exp.export(res, out, slides_dir=slides) == 1
    assert _macros(out.read_text())["IsixStatus"] == "fail"


def test_slides_use_only_defined_macros():
    config = yaml.safe_load((ROOT / "config" / "study.yaml").read_text())
    tex = exp.render(exp.placeholder_results()) + "\n".join(
        exp.result_tables(exp.placeholder_results(), None, config).lines
    )
    defined = set(re.findall(r"\\newcommand\{\\(\w+)\}", tex)) | {"LlmModelId", "LlmRevision",
                                                                    "IsixStatus"}  # fmt: skip
    src = (ROOT / "slides" / "main.tex").read_text()
    used = set(re.findall(r"\\((?:H(?:one|two|three)|I(?:one|two|three|four|five|six)|Pairs|"
                          r"Example|Coverage|CILevel)[A-Za-z]*)", src))  # fmt: skip
    assert used and used <= defined, used - defined


# --- UC-079: the H2.1 figure ---------------------------------------------------------------


def test_plot_h21_buffers_writes_a_deterministic_pdf(tmp_path):
    plot = _load("plot_h21_buffers")
    cells = tmp_path / "cells.csv"
    _write_csv(cells, [{"hub": hub, "buffer_min": b, "flipped": str(b == 0.0),
                        "crisp_decision": "safe", "fixed_rule_decision": "at_risk"}
                       for hub in HUBS for b in (0.0, 1.0, 3.0)])  # fmt: skip
    rates = plot.flip_rates(list(__import__("csv").DictReader(cells.open())))
    assert rates["Bern"]["official"] == {0.0: 1.0, 1.0: 0.0, 3.0: 0.0}
    assert rates["Bern"]["fixed_2min"] == {0.0: 1.0, 1.0: 1.0, 3.0: 1.0}
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    assert plot.main(["--cells", str(cells), "--out", str(a)]) == 0
    assert plot.main(["--cells", str(cells), "--out", str(b)]) == 0
    assert a.read_bytes()[:4] == b"%PDF" and a.read_bytes() == b.read_bytes()
    assert plot.main(["--cells", str(tmp_path / "none.csv"), "--out", str(a)]) == 2


def test_make_targets_for_figure_and_example_answers():
    mk = (ROOT / "Makefile").read_text()
    target = mk[mk.index("\npaper-numbers:") :].split("\n\n")[0]
    assert target.index("export_paper_numbers.py") < target.index("plot_h21_buffers.py")
    assert "scripts/example_answers.py" in mk[mk.index("\nexample-answers:") :].split("\n\n")[0]
    ignored = (PAPER / ".gitignore").read_text()
    for name in ("tables/h11_intervals.tex", "tables/h21_flips.tex", "tables/srq2_pairs.tex",
                 "figures/h21_buffer_flips.pdf"):  # fmt: skip
        assert name in ignored


def test_october_check_table_and_macros(tmp_path):
    """D-041: the study period beside the pre-registered October; a given October file that
    does not exist is not exportable; without one the table is a placeholder."""
    import json as _json

    hyps = SAMPLE["hypotheses"]
    first = sorted(hyps)[0]
    october = {"hypotheses": {h: {**v, "point": 0.5} for h, v in hyps.items()},
               "meta": {"git_sha": "f778592d8e71"}}  # fmt: skip
    other = "inconclusive" if hyps[first]["verdict"] != "inconclusive" else "supported"
    october["hypotheses"][first] = {**hyps[first], "verdict": other, "point": 0.1}
    sink = exp.result_tables({"hypotheses": hyps}, None, CONFIG_FOR_TABLES, october=october)
    m = _macros("\n".join(sink.lines))
    base = exp.macro_base(first)
    assert (m[f"Oct{base}Point"], m[f"Oct{base}Verdict"]) == ("0.10", exp.VERDICTS[other])
    assert m["OctoberHypotheses"] == str(len(hyps))
    assert m["OctoberSameVerdicts"] == str(len(hyps) - 1) and m["OctoberGitSha"] == "f778592"
    assert (m["StudyPeriod"], m["StudyDays"]) == ("12 Sep -- 11 Dec 2026", "91")
    table = sink.tables["october_check.tex"]
    assert "\\label{tab:october-check}" in table and f"{first} & " in table
    assert exp.VERDICTS[other] in table and "\\placeholder" not in table
    without = exp.result_tables({"hypotheses": hyps}, None, CONFIG_FOR_TABLES)
    assert "\\placeholder" in without.tables["october_check.tex"]
    assert not any("october" in x for x in without.missing)

    out = tmp_path / "paper" / "numbers.tex"
    out.parent.mkdir()
    results = tmp_path / "results.json"
    results.write_text(_json.dumps({**SAMPLE, "meta": {**SAMPLE["meta"], "sample": True}}))
    assert exp.export(results, out, october_path=tmp_path / "missing.json") == 2
    (tmp_path / "october.json").write_text(_json.dumps(october))
    assert exp.export(results, out, october_path=tmp_path / "october.json") == 0
    assert "tab:october-check" in (out.parent / "tables" / "october_check.tex").read_text()


def test_h21c_change_rule_macros_and_tables(tmp_path):
    """UC-109 (D-045): H2.1 / H2.2 on the change rule -> `\\Htwoonec...`, `\\Htwotwoc...`,
    tables/h21c_flips.tex and tables/h21c_spare.tex."""
    res, out, quality = _write_real(tmp_path)
    assert exp.export(res, out, quality_path=quality) == 0
    m = _macros(out.read_text())
    assert (exp.macro_base("H21c"), exp.macro_base("H22c")) == ("Htwoonec", "Htwotwoc")
    assert m["ChangeRuleRiskyToSafe"] == "3"
    assert m["ChangeRuleCrispRiskyPct"] == "19\\%" and m["ChangeRuleFuzzyRiskyPct"] == "3.0\\%"
    assert m["ChangeRuleBernSpareZeroPct"] == "50\\%"
    assert m["ChangeRuleCIPct"] == "[20.0\\%, 30.0\\%]"  # one decimal: narrow interval
    assert m["HtwotwocPointPp"]
    flips = (out.parent / "tables" / "h21c_flips.tex").read_text()
    assert "change rule" in flips and "GENERATED" in flips
    spare = (out.parent / "tables" / "h21c_spare.tex").read_text()
    assert "$b=6+$" in spare and "All hubs" in spare


def test_change_rule_train_view_and_check_macros(tmp_path):
    """UC-110: the official train view against the change rules (`\\ChangeRuleTrain...`) and
    the checks of the soft edge (width, cut points, cancelled days) for the final report."""
    res, out, quality = _write_real(tmp_path)
    assert exp.export(res, out, quality_path=quality) == 0
    m = _macros(out.read_text())
    assert m["ChangeRuleTrainFlipPct"] == "33\\%"
    assert m["ChangeRuleTrainCIPct"] == "[33.1\\%, 33.8\\%]"
    assert (m["ChangeRuleTrainN"], m["ChangeRuleTrainNMoreCautious"]) == ("65507", "9896")
    assert m["ChangeRuleTrainSmallNFlips"] == "21885"
    assert m["ChangeRuleTrainViewRiskyPct"] == "6.0\\%"
    assert (m["ChangeRuleWidthHalfPct"], m["ChangeRuleWidthTwoPct"]) == ("2.1\\%", "12\\%")
    assert (m["ChangeRuleCutStrictPct"], m["ChangeRuleCutRegisteredPct"],
            m["ChangeRuleCutLenientPct"]) == ("5.5\\%", "4.2\\%", "3.8\\%")  # fmt: skip
    assert m["ChangeRuleCancelledMissedPct"] == "3.8\\%"


def test_real_export_refuses_missing_change_rule_checks(tmp_path, capsys):
    """Real results need the srq2_change check tables: the report quotes them."""
    res, out, quality = _write_real(tmp_path, drop="srq2_change")
    assert exp.export(res, out, quality_path=quality) == 2
    assert "\\ChangeRuleWidthHalfPct" in capsys.readouterr().err
