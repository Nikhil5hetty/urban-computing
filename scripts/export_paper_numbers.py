#!/usr/bin/env python3
"""Export results/results.json to paper/numbers.tex (LaTeX macros), then check I6.

    make paper-numbers                                     # results.json -> numbers.tex
    python3 scripts/export_paper_numbers.py --placeholder  # no results yet: macros = --

Macro names derive deterministically from ids: digits become words, so hypothesis `H1a`
gives `\\HoneaPoint`, `\\HoneaCILow`, `\\HoneaCIHigh`, `\\HoneaCI`, `\\HoneaP`, `\\HoneaValue`,
`\\HoneaVerdict`, and invariant `I3` gives `\\IthreeStatus`. Provenance: `\\ResultsGitSha`,
`\\ResultsConfigHash`, `\\ResultsSample`, `\\ResultsBanner` (a warning on synthetic results).

Also `\\CILevel` (e.g. "95\\%", from `evaluation.alpha` in config/study.yaml), the
details the paper text quotes (`HYPOTHESIS_DETAILS`, `INVARIANT_DETAILS`, e.g.
`\\HoneaNLowCoverage`, `\\IfourVocabularyGapAnswers`, shares as `\\HoneaPointPct`;
always defined, "--" when missing), `\\LlmModelId` / `\\LlmRevision` from the config, and
the generated table paper/tables/data_filters.tex from data/interim/quality.json (UC-012;
a placeholder row when it does not exist). UC-072.

Formatting: point, CI and value with 2 decimals (integers without), p with 3 decimals or
"< 0.001"; missing values as "--". Nothing is written and the exit code is 2 if any
invariant failed, or if the results are real (not `meta.sample`) and any verdict is
`blocked_by_invariant`, i.e. a required invariant is missing or failed (docs/evaluation.md
§2.2). Sample results still export, with the red banner. After writing, I6
(scripts/check_paper_numbers.py) runs; its result is `\\IsixStatus`, a failure gives exit 1.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_paper_numbers  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "results.json"
OUT = ROOT / "paper" / "numbers.tex"
HYPOTHESES = ROOT / "eval" / "hypotheses.yaml"
CONFIG = ROOT / "config" / "study.yaml"
try:  # the runner's list of invariants required for real results (UC-053)
    from urban_computing.evaluation.run import _REAL_INVARIANTS as REQUIRED_REAL
except ImportError:  # pragma: no cover - package not installed
    REQUIRED_REAL = ("I1", "I2", "I3", "I4", "I5")

QUALITY = ROOT / "data" / "interim" / "quality.json"
OCTOBER = ROOT / "results_october" / "results.json"  # D-041: the pre-registered period
OCTOBER_TABLE = "october_check.tex"
DATA_TABLE = ROOT / "paper" / "tables" / "data_filters.tex"
SLIDES = ROOT / "slides"  # I6 also covers the slide deck (UC-079)

# Details the paper text quotes (UC-072). Always defined, "--" when missing, so the paper
# compiles with placeholder or partial results. Macro = id base + CamelCase key, e.g.
# H1a `n_low_coverage` -> `\HoneaNLowCoverage`; I4 `vocabulary_gap_answers` ->
# `\IfourVocabularyGapAnswers`. Keys in PCT_KEYS also get a `...Pct` macro ("12\%").
HYPOTHESIS_DETAILS = {
    "H1a": ("n_valid", "n_low_coverage", "n_small_n_valid"),
    "H1b": ("n_cases_not_small_n",),
    "H1c": (
        "n_top",
        "n_overlap",
        "n_union",
        "cutoff_truth",
        "n_tied_at_cutoff_truth",
        "cutoff_quality",
        "n_tied_at_cutoff_quality",
    ),  # fmt: skip
    "H2a": ("n_cells", "n_flips", "n_compared", "n_fallback"),
    "H2b": ("n_between",),
    "H3a": ("n_outputs", "n_claims", "n_unverifiable", "unverifiable_rate"),
    "H3b": ("n_paired_questions", "wilcoxon_p"),
    "H3c": ("n_compared", "n_disagreements", "crisp_false_fuzzy_true", "crisp_true_fuzzy_false"),
    # Post-hoc SRQ1 revision "H1.1" (UC-075, D-032): `\HoneoneNValid`, ...
    "H11": (
        "n_valid",
        "n_hold",
        "n_fail_evidence",
        "n_valid_coverage_ok",
        "n_hold_coverage_ok",
        "share_hold_coverage_ok",
        "n_structural",
        "n_gap_total",
        "n_cells",
    ),
    # Post-hoc SRQ2 realignment "H2.1" / "H2.2" (UC-076, D-033): `\HtwooneNCells`, ...
    "H21": (
        "n_cells",
        "n_compared",
        "n_flips",
        "n_fallback",
        "n_cells_lt20_usable",
        "n_excluded_t_pair_above_margin",
        "n_below_official_minimum",
        "h2a_point",
        "flip_rate_fixed_2min",
        "arrival_match_rate",
    ),
    # Post-hoc SRQ3 on the revised rules "H3.1"-"H3.3" (UC-080, D-034): the keys of H3a-H3c.
    "H31": ("n_outputs", "n_claims", "n_unverifiable", "unverifiable_rate"),
    "H32": ("n_paired_questions", "wilcoxon_p"),
    "H33": ("n_compared", "n_disagreements", "crisp_false_fuzzy_true", "crisp_true_fuzzy_false"),
    "H22": (
        "n_small",
        "n_flips_small",
        "flip_rate_small",
        "n_large",
        "n_flips_large",
        "flip_rate_large",
        "n_between",
    ),
    # Post-hoc SRQ2 on the change rule "H2.1 / H2.2 (change rule)" (UC-109, D-045):
    # `\HtwoonecNPatterns`, ... (ids H21c / H22c -> `\Htwoonec...`, `\Htwotwoc...`).
    "H21c": (
        "n_patterns",
        "n_flips",
        "n_fuzzy_more_cautious",
        "n_fuzzy_more_lenient",
        "n_days",
        "n_cancelled_days_left_out",
    ),
    "H22c": (
        "n_small",
        "n_flips_small",
        "flip_rate_small",
        "n_large",
        "n_flips_large",
        "flip_rate_large",
        "n_between",
        "n_fuzzy_more_lenient_small",
        "n_fuzzy_more_cautious_large",
    ),
}
INVARIANT_DETAILS = {
    "I4": ("answers", "explanation_sentences", "vocabulary_gap_answers"),
    "I5": ("arrivals", "punctual", "value"),
}
P_KEYS = ("wilcoxon_p",)
PCT_KEYS = (
    "unverifiable_rate",
    "value",
    "share_hold_coverage_ok",
    "h2a_point",
    "flip_rate_fixed_2min",
    "arrival_match_rate",
    "flip_rate_small",
    "flip_rate_large",
)
POINT_PCT = (
    "H1a",
    "H2a",
    "H3a",
    "H3c",
    "H11",
    "H21",
    "H31",
    "H33",
    "H21c",
)  # shares: `\HoneaPointPct`, `\HoneaCIPct`
# A second result of the same hypothesis reported next to the headline (UC-077, D-032 R2):
# details[key] with point, ci_low, ci_high, verdict, n_valid, n_hold ->
# `\HoneoneWilsonHullPoint`, `...CI`, `...PointPct`, `...CIPct`, `...Verdict`, `...NValid`,
# `...NHold` (the registered Batch E rule of H1.1).
NESTED_RESULTS = {"H11": (("registered_wilson_hull", "WilsonHull"),)}

DIGITS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
FIELDS = (("point", "Point"), ("ci_low", "CILow"), ("ci_high", "CIHigh"), ("p", "P"),
          ("value", "Value"))  # fmt: skip
VERDICTS = {
    "supported": "supported",
    "not_supported": "not supported",
    "inconclusive": "inconclusive",
    "not_run": "not run",
    "blocked_by_invariant": "blocked by invariant",
}
MISSING = "--"


def macro_base(identifier: str) -> str:
    """`H1a` -> `Honea`, `I6` -> `Isix`: digits spelled out, letters kept (TeX-safe)."""
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", identifier):
        raise ValueError(f"id {identifier!r} cannot become a LaTeX macro name")
    return "".join(DIGITS[int(ch)] if ch.isdigit() else ch for ch in identifier)


def fmt(x: Any, kind: str = "num") -> str:
    """Number -> paper text. kind: 'num' (2 decimals, integers as is) or 'p' (3 decimals)."""
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return MISSING
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise ValueError(f"not a number: {x!r}")
    if kind == "p":
        return "$<$ 0.001" if x < 0.001 else f"{x:.3f}"
    if float(x).is_integer() and (abs(x) >= 1 or x == 0):  # counts: 0, not 0.00
        return str(int(x))
    return f"{x:.2f}"


def _tex_escape(text: str) -> str:
    return re.sub(r"([&%$#_{}])", r"\\\1", text)


def _def(name: str, body: str) -> str:
    return f"\\newcommand{{\\{name}}}{{{body}}}"


def camel(key: str) -> str:
    """`n_low_coverage` -> `NLowCoverage`, `r1` -> `Rone` (TeX-safe macro suffix)."""
    if not re.fullmatch(r"[A-Za-z0-9_]+", key):
        raise ValueError(f"key {key!r} cannot become a LaTeX macro suffix")
    word = "".join(p[:1].upper() + p[1:] for p in key.split("_") if p)
    return "".join(DIGITS[int(ch)] if ch.isdigit() else ch for ch in word)


def pct(x: Any) -> str:
    """Share in [0, 1] -> "12\\%" (integer percent; one decimal below 10\\%), "--" if missing."""
    if x is None or isinstance(x, bool) or not isinstance(x, (int, float)):
        return MISSING
    if not math.isfinite(x):
        return MISSING
    v = 100 * x
    return f"{v:.1f}\\%" if 0 < abs(v) < 10 else f"{v:.0f}\\%"


def _number(x: Any) -> Any:
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _detail_lines(base: str, details: Mapping[str, Any], keys: tuple[str, ...]) -> list[str]:
    lines = []
    for key in keys:
        value = _number(details.get(key))
        lines.append(_def(f"{base}{camel(key)}", fmt(value, "p" if key in P_KEYS else "num")))
        if key in PCT_KEYS:
            lines.append(_def(f"{base}{camel(key)}Pct", pct(value)))
    return lines


def _nested_lines(base: str, r: Mapping[str, Any]) -> list[str]:
    """Point, CI (number and percent), verdict and counts of a nested result (always defined)."""
    point, lo, hi = (_number(r.get(k)) for k in ("point", "ci_low", "ci_high"))
    ci = MISSING if MISSING in (fmt(lo), fmt(hi)) else f"[{fmt(lo)}, {fmt(hi)}]"
    ci_pct = MISSING if MISSING in (pct(lo), pct(hi)) else f"[{pct(lo)}, {pct(hi)}]"
    verdict = r.get("verdict") or "not_run"
    return [
        _def(f"{base}Point", fmt(point)),
        _def(f"{base}CI", ci),
        _def(f"{base}PointPct", pct(point)),
        _def(f"{base}CIPct", ci_pct),
        _def(f"{base}Verdict", VERDICTS.get(verdict, _tex_escape(str(verdict)))),
        _def(f"{base}NValid", fmt(_number(r.get("n_valid")))),
        _def(f"{base}NHold", fmt(_number(r.get("n_hold")))),
    ]


def _detail_macros(results: Mapping[str, Any]) -> list[str]:
    """Macros for the details quoted in the paper text (always defined; "--" if missing)."""
    hyps = results.get("hypotheses") or {}
    lines = ["% Details quoted in the text (UC-072)."]
    for hid, keys in HYPOTHESIS_DETAILS.items():
        h = hyps.get(hid) or {}
        base = macro_base(hid)
        lines += _detail_lines(base, h.get("details") or {}, keys)
        if hid in POINT_PCT:
            lo, hi = pct(_number(h.get("ci_low"))), pct(_number(h.get("ci_high")))
            lines.append(_def(f"{base}PointPct", pct(_number(h.get("point")))))
            lines.append(_def(f"{base}CIPct", MISSING if MISSING in (lo, hi) else f"[{lo}, {hi}]"))
    for hid, nested in NESTED_RESULTS.items():
        details = (hyps.get(hid) or {}).get("details") or {}
        for key, suffix in nested:
            lines += _nested_lines(f"{macro_base(hid)}{suffix}", details.get(key) or {})
    inv = results.get("invariant_details") or {}
    for iid, keys in INVARIANT_DETAILS.items():
        lines += _detail_lines(macro_base(iid), inv.get(iid) or {}, keys)
    i4 = inv.get("I4") or {}
    gap, answers = _number(i4.get("vocabulary_gap_answers")), _number(i4.get("answers"))
    lines.append(_def("IfourVocabularyGapPct", pct(gap / answers) if gap is not None and answers
                      else MISSING))  # fmt: skip
    return lines


def data_table(quality: Mapping[str, Any] | None) -> str:
    """paper/tables/data_filters.tex: the cumulative filters of docs/data-quality.md (UC-012
    quality.json), or a placeholder row when the real-data report is not available."""
    rows = (quality or {}).get("filters") or []
    body = [
        f"    {_tex_escape(str(r['filter']))} & {fmt(_number(r.get('before')))} & "
        f"{fmt(_number(r.get('after')))} \\\\"
        for r in rows
    ] or [f"    \\placeholder{{run make data-quality}} & {MISSING} & {MISSING} \\\\"]
    return "\n".join([
        "% GENERATED by scripts/export_paper_numbers.py from data/interim/quality.json.",
        "\\begin{table}[h]",
        "  \\caption{Cumulative filters from the raw stop events to the measured train",
        "  arrivals used in the study (docs/data-quality.md).}",
        "  \\label{tab:data-filters}",
        "  \\begin{tabular}{lrr}",
        "    \\toprule",
        "    Filter & Before & After \\\\",
        "    \\midrule",
        *body,
        "    \\bottomrule",
        "  \\end{tabular}",
        "\\end{table}",
    ]) + "\n"  # fmt: skip


# --------------------------------------------------------------------- UC-079 result tables
# Macros and generated tables from results/tables/*.csv, the H1.1 / H2.1 details in
# results.json, the config and the example answers (scripts/example_answers.py). Always
# defined ("--" or a placeholder table when the source is missing); a real build refuses
# to export if any of them is missing (`_strict_missing`).

QUANTIFIERS = ("few", "about_half", "most")
QUANTIFIER_LABEL = {"few": "few", "about_half": "about half", "most": "most"}
INTERVALS = (("wilson_hull", "WilsonHull", "Wilson hull (registered)"),
             ("cr1_z", "CrOneZ", "CR1, $z$"),
             ("cr1_t", "CrOneT", "CR1, $t$ (rule)"),
             ("wilson", "Wilson", "Wilson, $G$ trials"))  # fmt: skip
CLUSTERINGS = (("train_runs", "TrainRuns", "train runs"), ("days", "Days", "operating days"))
DECISIONS = (("safe", "Safe"), ("at_risk", "At risk"), ("risky", "Risky"))
DELAY_WORDS = ("on_time", "slightly_late", "late", "very_late")
DELAY_LABEL = {"on_time": "On time", "slightly_late": "Slightly late", "late": "Late",
               "very_late": "Very late"}  # fmt: skip
SLOTS = ("One", "Two", "Three", "Four")  # explanation sentences of an example answer
PP_HYPOTHESES = ("H2b", "H3b", "H22", "H32", "H22c")  # differences of shares -> `\HtwobPointPp`
EXAMPLES_FILE = ROOT / "eval" / "examples.jsonl"
EXAMPLE_ANSWERS = "example_answers.json"
EXAMPLE_HINT = "run `make example-answers` on real data, after `make eval`"
EVAL_HINT = "run `make eval`"
try:  # H2.2's large-buffer group (b >= 3 min), the same constant as the experiment
    from urban_computing.evaluation.srq2_official import LARGE_BUFFER_MIN
except ImportError:  # pragma: no cover - package not installed
    LARGE_BUFFER_MIN = 3.0


def name_part(text: str) -> str:
    """'Zürich HB' -> 'ZurichHB', 'BLS-bls' -> 'BLS', 'RBS->RBS' -> 'RBStoRBS' (TeX-safe)."""
    import unicodedata

    text = text.replace("->", "to")
    if "-" in text:
        text = text.split("-")[0]
    ascii_ = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    word = "".join(ch for ch in ascii_ if ch.isalnum())
    if not word:
        raise ValueError(f"{text!r} cannot become part of a LaTeX macro name")
    return "".join(DIGITS[int(ch)] if ch.isdigit() else ch for ch in word)


class _Sink:
    """Collects macro definitions, generated tables and what is missing (with a hint)."""

    def __init__(self) -> None:
        self.lines: list[str] = ["", "% Result tables, config and example answers (UC-079)."]
        self.tables: dict[str, str] = {}
        self.missing: list[str] = []

    def put(self, name: str, body: str, hint: str) -> None:
        self.lines.append(_def(name, body))
        if body == MISSING:
            self.missing.append(f"\\{name} ({hint})")

    def num(self, name: str, x: Any, hint: str, kind: str = "num") -> None:
        self.put(name, fmt(_number(x), kind), hint)

    def pct(self, name: str, x: Any, hint: str) -> None:
        self.put(name, pct(_number(x)), hint)

    def text(self, name: str, s: Any, hint: str) -> None:
        self.put(name, MISSING if s is None else _tex_escape(str(s)), hint)

    def table(self, filename: str, text: str, ok: bool, hint: str) -> None:
        self.tables[filename] = text
        if not ok:
            self.missing.append(f"tables/{filename} ({hint})")


def _read_csv(tables_dir: Path | None, name: str) -> list[dict[str, str]] | None:
    import csv

    if tables_dir is None or not (tables_dir / f"{name}.csv").exists():
        return None
    with (tables_dir / f"{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _float(value: Any) -> float | None:
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _latex_table(source: str, caption: str, label: str, spec: str, header: list[str],
                 rows: list[list[str]], placeholder: str | None = None,
                 top: list[str] | None = None) -> str:  # fmt: skip
    """A booktabs table (GENERATED header). `placeholder` replaces the rows when the source
    is missing; `top` is an optional header row above `header` (e.g. multicolumn groups)."""
    body = [f"    {' & '.join(r)} \\\\" for r in rows]
    if placeholder is not None:
        cells = [f"\\placeholder{{{placeholder}}}"] + [MISSING] * (len(header) - 1)
        body = [f"    {' & '.join(cells)} \\\\"]
    return "\n".join([
        f"% GENERATED by scripts/export_paper_numbers.py from {source} - do not edit (I6).",
        "\\begin{table}[h]",
        f"  \\caption{{{caption}}}",
        f"  \\label{{{label}}}",
        f"  \\begin{{tabular}}{{{spec}}}",
        "    \\toprule",
        *(top or []),
        f"    {' & '.join(header)} \\\\",
        "    \\midrule",
        *body,
        "    \\bottomrule",
        "  \\end{tabular}",
        "\\end{table}",
    ]) + "\n"  # fmt: skip


def _h11_macros(sink: _Sink, results: Mapping[str, Any], tables_dir: Path | None,
                config: Mapping[str, Any]) -> None:  # fmt: skip
    """H1.1: by quantifier (CR1-t and the registered Wilson hull), the interval diagnostic
    (macros + tables/h11_intervals.tex), zero-SE split, the vocabulary gap by word and the
    H11 ablation rows (macros + tables/h11_ablations.tex)."""
    details = ((results.get("hypotheses") or {}).get("H11") or {}).get("details") or {}
    src = "results.json H11; " + EVAL_HINT
    by_q = details.get("by_quantifier") or {}
    for q in QUANTIFIERS:
        r = by_q.get(q) or {}
        sink.pct(f"Honeone{camel(q)}Pct", r.get("point"), src)
        sink.num(f"Honeone{camel(q)}NHold", r.get("n_hold"), src)
        sink.num(f"Honeone{camel(q)}NValid", r.get("n_valid"), src)
    gaps = details.get("n_gap_by_word") or {}
    for word in dict.fromkeys([*DELAY_WORDS, *gaps]):
        sink.num(f"HoneoneNGap{camel(word)}", gaps.get(word), src)

    rows = _read_csv(tables_dir, "srq1_h11_interval_diagnostic")
    src = "tables/srq1_h11_interval_diagnostic.csv; " + EVAL_HINT

    def row(cl: str, interval: str, measure: str, subset: str) -> dict[str, str]:
        for r in rows or []:
            if (r.get("clustering"), r.get("interval"), r.get("measure"), r.get("subset")) == (
                cl, interval, measure, subset):  # fmt: skip
                return r
        return {}

    def share(cl: str, interval: str, subset: str) -> float | None:
        return _float(row(cl, interval, "share_hold", subset).get("value"))

    for q in QUANTIFIERS:
        r = row("train_runs", "wilson_hull", "share_hold", q)
        sink.pct(f"HoneoneWilsonHull{camel(q)}Pct", _float(r.get("value")), src)
        sink.num(f"HoneoneWilsonHull{camel(q)}NHold", _float(r.get("k")), src)
        sink.num(f"HoneoneWilsonHull{camel(q)}NValid", _float(r.get("n")), src)
    for cl, cl_name, _ in CLUSTERINGS:
        base = f"HoneoneDiag{cl_name}"
        for interval, iv_name, _ in INTERVALS:
            sink.pct(f"{base}{iv_name}Pct", share(cl, interval, "all"), src)
        for stat in ("min", "median", "max"):
            value = _float(row(cl, "", "clusters_per_summary", stat).get("value"))
            sink.num(f"{base}Clusters{camel(stat)}", value, src)
        binding = row(cl, "wilson_hull", "binding_side", "wilson")
        sink.pct(f"{base}WilsonBindingPct", _float(binding.get("value")), src)
        sink.num(f"{base}NFailWilsonHull", _float(binding.get("n")), src)
        for subset, suffix in (("all", "All"), ("p_hat_0_or_1", "PhatZeroOne"),
                               ("p_hat_other", "PhatOther")):  # fmt: skip
            k = _float(row(cl, "cr1_t", "zero_variation_guard", subset).get("k"))
            sink.num(f"HoneoneZeroSe{cl_name}{suffix}", k, src)
    # Wilson's upper bound at p_hat = 0 with G = the largest number of day clusters:
    # z^2 / (G + z^2), z at the evidence check's level (mining.evidence_ci_level).
    g_max = _float(row("days", "", "clusters_per_summary", "max").get("value"))
    level = _float((config.get("mining") or {}).get("evidence_ci_level"))
    upper = None
    if g_max and level:
        from statistics import NormalDist

        z = NormalDist().inv_cdf(1 - (1 - level) / 2)
        upper = z * z / (g_max + z * z)
    sink.put("HoneoneDiagDaysWilsonUpperAtZero", MISSING if upper is None else f"{upper:.3f}",
             src)  # fmt: skip

    subsets = ("all", *QUANTIFIERS)
    header = ["Interval", *[QUANTIFIER_LABEL.get(x, x) for _ in CLUSTERINGS for x in subsets]]
    top = ["    & " + " & ".join(f"\\multicolumn{{{len(subsets)}}}{{c}}{{{lab.capitalize()}}}"
                                 for _, _, lab in CLUSTERINGS) + " \\\\",
           "    " + " ".join(f"\\cmidrule(lr){{{2 + k * w}-{1 + (k + 1) * w}}}"
                             for k in range(len(CLUSTERINGS)) if (w := len(subsets)))]  # fmt: skip
    body = [[label] + [pct(share(cl, interval, x)) for cl, _, _ in CLUSTERINGS for x in subsets]
            for interval, _, label in INTERVALS]  # fmt: skip
    clusters = {cl: [fmt(_float(row(cl, "", "clusters_per_summary", x).get("value")))
                     for x in ("median", "max")] for cl, _, _ in CLUSTERINGS}  # fmt: skip
    sink.table("h11_intervals.tex", _latex_table(
        "results/tables/srq1_h11_interval_diagnostic.csv",
        "H1.1 under four evidence intervals: share of valid summaries that hold, overall and "
        "by quantifier, with train-run and operating-day clusters (descriptive, no verdict; "
        "D-032 R2; the registered rule is the Wilson hull, the rule since R2 is CR1 with $t$). "
        f"Clusters per summary, median and maximum: train runs "
        f"{clusters['train_runs'][0]} and {clusters['train_runs'][1]}, days "
        f"{clusters['days'][0]} and {clusters['days'][1]}.",
        "tab:h11-intervals", "l" + "r" * (len(header) - 1), header, body,
        None if rows else EVAL_HINT, top), bool(rows), src)  # fmt: skip

    abl = [r for r in _read_csv(tables_dir, "ablations") or [] if r.get("hypothesis") == "H11"]
    src = "tables/ablations.csv (H11 rows); " + EVAL_HINT
    values = [(v, r) for r in abl if (v := _float(r.get("value"))) is not None]
    sink.num("HoneoneAblationN", len(abl) if abl else None, src)
    changes = sum(r.get("verdict_changes") == "True" for r in abl) if abl else None
    sink.num("HoneoneAblationVerdictChanges", changes, src)
    lo = min(values, key=lambda t: t[0]) if values else None
    hi = max(values, key=lambda t: t[0]) if values else None
    for tag, item in (("Min", lo), ("Max", hi)):
        sink.pct(f"HoneoneAblation{tag}Pct", item[0] if item else None, src)
        setting = (
            None
            if item is None
            else (
                f"{item[1]['ablation'].replace('_', ' ')} = {item[1]['setting'].replace('_', ' ')}"
            )
        )
        sink.text(f"HoneoneAblation{tag}Setting", setting, src)
    baseline = _float(abl[0].get("baseline_value")) if abl else None
    sink.table("h11_ablations.tex", _latex_table(
        "results/tables/ablations.csv",
        f"H1.1 ablations: share of valid summaries that hold under each setting (the rule "
        f"gives {pct(baseline)}); verdict by the H1.1 decision rule.",
        "tab:h11-ablations", "llrl", ["Ablation", "Setting", "Share that holds", "Verdict"],
        [[_tex_escape(r["ablation"]), _tex_escape(r["setting"]), pct(_float(r["value"])),
          VERDICTS.get(r.get("verdict", ""), _tex_escape(r.get("verdict", "")))] for r in abl],
        None if abl else EVAL_HINT), bool(abl), src)  # fmt: skip


def _hubs(config: Mapping[str, Any], found: list[str]) -> list[str]:
    order = list((config.get("connections") or {}).get("hubs") or [])
    return [h for h in order if h in found] + sorted(h for h in found if h not in order)


def _h21_macros(sink: _Sink, results: Mapping[str, Any], tables_dir: Path | None,
                config: Mapping[str, Any]) -> None:  # fmt: skip
    """H2.1 / H2.2: flip matrix (tables/h21_flips.tex), flip rate per hub x buffer with
    T_cell (tables/h21_buffers.tex), the pairs per hub (tables/srq2_pairs.tex), the SJYID
    match rate per hub x operator, the operator rules' shares."""
    details = ((results.get("hypotheses") or {}).get("H21") or {}).get("details") or {}
    src = "results.json H21; " + EVAL_HINT
    fm = details.get("flip_matrix") or {}
    counts = {(c, f): _number((fm.get(c) or {}).get(f)) for c, _ in DECISIONS
              for f, _ in DECISIONS}  # fmt: skip
    complete = bool(fm) and all(v is not None for v in counts.values())
    for (c, f), v in counts.items():
        sink.num(f"Htwoone{camel(c)}To{camel(f)}", v, src)
    order = [d for d, _ in DECISIONS]
    groups = {"Agree": lambda i, j: i == j, "FuzzyStricter": lambda i, j: j > i,
              "FuzzyLaxer": lambda i, j: j < i}  # fmt: skip
    for tag, test in groups.items():
        total = sum(v for (c, f), v in counts.items() if test(order.index(c), order.index(f))
                    ) if complete else None  # fmt: skip
        sink.num(f"HtwooneNFlips{tag}" if tag != "Agree" else "HtwooneNAgree", total, src)
    sink.table("h21_flips.tex", _latex_table(
        "results/results.json (H21 flip_matrix)",
        "H2.1 cells by verdict (official minimum transfer time, D-033): rows the crisp "
        "official view, columns the perception-aware fuzzy view; off-diagonal cells flip.",
        "tab:h21-flips", "lrrr", ["Crisp $\\downarrow$ / fuzzy $\\rightarrow$",
                                   *[lab for _, lab in DECISIONS]],
        [[lab, *[fmt(counts[(c, f)]) for f, _ in DECISIONS]] for c, lab in DECISIONS],
        None if complete else EVAL_HINT), complete, src)  # fmt: skip

    cells = _read_csv(tables_dir, "srq2_official_cells")
    csrc = "tables/srq2_official_cells.csv; " + EVAL_HINT
    by_hub = details.get("flip_rate_by_hub_buffer") or {}
    hubs = _hubs(config, list(by_hub) or sorted({c["hub"] for c in cells or []}))
    t_cell: dict[str, float | None] = {}
    for hub in hubs or _hubs(config, list((config.get("connections") or {}).get("hubs") or [])):
        values = {_float(c.get("t_cell_min")) for c in cells or [] if c.get("hub") == hub
                  and c.get("t_cell_source") == "stop"}  # fmt: skip
        t_cell[hub] = values.pop() if len(values) == 1 else None
        sink.num(f"HtwooneTcell{name_part(hub)}", t_cell[hub], csrc)
    buffers = sorted({float(b) for r in by_hub.values() for b in r})

    def rate(hub: str, b: float) -> dict[str, Any]:
        r = by_hub.get(hub) or {}
        return r.get(f"{b:g}") or r.get(str(b)) or r.get(str(int(b))) or {}

    zero = [_number(rate(h, 0.0).get("flip_rate")) for h in hubs]
    large = [_number(rate(h, b).get("flip_rate")) for h in hubs for b in buffers
             if b >= LARGE_BUFFER_MIN]  # fmt: skip
    for tag, xs in (("ZeroBuffer", zero), ("LargeBuffer", large)):
        xs = [x for x in xs if x is not None]
        sink.pct(f"Htwoone{tag}MinPct", min(xs) if xs else None, src)
        sink.pct(f"Htwoone{tag}MaxPct", max(xs) if xs else None, src)
    ok = bool(by_hub) and bool(cells) and all(t_cell.get(h) is not None for h in hubs)
    body = []
    for hub in hubs:
        body.append(
            [
                _tex_escape(hub),
                fmt(t_cell.get(hub)),
                *[pct(_number(rate(hub, b).get("flip_rate"))) for b in buffers],
            ]
        )
    all_row = ["All hubs", ""]
    for b in buffers:
        n = sum(_number(rate(h, b).get("n")) or 0 for h in hubs)
        k = sum(_number(rate(h, b).get("n_flips")) or 0 for h in hubs)
        all_row.append(pct(k / n) if n else MISSING)
    ns = sorted({_number(rate(h, b).get("n")) for h in hubs for b in buffers} - {None})
    n_text = fmt(ns[0]) if len(ns) == 1 else ", ".join(fmt(n) for n in ns) or MISSING
    sink.table("h21_buffers.tex", _latex_table(
        "results/results.json (H21) and results/tables/srq2_official_cells.csv",
        "H2.1 flip rate by hub and buffer $b$ above the official minimum $T_{\\text{cell}}$ "
        f"(margin $= T_{{\\text{{cell}}}} + b$, minutes; {n_text} cells per hub and buffer).",
        "tab:h21-buffers", "lr" + "r" * len(buffers),
        ["Hub", "$T_{\\text{cell}}$", *[f"$b={fmt(b) if b else '0'}$" for b in buffers]],
        body + ([all_row] if body else []), None if ok else EVAL_HINT), ok,
        csrc)  # fmt: skip

    rows = _read_csv(tables_dir, "srq2_official_pairs")
    psrc = "tables/srq2_official_pairs.csv; " + EVAL_HINT
    summary = {r["hub"]: r for r in rows or [] if r.get("measure") == "hub_summary"}
    phubs = _hubs(config, list(summary))
    fields = (("n_pairs", "NPairs", "num"), ("share_offered", "OfferedPct", "pct"),
              ("share_below_t", "BelowTPct", "pct"),
              ("share_offered_line_or_operator", "LineOrOperatorPct", "pct"),
              ("n_blocked_999", "NBlocked", "num"),
              ("arrival_match_rate", "ArrivalMatchPct", "pct"))  # fmt: skip
    for hub in phubs or _hubs(config, list((config.get("connections") or {}).get("hubs") or [])):
        r = summary.get(hub) or {}
        for key, suffix, kind in fields:
            put = sink.pct if kind == "pct" else sink.num
            put(f"Pairs{name_part(hub)}{suffix}", _float(r.get(key)), psrc)
    for r in rows or []:
        if r.get("measure") == "match_rate":
            side = "" if r.get("side") == "arrival" else "Dep"
            sink.pct(f"Pairs{name_part(r['hub'])}Match{name_part(r['operator'])}{side}Pct",
                     _float(r.get("match_rate")), psrc)  # fmt: skip
        elif r.get("measure") == "operator_rule_share":
            base = f"Pairs{name_part(r['hub'])}Rule{name_part(r['operator'])}"
            sink.pct(f"{base}SharePct", _float(r.get("share")), psrc)
            sink.num(f"{base}NPairs", _float(r.get("n_rule")), psrc)
    sink.table("srq2_pairs.tex", _latex_table(
        "results/tables/srq2_official_pairs.csv",
        "Reconstructed arriving--departing pairs per hub under the official timetable "
        "(D-033): offered pairs, planned gap below the minimum, offered pairs whose minimum "
        "comes from a line or operator rule, pairs blocked by 999, and the share of hub "
        "arrivals matched to a timetable trip (SJYID).",
        "tab:srq2-pairs", "lrrrrrr",
        ["Hub", "Pairs", "Offered", "Below minimum", "Line/operator rule", "Blocked (999)",
         "Arrivals matched"],
        [[_tex_escape(h), *[(pct if kind == "pct" else fmt)(_float(summary[h].get(key)))
                            for key, _, kind in fields]] for h in phubs],
        None if summary else EVAL_HINT), bool(summary), psrc)  # fmt: skip


