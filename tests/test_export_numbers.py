"""results.json -> paper/numbers.tex macros, and invariant I6 (no hard-coded numbers)."""

from __future__ import annotations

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
                               r"|Study|Results|CILevel|Width|Cut|Cancelled)[A-Za-z]*)",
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


def test_skeleton_structure():
    """UC-110: the final report, two-column, structured as Pincay et al. (2021), no appendix."""
    main = (PAPER / "main.tex").read_text()
    assert "\\documentclass[sigconf" in main and "{acmart}" in main
    assert "\\citestyle{acmauthoryear}" in main and "\\input{numbers}" in main
    src = _tex_sources()
    for title in ("Introduction", "Theoretical Background", "Method and Artifact Design",
                  "Results", "User Feedback", "Discussion", "Limitations", "Lessons Learned",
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