SPARE_BINS = ("0", "1", "2", "3", "4", "5", "6+")  # srq2_change._spare_bin


def _h21c_macros(sink: _Sink, results: Mapping[str, Any], config: Mapping[str, Any]) -> None:
    """H2.1 / H2.2 on the change rule (UC-109, D-045): flip matrix (tables/h21c_flips.tex,
    `\\ChangeRuleSafeToRisky`, ...), the crisp and fuzzy word shares
    (`\\ChangeRuleCrispSafePct`, `\\ChangeRuleFuzzyRiskyPct`, ...) and the flip rate per hub x
    spare b = P - T (tables/h21c_spare.tex)."""
    details = ((results.get("hypotheses") or {}).get("H21c") or {}).get("details") or {}
    src = "results.json H21c; " + EVAL_HINT
    fm = details.get("flip_matrix") or {}
    counts = {(c, f): _number((fm.get(c) or {}).get(f)) for c, _ in DECISIONS
              for f, _ in DECISIONS}  # fmt: skip
    complete = bool(fm) and all(v is not None for v in counts.values())
    for (c, f), v in counts.items():
        sink.num(f"ChangeRule{camel(c)}To{camel(f)}", v, src)
    h = (results.get("hypotheses") or {}).get("H21c") or {}
    lo, hi = (_number(h.get(k)) for k in ("ci_low", "ci_high"))
    ci = (f"[{100 * lo:.1f}%, {100 * hi:.1f}%]"
          if lo is not None and hi is not None else None)  # fmt: skip
    sink.text("ChangeRuleCIPct", ci, src)  # one decimal: the interval is narrow
    for view in ("crisp", "fuzzy"):
        shares = details.get(f"share_{view}") or {}
        for w, _ in DECISIONS:
            sink.pct(f"ChangeRule{camel(view)}{camel(w)}Pct", _number(shares.get(w)), src)
    sink.table("h21c_flips.tex", _latex_table(
        "results/results.json (H21c flip_matrix)",
        "H2.1 on the change rule (D-045): change patterns by verdict; rows the crisp "
        "official-minimum rule (missed iff the actual change time is below the official "
        "minimum), columns the fuzzy change rule; off-diagonal cells flip.",
        "tab:h21c-flips", "lrrr", ["Crisp $\\downarrow$ / fuzzy $\\rightarrow$",
                                    *[lab for _, lab in DECISIONS]],
        [[lab, *[fmt(counts[(c, f)]) for f, _ in DECISIONS]] for c, lab in DECISIONS],
        None if complete else EVAL_HINT), complete, src)  # fmt: skip

    by_hub = details.get("flip_rate_by_hub_spare") or {}
    hubs = _hubs(config, list(by_hub))
    for hub in hubs:
        for b in SPARE_BINS:
            r = (by_hub.get(hub) or {}).get(b) or {}
            tag = "SixPlus" if b == "6+" else DIGITS[int(b)].capitalize()
            sink.pct(f"ChangeRule{name_part(hub)}Spare{tag}Pct", _number(r.get("flip_rate")), src)
    body = [[_tex_escape(h), *[pct(_number(((by_hub.get(h) or {}).get(b) or {}).get("flip_rate")))
                               for b in SPARE_BINS]] for h in hubs]  # fmt: skip
    all_row = ["All hubs"]
    for b in SPARE_BINS:
        n = sum(_number(((by_hub.get(h) or {}).get(b) or {}).get("n")) or 0 for h in hubs)
        k = sum(_number(((by_hub.get(h) or {}).get(b) or {}).get("n_flips")) or 0 for h in hubs)
        all_row.append(pct(k / n) if n else MISSING)
    sink.table("h21c_spare.tex", _latex_table(
        "results/results.json (H21c flip_rate_by_hub_spare)",
        "H2.1 on the change rule: flip rate by hub and the timetable's spare $b = P - T$ "
        "(planned change time minus official minimum, minutes).",
        "tab:h21c-spare", "l" + "r" * len(SPARE_BINS),
        ["Hub", *[f"$b={b}$" for b in SPARE_BINS]],
        body + ([all_row] if body else []), None if by_hub else EVAL_HINT), bool(by_hub),
        src)  # fmt: skip


# The official train view against the change rules (UC-110): which comparisons, macro part.
TRAIN_VIEWS = (
    ("train_vs_fuzzy", "Train"),
    ("train_vs_crisp", "TrainCrisp"),
    ("train_vs_fuzzy_small", "TrainSmall"),
    ("train_vs_fuzzy_large", "TrainLarge"),
)
# Cut points of the decision sets in srq2_change_cutpoints.csv: (at_risk, risky) -> macro part.
CUTPOINT_ROWS = (("0.05", "Strict"), ("0.075", "Registered"), ("0.1", "Lenient"))


def _change_rule_train_macros(
    sink: _Sink, results: Mapping[str, Any], tables_dir: Path | None
) -> None:
    """The final report's SRQ2 (UC-110): the official punctuality figure (3-minute rule on the
    arriving train, `crisp_decision` on its late share) against the fuzzy and the crisp
    change rule, from results.json H21c details `train_vs_*` (srq2_change.py), e.g.
    `\\ChangeRuleTrainFlipPct`, `\\ChangeRuleTrainCIPct`, `\\ChangeRuleTrainNMoreCautious`,
    `\\ChangeRuleTrainSmallFlipPct`; the train view's word shares
    `\\ChangeRuleTrainViewRiskyPct`; and the checks of the soft edge from the tables
    srq2_change_sweep (width 0.5 / 2 min: `\\ChangeRuleWidthHalfPct`, `\\ChangeRuleWidthTwoPct`),
    srq2_change_cutpoints (`\\ChangeRuleCutStrictPct`, `...LenientPct`) and
    srq2_change_sensitivity (cancelled days as missed: `\\ChangeRuleCancelledMissedPct`)."""
    details = ((results.get("hypotheses") or {}).get("H21c") or {}).get("details") or {}
    src = "results.json H21c train_vs_*; " + EVAL_HINT
    for key, part in TRAIN_VIEWS:
        d = details.get(key) or {}
        sink.pct(f"ChangeRule{part}FlipPct", _number(d.get("flip_rate")), src)
        lo, hi = _number(d.get("ci_low")), _number(d.get("ci_high"))
        ci = (f"[{100 * lo:.1f}%, {100 * hi:.1f}%]"
              if lo is not None and hi is not None else None)  # fmt: skip
        sink.text(f"ChangeRule{part}CIPct", ci, src)
        sink.num(f"ChangeRule{part}N", d.get("n"), src)
        sink.num(f"ChangeRule{part}NFlips", d.get("n_flips"), src)
        sink.num(f"ChangeRule{part}NMoreCautious", d.get("n_fuzzy_more_cautious"), src)
        sink.num(f"ChangeRule{part}NMoreLenient", d.get("n_fuzzy_more_lenient"), src)
    base = (details.get("train_vs_fuzzy") or {}).get("share_base") or {}
    for w, _ in DECISIONS:
        sink.pct(f"ChangeRuleTrainView{camel(w)}Pct", _number(base.get(w)), src)

    def rate(table: str, col: str, value: str) -> float | None:
        for r in _read_csv(tables_dir, table) or []:
            if _float(r.get(col)) == _float(value):
                return _float(r.get("flip_rate"))
        return None

    tsrc = "results/tables/srq2_change_*.csv; run `make srq2-change`"
    sink.pct("ChangeRuleWidthHalfPct", rate("srq2_change_sweep", "width_min", "0.5"), tsrc)
    sink.pct("ChangeRuleWidthTwoPct", rate("srq2_change_sweep", "width_min", "2.0"), tsrc)
    for value, part in CUTPOINT_ROWS:
        sink.pct(f"ChangeRuleCut{part}Pct", rate("srq2_change_cutpoints", "at_risk", value), tsrc)
    missed = None
    for r in _read_csv(tables_dir, "srq2_change_sensitivity") or []:
        if r.get("cancelled_days") == "missed":
            missed = _float(r.get("flip_rate"))
    sink.pct("ChangeRuleCancelledMissedPct", missed, tsrc)


# Unverifiable-claim share per prompt condition (UC-082): pooled row (all temperatures and
# seeds) of each breakdown table -> `\SrqthreeStatsOnlyUnverifiablePct`,
# `\SrqthreeRevisedFuzzyGroundedNClaims`, ...
SRQ3_BREAKDOWNS = (("srq3_breakdown", "Srqthree"), ("srq3_revised_breakdown", "SrqthreeRevised"))
SRQ3_CONDITIONS = ("stats_only", "fuzzy_grounded")


def _srq3_unverifiable_macros(sink: _Sink, tables_dir: Path | None) -> None:
    """Share and counts of the claims that could not be checked, per condition: Batch C
    (`srq3_breakdown`, the H3a-H3c runs) and the revised runs (`srq3_revised_breakdown`,
    H3.1-H3.3). Shares in [0, 1] as percent; counts are claims."""
    for table, prefix in SRQ3_BREAKDOWNS:
        rows = _read_csv(tables_dir, table) or []
        src = f"tables/{table}.csv; {EVAL_HINT}"
        for condition in SRQ3_CONDITIONS:
            pooled = [r for r in rows if r.get("condition") == condition
                      and not r.get("temperature") and not r.get("seed")]  # fmt: skip
            r = pooled[0] if len(pooled) == 1 else {}
            base = f"{prefix}{camel(condition)}"
            sink.pct(f"{base}UnverifiablePct", _float(r.get("unverifiable_rate")), src)
            sink.num(f"{base}NUnverifiable", _float(r.get("n_unverifiable")), src)
            sink.num(f"{base}NClaims", _float(r.get("n_claims")), src)


def _other_macros(sink: _Sink, results: Mapping[str, Any], tables_dir: Path | None,
                  config: Mapping[str, Any]) -> None:  # fmt: skip
    """Differences in percentage points, the config's structural coverage bound and the
    Pincay baseline table (tables/baseline_pincay.tex)."""
    hyps = results.get("hypotheses") or {}
    for hid in PP_HYPOTHESES:
        point = _number((hyps.get(hid) or {}).get("point"))
        sink.put(
            f"{macro_base(hid)}PointPp",
            MISSING if point is None else f"${100 * point:+.0f}$",
            f"results.json {hid}; {EVAL_HINT}",
        )
    mining = config.get("mining") or {}
    r1, r2 = _float(mining.get("coverage_r1")), _float(mining.get("coverage_r2"))
    sink.pct("CoverageStructuralBoundPct", (r1 + r2) / 2 if None not in (r1, r2) else None,
             "config mining.coverage_r1 / coverage_r2")  # fmt: skip
    sink.num("CoverageThreshold", _float(mining.get("coverage_threshold")),
             "config mining.coverage_threshold")  # fmt: skip
    rows = _read_csv(tables_dir, "baseline_pincay")
    truth = {(r.get("summarizer"), r.get("quantifier")): _float(r.get("truth")) for r in rows or []}
    sink.table(
        "baseline_pincay.tex",
        _latex_table(
            "results/tables/baseline_pincay.csv",
            "Methodological baseline for Swiss train arrivals: truth of each unrestricted "
            "quantifier--delay-word summary with the quantifier curves of Figure~2 in "
            "\\citet[p.~172]{pincay2021}, pooled over the study period.",
            "tab:baseline-pincay",
            "lrrr",
            ["Arrival-delay word", *[QUANTIFIER_LABEL[q].capitalize() for q in QUANTIFIERS]],
            [
                [
                    DELAY_LABEL[w],
                    *[
                        MISSING if truth.get((w, q)) is None else f"{truth[(w, q)]:.2f}"
                        for q in QUANTIFIERS
                    ],
                ]
                for w in DELAY_WORDS
            ],
            None if rows else EVAL_HINT,
        ),
        bool(rows),
        "tables/baseline_pincay.csv; " + EVAL_HINT,
    )


def example_problem(example: Mapping[str, Any] | None, results: Mapping[str, Any]) -> str | None:
    """Why an example_answers.json may not be used in a real build (None = usable): missing,
    made on the sample, or made for other results (fingerprint = git_sha, config_hash and
    timestamp of results.json's meta)."""
    if example is None:
        return "missing"
    if example.get("sample"):
        return "made on the synthetic sample"
    meta = results.get("meta") or {}
    fingerprint = example.get("results_fingerprint") or {}
    if any(fingerprint.get(k) != meta.get(k) for k in ("git_sha", "config_hash", "timestamp")):
        return "made for other results (fingerprint differs from results.json meta)"
    return None


def example_ids(path: Path = EXAMPLES_FILE) -> list[str]:
    """Question ids of eval/examples.jsonl, in file order."""
    if not path.exists():
        return []
    return [json.loads(x)["question_id"] for x in path.read_text(encoding="utf-8").splitlines()
            if x.strip()]  # fmt: skip


def _example_macros(sink: _Sink, results: Mapping[str, Any], tables_dir: Path | None,
                    examples_file: Path) -> None:  # fmt: skip
    """`\\ExampleMainBadge`, `\\ExampleMainSentenceOne`, ... from example_answers.json.
    Ranges use the app's formatter (`render.percent_range`, UC-083): "0.7--0.9\\%"."""
    from urban_computing.assistant.render import percent_range

    path = None if tables_dir is None else tables_dir / EXAMPLE_ANSWERS
    example = json.loads(path.read_text(encoding="utf-8")) if path and path.exists() else None
    sample = bool((results.get("meta") or {}).get("sample"))
    problem = example_problem(example, results)
    usable = example is not None and (sample or problem is None)
    hint = f"example_answers.json {problem or 'unusable'}; {EXAMPLE_HINT}"
    answers = (
        {a.get("question_id"): a for a in (example or {}).get("answers", [])} if usable else {}
    )
    for qid in example_ids(examples_file):
        base = camel(qid)
        a = answers.get(qid) or {}
        ok = bool(a) and "error" not in a
        q = a.get("question") or {}
        sink.num(f"{base}Margin", q.get("margin_min") if ok else None, hint)
        sink.num(f"{base}OfficialMinimum", a.get("official_min_transfer_min") if ok else None,
                 hint)  # fmt: skip
        sink.text(f"{base}Badge", a.get("decision_label") if ok else None, hint)
        sink.text(f"{base}Official", a.get("official_label") if ok else None, hint)
        flag = a.get("below_official_minimum")
        sink.text(f"{base}NotOffered", None if not ok else ("yes" if flag else "no"), hint)
        sink.text(f"{base}Fallback", None if not ok else ("yes" if a.get("fallback") else "no"),
                  hint)  # fmt: skip
        sink.text(f"{base}OfficialNote", (a.get("official_note") or "") if ok else None, hint)
        explanations = a.get("explanations") or []
        sink.num(f"{base}NSentences", len(explanations) if ok else None, hint)
        for i, slot in enumerate(SLOTS):
            e = explanations[i] if i < len(explanations) else None
            ev = (e or {}).get("evidence")
            sink.text(f"{base}Sentence{slot}", (e or {}).get("sentence", "") if ok else None,
                      hint)  # fmt: skip
            truth = (e or {}).get("truth")
            sink.put(f"{base}Truth{slot}", "" if ok and truth is None else
                     fmt(_number(truth) if ok else None), hint)  # fmt: skip
            sink.put(f"{base}Range{slot}", MISSING if not ok else "" if not ev else
                     f"{percent_range(ev['lo'], ev['hi'], '--')}\\%", hint)  # fmt: skip


# --------------------------------------------------------------------- UC-095 slack grace

SLACK_GRACE_HINT = "run `make slack-grace` (or `make eval`)"
SLACK_RULES = (("official", "Official", "Pre-registered \\emph{missed}"),
               ("grace", "Grace", "\\emph{missed} with 1 min grace"))  # fmt: skip
SLACK_CONVENTIONS = (("missed", ""), ("left out", "NoCancel"))
SLACK_SHORT = (("0_5", "Half"), ("1", "One"), ("2", "Two"), ("3", "Three"))


def _slack_grace_macros(sink: _Sink, tables_dir: Path | None) -> None:
    """Post-hoc slack-grace analysis (UC-095, D-038): shortfall shares, verdict shares per
    word (cancelled days counted as missed / left out), flips, the sweep's ends, and
    tables/slack_grace.tex. Source: results/tables/slack_grace_*.csv."""
    short = {r["hub"]: r for r in _read_csv(tables_dir, "slack_grace_shortfall") or []}
    src = "tables/slack_grace_shortfall.csv; " + SLACK_GRACE_HINT
    total = short.get("all") or {}
    n_days, n_short = _number(_float(total.get("n_days"))), _number(_float(total.get("n_short")))
    n_cancelled = _float(total.get("n_cancelled"))
    sink.num("SlackGraceNDays", n_days, src)
    sink.num("SlackGraceNShort", n_short, src)
    sink.pct("SlackGraceShortPct", _float(total.get("share_short")), src)
    sink.pct("SlackGraceCancelledPct",
             n_cancelled / n_days if n_cancelled is not None and n_days else None, src)  # fmt: skip
    for key, tag in SLACK_SHORT:
        sink.pct(f"SlackGraceShortUnder{tag}MinPct", _float(total.get(f"share_short_lt_{key}")),
                 src)  # fmt: skip

    verdicts = _read_csv(tables_dir, "slack_grace_verdicts") or []
    vsrc = "tables/slack_grace_verdicts.csv; " + SLACK_GRACE_HINT

    def share(rule: str, convention: str, word: str) -> float | None:
        row = next((r for r in verdicts if r.get("rule") == rule and r.get("hub") == "all"
                    and r.get("cancelled_days") == convention), {})  # fmt: skip
        return _float(row.get(f"share_{word}"))

    n_patterns = next((_float(r.get("n_patterns")) for r in verdicts if r.get("rule") ==
                       "official" and r.get("hub") == "all" and r.get("cancelled_days") ==
                       "missed"), None)  # fmt: skip
    sink.num("SlackGraceNPatterns", _number(n_patterns), vsrc)
    for rule, rtag, _ in SLACK_RULES:
        for convention, ctag in SLACK_CONVENTIONS:
            for word, _ in DECISIONS:
                sink.pct(f"SlackGrace{rtag}{camel(word)}{ctag}Pct",
                         share(rule, convention, word), vsrc)  # fmt: skip

    flips = _read_csv(tables_dir, "slack_grace_flips") or []
    fsrc = "tables/slack_grace_flips.csv; " + SLACK_GRACE_HINT
    order = [d for d, _ in DECISIONS]
    counts = {(r.get("official"), r.get("grace")): _number(_float(r.get("n"))) for r in flips}
    for a, b in (("risky", "at_risk"), ("risky", "safe"), ("at_risk", "safe")):
        sink.num(f"SlackGrace{camel(a)}To{camel(b)}", counts.get((a, b)), fsrc)
    worse = (sum(v or 0 for (a, b), v in counts.items() if a in order and b in order
                 and order.index(b) > order.index(a)) if flips else None)  # fmt: skip
    sink.num("SlackGraceNStricter", worse, fsrc)

    sweep = {r.get("rule"): r for r in _read_csv(tables_dir, "slack_grace_sweep") or []}
    ssrc = "tables/slack_grace_sweep.csv; " + SLACK_GRACE_HINT
    starts = sorted((_float(r.get("start_short_min")), r) for r in sweep.values()
                    if _float(r.get("start_short_min")) is not None)  # fmt: skip
    last = starts[-1][1] if starts else {}
    sink.num("SlackGraceSweepMaxStart", _float(last.get("start_short_min")), ssrc)
    sink.pct("SlackGraceSweepMaxStartRiskyPct", _float(last.get("share_risky")), ssrc)

    ok = bool(verdicts) and all(share(r, c, w) is not None for r, _, _ in SLACK_RULES
                                for c, _ in SLACK_CONVENTIONS for w, _ in DECISIONS)  # fmt: skip
    body = [[label, *[pct(share(rule, c, w)) for c, _ in SLACK_CONVENTIONS for w, _ in DECISIONS]]
            for rule, _, label in SLACK_RULES]  # fmt: skip
    n_text = fmt(_number(n_patterns)) if n_patterns is not None else MISSING
    sink.table("slack_grace.tex", _latex_table(
        "results/tables/slack_grace_verdicts.csv",
        f"Change patterns at the hubs ({n_text} patterns with at least ten days) by verdict, "
        "under the pre-registered \\emph{missed} and with one minute of grace (post hoc, "
        "D-038); days with a cancelled departing train counted as missed or left out.",
        "tab:slack-grace", "lrrrrrr",
        ["Word", *[lab for _, lab in DECISIONS], *[lab for _, lab in DECISIONS]],
        body, None if ok else SLACK_GRACE_HINT,
        top=["    & \\multicolumn{3}{c}{Cancelled = missed} & "
             "\\multicolumn{3}{c}{Cancelled left out} \\\\",
             "    \\cmidrule(lr){2-4}\\cmidrule(lr){5-7}"]), ok, vsrc)  # fmt: skip


def _ci_or_p(h: Mapping[str, Any]) -> str:
    """'[0.61, 0.70]', else 'p = 0.012' / 'p = $<$ 0.001', else '--'."""
    lo, hi = fmt(h.get("ci_low")), fmt(h.get("ci_high"))
    if MISSING not in (lo, hi):
        return f"[{lo}, {hi}]"
    p_text = fmt(h.get("p"), "p")
    return MISSING if p_text == MISSING else f"$p$ = {p_text}"


def _verdict(h: Mapping[str, Any] | None) -> str:
    return VERDICTS.get(str((h or {}).get("verdict") or "not_run"), MISSING)


def study_period_macros(sink: _Sink, config: Mapping[str, Any]) -> None:
    """D-041: `\\StudyPeriod` ('12 Sep -- 11 Dec 2026') and `\\StudyDays` (91) from the
    config's `data.period`."""
    from datetime import date

    period = (config.get("data") or {}).get("period") or {}
    start, end = (date.fromisoformat(str(period.get(k))) if period.get(k) else None
                  for k in ("start", "end"))  # fmt: skip
    if start is None or end is None:
        sink.text("StudyPeriod", None, "data.period in config/study.yaml")
        sink.num("StudyDays", None, "data.period in config/study.yaml")
        return
    left = f"{start.day} {start:%b}" + ("" if start.year == end.year else f" {start.year}")
    sink.put("StudyPeriod", f"{left} -- {end.day} {end:%b} {end.year}", "data.period")
    sink.num("StudyDays", (end - start).days + 1, "data.period")


def october_check(
    sink: _Sink, results: Mapping[str, Any], october: Mapping[str, Any] | None
) -> None:
    """D-041: the results on the study period beside the pre-registered October results.

    `october`: a parsed results.json of 1-28 Oct 2026 (batch G), or None. Writes
    tables/october_check.tex (hypothesis; point, CI or p and verdict in each period) and the
    macros `\\Oct<id>Point`, `\\Oct<id>Verdict` per hypothesis, `\\OctoberSameVerdicts`,
    `\\OctoberHypotheses` (hypotheses in both) and `\\OctoberGitSha`. Without October results
    the table is a placeholder and the macros are "--" (not counted as missing)."""
    hint = "results_october/results.json (batch G, D-041)"
    ours = results.get("hypotheses") or {}
    theirs = (october or {}).get("hypotheses") or {}
    both = sorted(h for h in ours if h in theirs)
    for hid in sorted(ours):
        h = theirs.get(hid)
        sink.lines.append(_def(f"Oct{macro_base(hid)}Point", fmt(_number((h or {}).get("point")))))
        sink.lines.append(_def(f"Oct{macro_base(hid)}Verdict",
                               _verdict(h) if h is not None else MISSING))  # fmt: skip
    if october is None:
        for name in ("OctoberSameVerdicts", "OctoberHypotheses", "OctoberGitSha"):
            sink.lines.append(_def(name, MISSING))
    else:
        same = sum(_verdict(ours[h]) == _verdict(theirs[h]) for h in both)
        sink.num("OctoberSameVerdicts", same, hint)
        sink.num("OctoberHypotheses", len(both), hint)
        sha = str(((october.get("meta") or {}).get("git_sha")) or MISSING)[:7]
        sink.text("OctoberGitSha", sha, hint)
    rows = [[hid, fmt(_number(ours[hid].get("point"))), _ci_or_p(ours[hid]), _verdict(ours[hid]),
             fmt(_number(theirs[hid].get("point"))), _ci_or_p(theirs[hid]),
             _verdict(theirs[hid])] for hid in both]  # fmt: skip
    table = _latex_table(
        "results/results.json and results_october/results.json",
        "Every hypothesis on the study period (\\StudyPeriod, \\StudyDays{} days) and on the "
        "pre-registered 1--28 October 2026 (D-005); same rules, thresholds and seeds (D-041).",
        "tab:october-check", "lrrlrrl",
        ["Hypothesis", "Point", "CI / $p$", "Verdict", "Point", "CI / $p$", "Verdict"],
        rows, None if october is not None and rows else hint,
        top=["    & \\multicolumn{3}{c}{Study period (13 weeks)} & "
             "\\multicolumn{3}{c}{October (pre-registered)} \\\\",
             "    \\cmidrule(lr){2-4}\\cmidrule(lr){5-7}"],
    )  # fmt: skip
    sink.tables[OCTOBER_TABLE] = table
    if october is not None and not rows:
        sink.missing.append(f"tables/{OCTOBER_TABLE} ({hint}: no common hypothesis)")


def result_tables(
    results: Mapping[str, Any],
    tables_dir: Path | None,
    config: Mapping[str, Any],
    examples_file: Path = EXAMPLES_FILE,
    october: Mapping[str, Any] | None = None,
) -> _Sink:
    """All UC-079 macros and generated tables (pure apart from reading `tables_dir`; None =
    no results tables: every macro "--", every table a placeholder). `october`: the
    pre-registered October results for the D-041 check (`october_check`)."""
    sink = _Sink()
    study_period_macros(sink, config)
    october_check(sink, results, october)
    _h11_macros(sink, results, tables_dir, config)
    _h21_macros(sink, results, tables_dir, config)
    _h21c_macros(sink, results, config)
    _change_rule_train_macros(sink, results, tables_dir)
    _other_macros(sink, results, tables_dir, config)
    _srq3_unverifiable_macros(sink, tables_dir)
    _example_macros(sink, results, tables_dir, examples_file)
    _slack_grace_macros(sink, tables_dir)
    return sink


def _strict_missing(text: str, results: Mapping[str, Any]) -> list[str]:
    """Macros of `text` that are "--" although a real build needs them. Exempt: the fields of
    each hypothesis (Point, CILow, CIHigh, CI, P, Value), where "--" means "not applicable",
    e.g. no p-value for a share, and the October check's macros (D-041), "--" without October
    results or for a hypothesis October did not have."""
    exempt = {f"{macro_base(h)}{s}" for h in results.get("hypotheses") or {}
              for s in (*(suffix for _, suffix in FIELDS), "CI")}  # fmt: skip
    exempt |= {name for name in re.findall(r"\\newcommand\{\\(Oct\w+)\}", text)}
    return [f"\\{name}" for name, body in re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}$", text,
                                                     re.MULTILINE)
            if body == MISSING and name not in exempt]  # fmt: skip


def _group_missing(missing: list[str]) -> list[str]:
    """'\\A (hint)', '\\B (hint)' -> 'hint: \\A, \\B' (one line per hint, in order)."""
    groups: dict[str, list[str]] = {}
    for m in missing:
        item, _, hint = m.partition(" (")
        groups.setdefault(hint.rstrip(")") or "not defined", []).append(item)
    out = []
    for hint, items in groups.items():
        shown = ", ".join(items[:4]) + (f" and {len(items) - 4} more" if len(items) > 4 else "")
        out.append(f"{hint}: {shown}")
    return out


def _check_exportable(results: Mapping[str, Any]) -> None:
    """Raise RuntimeError if the numbers may not reach the paper (docs/evaluation.md §2.2)."""
    invariants = results.get("invariants") or {}
    failed = sorted(k for k, v in invariants.items() if v == "fail")
    if failed:
        raise RuntimeError(f"invariant(s) failed: {', '.join(failed)}; numbers not exported")
    if (results.get("meta") or {}).get("sample"):
        return  # synthetic results: exported with the red banner
    hyps = results.get("hypotheses") or {}
    blocked = sorted(k for k, h in hyps.items() if h.get("verdict") == "blocked_by_invariant")
    if blocked:
        not_passing = [f"{i} ({invariants.get(i, 'missing')})" for i in REQUIRED_REAL
                       if invariants.get(i) != "pass"]  # fmt: skip
        raise RuntimeError(
            f"real results with verdicts blocked by invariants ({', '.join(blocked)}); "
            f"required invariants not passing: {', '.join(not_passing) or 'see REPORT.md'}; "
            "numbers not exported"
        )


def render(
    results: Mapping[str, Any], source: str = "results/results.json", alpha: float = 0.05
) -> str:
    """LaTeX source of numbers.tex for a parsed results.json (pure; deterministic).

    `alpha` (config `evaluation.alpha`) gives `\\CILevel`. Raises RuntimeError when the
    results may not be exported (see `_check_exportable`).
    """
    _check_exportable(results)
    invariants = results.get("invariants") or {}
    meta = results.get("meta") or {}
    lines = [
        "% GENERATED by scripts/export_paper_numbers.py - do not edit (invariant I6).",
        f"% source: {source}; git {meta.get('git_sha', '?')}; "
        f"config {meta.get('config_hash', '?')}",
        "% Every number in paper/ must come from a macro defined here.",
        "",
    ]
    for hid in sorted(results.get("hypotheses") or {}):
        h = results["hypotheses"][hid]
        base = macro_base(hid)
        for key, suffix in FIELDS:
            lines.append(_def(f"{base}{suffix}", fmt(h.get(key), "p" if key == "p" else "num")))
        lo, hi = fmt(h.get("ci_low")), fmt(h.get("ci_high"))
        lines.append(_def(f"{base}CI", MISSING if MISSING in (lo, hi) else f"[{lo}, {hi}]"))
        verdict = h.get("verdict") or "not_run"
        lines.append(_def(f"{base}Verdict", VERDICTS.get(verdict, _tex_escape(str(verdict)))))
        lines.append("")
    for iid in sorted(invariants):
        if iid != "I6":
            lines.append(_def(f"{macro_base(iid)}Status", _tex_escape(str(invariants[iid]))))
    lines += ["", *_detail_macros(results)]
    sample = bool(meta.get("sample"))
    lines += [
        "",
        _def("ResultsGitSha", _tex_escape(str(meta.get("git_sha") or MISSING)[:7])),
        _def("ResultsConfigHash", _tex_escape(str(meta.get("config_hash") or MISSING)[:12])),
        _def("ResultsSample", "yes" if sample else "no"),
        _def("CILevel", f"{fmt(round(100 * (1 - alpha), 6))}\\%"),
        _def(
            "ResultsBanner",
            r"\textcolor{red}{\textbf{Synthetic sample results (make eval-sample): "
            r"not for submission.}}"
            if sample
            else "",
        ),
    ]
    return "\n".join(lines) + "\n"


def placeholder_results(hypotheses_file: Path = HYPOTHESES) -> dict[str, Any]:
    """results.json-shaped dict with every hypothesis and invariant id and no values."""
    import yaml

    spec = yaml.safe_load(hypotheses_file.read_text(encoding="utf-8"))
    return {
        "hypotheses": {h["id"]: {"verdict": "not_run"} for h in spec["hypotheses"]},
        "invariants": {i["id"]: "not run" for i in spec["invariants"]},
        "meta": {"sample": True, "git_sha": None, "config_hash": None},
    }


def export(
    results_path: Path,
    out_path: Path,
    *,
    placeholder: bool = False,
    config_path: Path = CONFIG,
    quality_path: Path = QUALITY,
    examples_file: Path = EXAMPLES_FILE,
    slides_dir: Path | None = SLIDES,
    october_path: Path | None = None,
) -> int:
    """Write numbers.tex and the generated tables (tables/data_filters.tex and the UC-079
    tables), then run I6 on the paper and, if it exists, on `slides_dir`.

    The results tables are read from `results_path.parent / "tables"`. Real (non-sample)
    results are not exported if any macro other than a hypothesis field is "--", a generated
    table would be a placeholder, or results/tables/example_answers.json is missing, made on
    the sample or made for other results (UC-079).

    `october_path`: results.json of the pre-registered October (D-041) for
    tables/october_check.tex; a given path that does not exist is not exportable.

    Returns the exit code (0 ok, 1 I6, 2 not exportable)."""
    import yaml

    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    alpha = float(config["evaluation"]["alpha"])
    if placeholder:
        results, source = placeholder_results(), "placeholder (no results.json)"
    else:
        if not results_path.exists():
            print(f"{results_path} missing: run `make eval` (or `make eval-sample`) first, "
                  "or use --placeholder", file=sys.stderr)  # fmt: skip
            return 2
        results, source = json.loads(results_path.read_text(encoding="utf-8")), str(results_path)
    try:
        text = render(results, source if placeholder else "results/results.json", alpha=alpha)
    except RuntimeError as e:
        print(f"not exported: {e}", file=sys.stderr)
        return 2
    tables_dir = None if placeholder else results_path.parent / "tables"
    october = None
    if october_path is not None and not placeholder:
        if not october_path.exists():
            print(f"{october_path} missing (the October check, D-041)", file=sys.stderr)
            return 2
        october = json.loads(october_path.read_text(encoding="utf-8"))
    sink = result_tables(results, tables_dir, config, examples_file, october)
    text += "\n".join(sink.lines) + "\n"
    llm = config.get("llm") or {}
    text += _def("LlmModelId", _tex_escape(str(llm.get("model_id") or MISSING))) + "\n"
    text += _def("LlmRevision", _tex_escape(str(llm.get("model_revision") or MISSING)[:7])) + "\n"
    quality = None if placeholder or not quality_path.exists() else json.loads(
        quality_path.read_text(encoding="utf-8"))  # fmt: skip
    tables = {DATA_TABLE.name: data_table(quality), **sink.tables}
    missing = [m for m in _strict_missing(text, results) if not any(
        x.startswith(m + " ") for x in sink.missing)] + sink.missing  # fmt: skip
    if quality is None:
        missing.append("tables/data_filters.tex (data/interim/quality.json; "
                       "run `make data-quality`)")  # fmt: skip
    if not placeholder and not (results.get("meta") or {}).get("sample") and missing:
        print("not exported: real results, but these are missing:", file=sys.stderr)
        for line in _group_missing(missing):
            print(f"  {line}", file=sys.stderr)
        return 2
    table_dir = out_path.parent / "tables"
    table_dir.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        (table_dir / name).write_text(table, encoding="utf-8")
    violations = check_paper_numbers.check(out_path.parent)
    if slides_dir is not None and slides_dir.exists():
        violations += check_paper_numbers.check(slides_dir)
    text += _def("IsixStatus", "pass" if not violations else "fail") + "\n"
    out_path.write_text(text, encoding="utf-8")
    print(f"wrote {out_path} ({text.count(chr(92) + 'newcommand')} macros, "
          f"{len(tables)} tables)")  # fmt: skip
    for v in violations:
        print(f"I6 violation: {v}", file=sys.stderr)
    print(f"I6 {'pass' if not violations else 'FAIL'}")
    return 1 if violations else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--results", type=Path, default=RESULTS)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--placeholder", action="store_true", help="macros = -- (no results yet)")
    ap.add_argument("--config", type=Path, default=CONFIG, help="study config (CI level)")
    ap.add_argument("--quality", type=Path, default=QUALITY, help="UC-012 quality.json")
    ap.add_argument("--october", type=Path, default=OCTOBER if OCTOBER.exists() else None,
                    help="results.json of the pre-registered October (D-041); default "
                    "results_october/results.json if it exists")  # fmt: skip
    args = ap.parse_args(argv)
    return export(args.results, args.out, placeholder=args.placeholder, config_path=args.config,
                  quality_path=args.quality, october_path=args.october)  # fmt: skip


if __name__ == "__main__":
    sys.exit(main())
