#!/usr/bin/env python3
"""Export results/results.json to paper/numbers.tex (LaTeX macros), then check I6.

    make paper-numbers                                     # results.json -> numbers.tex
    python3 scripts/export_paper_numbers.py --placeholder  # no results yet: macros = --

Macro names derive from ids: digits become words, so hypothesis `H21` gives `\\HtwoonePoint`,
`\\HtwooneCILow`, `\\HtwooneCIHigh`, `\\HtwooneCI`, `\\HtwooneP`, `\\HtwooneValue`,
`\\HtwoonePointPct` and `\\HtwooneCIPct` (no verdict macros: findings only, D-048);
invariant `I3` gives `\\IthreeStatus`. Further macros: the details the paper quotes
(`\\HoneoneNCompared`, `\\HonetwoAboutHalfPct`, `\\HtwooneNFlips`, `\\TrainViewFlipPct`,
...), the study period (`\\StudyPeriod`, `\\StudyDays`), `\\CILevel`, provenance (`\\ResultsGitSha`,
`\\ResultsConfigHash`, `\\ResultsSample`) and `\\ResultsBanner`, a red warning on synthetic
results; the worked example (`\\Worked...`) and the measured shares (`\\MeasuredShare...`).
Also writes the generated tables to paper/tables/: data_filters, worked_example,
baseline_pincay, masking_cases, evidence_groups, verdict_flips, hub_spare and robustness.
The filter counts come from docs/data-quality.md (written by `make data-quality`) and are
used only if they end at the arrival count of results.json; otherwise they are missing.

Formatting: numbers with 2 decimals (integers without), p with 3 decimals or "< 0.001",
shares as integer percent (one decimal below 10 %), missing values as "--". Nothing is
written (exit 2) if an invariant failed, or if real results miss a macro the paper needs.
After writing, I6 (scripts/check_paper_numbers.py) checks that the paper types no number of
its own; a violation gives exit 1.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
import sys
from collections.abc import Mapping
from datetime import date, timedelta
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_paper_numbers  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "results.json"
OUT = ROOT / "paper" / "numbers.tex"
HYPOTHESES = ROOT / "eval" / "hypotheses.yaml"
CONFIG = ROOT / "config" / "study.yaml"
QUALITY = ROOT / "docs" / "data-quality.md"

DIGITS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
FIELDS = (("point", "Point"), ("ci_low", "CILow"), ("ci_high", "CIHigh"), ("p", "P"),
          ("value", "Value"))  # fmt: skip
MISSING = "--"
EVAL_HINT = "run `make eval`"
INVARIANTS = ("I1", "I2", "I3", "I4", "I5")  # I6 is checked here, after writing
QUANTIFIERS = ("few", "about_half", "most")
QUANTIFIER_LABEL = {"few": "Few", "about_half": "About half", "most": "Most"}
DELAY_WORDS = ("on_time", "slightly_late", "late", "very_late")
DELAY_LABEL = {"on_time": "On time", "slightly_late": "Slightly late", "late": "Late",
               "very_late": "Very late"}  # fmt: skip
# SRQ2, descriptive: the train rule (3-minute rule on the arriving train) against the crisp
# and the fuzzy change rule, from results.json H21 details -> macro part.
TRAIN_VIEWS = (("train_vs_crisp", "TrainCrisp"), ("train_vs_fuzzy", "TrainView"),
               ("train_vs_fuzzy_small", "TrainViewSmall"),
               ("train_vs_fuzzy_large", "TrainViewLarge"))  # fmt: skip
WORDS = ("safe", "at_risk", "risky")
FAMILY_LABEL = {"line": "line", "operator": "operator", "canton": "canton"}
# Cumulative filters of docs/data-quality.md in words (data/quality.py).
FILTER_LABEL = {
    "period": "All stop events of the period",
    "scope_products": "Trains",
    "exclude_additional_trips": "No additional trips",
    "exclude_pass_through": "Train stops at the station",
    "has_arrival": "With a planned arrival",
    "keep_status": "Arrival time measured",
    "measurable_real_arrival": "Delay computable",
}
MEASURED_OPERATORS = ("SBB", "CJ", "ES")  # operators quoted in the text on H1.1
SPARE_BINS = ("0", "1", "2", "3", "4", "5", "6+")
# The paper's worked example; the same pattern as evaluation/srq2.py WORKED_EXAMPLE.
WORKED = {"hub": "Olten", "pattern": "IR35#2359>IR26#2308@6", "day_type": "weekday"}
# Robustness of H2.1 (results/tables/srq2_*.csv): (table, column, value) -> macro.
CHECKS = (
    ("srq2_sweep", "width_min", "0.5", "WidthHalfPct"),
    ("srq2_sweep", "width_min", "2.0", "WidthTwoPct"),
    ("srq2_cutpoints", "at_risk", "0.05", "CutStrictPct"),
    ("srq2_cutpoints", "at_risk", "0.1", "CutLenientPct"),
)


# ---------------------------------------------------------------------------- formatting


def macro_base(identifier: str) -> str:
    """`H21` -> `Htwoone`, `I6` -> `Isix`: digits spelled out, letters kept (TeX-safe)."""
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", identifier):
        raise ValueError(f"id {identifier!r} cannot become a LaTeX macro name")
    return "".join(DIGITS[int(ch)] if ch.isdigit() else ch for ch in identifier)


def camel(key: str) -> str:
    """`n_compared` -> `NCompared` (TeX-safe macro suffix; digits spelled out)."""
    if not re.fullmatch(r"[A-Za-z0-9_]+", key):
        raise ValueError(f"key {key!r} cannot become a LaTeX macro suffix")
    word = "".join(p[:1].upper() + p[1:] for p in key.split("_") if p)
    return "".join(DIGITS[int(ch)] if ch.isdigit() else ch for ch in word)


def fmt(x: Any, kind: str = "num") -> str:
    """Number -> paper text. kind: 'num' (2 decimals, integers as is) or 'p' (3 decimals)."""
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return MISSING
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise ValueError(f"not a number: {x!r}")
    if kind == "p":
        return "$<$ 0.001" if x < 0.001 else f"{x:.3f}"
    if float(x).is_integer() and (abs(x) >= 1 or x == 0):
        return str(int(x))
    return f"{x:.2f}"


def pct(x: Any) -> str:
    """Share in [0, 1] -> "12\\%" (integer percent; one decimal below 10 %), "--" if missing."""
    if x is None or isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        return MISSING
    v = 100 * x
    return f"{v:.1f}\\%" if 0 < abs(v) < 10 else f"{v:.0f}\\%"


def pct1(x: Any) -> str:
    """Share -> percent with one decimal, for table columns; "--" if missing."""
    return MISSING if _number(x) is None or not math.isfinite(x) else f"{100 * x:.1f}\\%"


def pct_ci(lo: Any, hi: Any) -> str:
    """'[4.0\\%, 4.3\\%]' with one decimal (intervals are narrow), '--' if missing."""
    if _number(lo) is None or _number(hi) is None:
        return MISSING
    return f"[{100 * lo:.1f}\\%, {100 * hi:.1f}\\%]"


def _tex_escape(text: str) -> str:
    return re.sub(r"([&%$#_{}])", r"\\\1", text)


def _def(name: str, body: str) -> str:
    return f"\\newcommand{{\\{name}}}{{{body}}}"


def _number(x: Any) -> Any:
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _float(value: Any) -> float | None:
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


class _Sink:
    """Collects macro definitions, generated tables and the macros a real build misses."""

    def __init__(self) -> None:
        self.lines: list[str] = []
        self.tables: dict[str, str] = {}
        self.missing: list[str] = []

    def put(self, name: str, body: str, hint: str, required: bool = True) -> None:
        self.lines.append(_def(name, body))
        if body == MISSING and required:
            self.missing.append(f"\\{name} ({hint})")

    def num(self, name: str, x: Any, hint: str, kind: str = "num") -> None:
        self.put(name, fmt(_number(x), kind), hint)

    def pct(self, name: str, x: Any, hint: str) -> None:
        self.put(name, pct(_number(x)), hint)

    def table(self, filename: str, text: str, ok: bool, hint: str) -> None:
        self.tables[filename] = text
        if not ok:
            self.missing.append(f"tables/{filename} ({hint})")


def _read_csv(tables_dir: Path | None, name: str) -> list[dict[str, str]]:
    if tables_dir is None or not (tables_dir / f"{name}.csv").exists():
        return []
    with (tables_dir / f"{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------------------- macros


def _hypothesis_macros(sink: _Sink, hid: str, h: Mapping[str, Any]) -> None:
    """Point, CI, p, value, PointPct, CIPct ("--" = not applicable, not missing)."""
    base = macro_base(hid)
    for key, suffix in FIELDS:
        kind = "p" if key == "p" else "num"
        sink.put(f"{base}{suffix}", fmt(_number(h.get(key)), kind), EVAL_HINT, required=False)
    lo, hi = fmt(_number(h.get("ci_low"))), fmt(_number(h.get("ci_high")))
    sink.put(f"{base}CI", MISSING if MISSING in (lo, hi) else f"[{lo}, {hi}]", EVAL_HINT,
             required=False)  # fmt: skip
    sink.put(f"{base}PointPct", pct(_number(h.get("point"))), EVAL_HINT, required=False)
    sink.put(f"{base}CIPct", pct_ci(h.get("ci_low"), h.get("ci_high")), EVAL_HINT,
             required=False)  # fmt: skip


def _srq1_macros(sink: _Sink, hyps: Mapping[str, Any]) -> None:
    """H1.1 denominator and cases; H1.2 counts, shares by quantifier and the hull check."""
    d11 = (hyps.get("H11") or {}).get("details") or {}
    src = "results.json H11; " + EVAL_HINT
    sink.num("HoneoneNCompared", d11.get("n_compared"), src)
    sink.num("HoneoneNCasesNotSmallN", d11.get("n_cases_not_small_n"), src)

    d12 = (hyps.get("H12") or {}).get("details") or {}
    src = "results.json H12; " + EVAL_HINT
    sink.num("HonetwoNValid", d12.get("n_valid"), src)
    sink.num("HonetwoNHold", d12.get("n_hold"), src)
    sink.num("HonetwoNLines", d12.get("n_lines"), src)
    by_q = d12.get("by_quantifier") or {}
    for q in QUANTIFIERS:
        r = by_q.get(q) or {}
        sink.pct(f"Honetwo{camel(q)}Pct", r.get("point"), src)
        sink.num(f"Honetwo{camel(q)}NValid", r.get("n_valid"), src)
        sink.num(f"Honetwo{camel(q)}NHold", r.get("n_hold"), src)
    n_valid, n_cov = _number(d12.get("n_valid")), _number(d12.get("n_valid_coverage_ok"))
    sink.pct("HonetwoCoverageOkPct", n_cov / n_valid if n_valid and n_cov is not None else None,
             src)  # fmt: skip
    hull = d12.get("wilson_hull_check") or {}
    sink.pct("HonetwoHullPct", hull.get("point"), src)
    sink.pct("HonetwoHullCILowPct", hull.get("ci_low"), src)


def _srq2_macros(sink: _Sink, hyps: Mapping[str, Any], tables_dir: Path | None) -> None:
    """H2.1 / H2.2 counts, the descriptive train view and the robustness checks."""
    d21 = (hyps.get("H21") or {}).get("details") or {}
    src = "results.json H21; " + EVAL_HINT
    for key in ("n_patterns", "n_flips", "n_fuzzy_more_cautious", "n_fuzzy_more_lenient",
                "n_days", "n_cancelled_days_left_out", "min_days"):  # fmt: skip
        sink.num(f"Htwoone{camel(key)}", d21.get(key), src)
    for key, part in TRAIN_VIEWS:
        d = d21.get(key) or {}
        sink.pct(f"{part}FlipPct", d.get("flip_rate"), src)
        sink.put(f"{part}CIPct", pct_ci(d.get("ci_low"), d.get("ci_high")), src)
        sink.num(f"{part}N", d.get("n"), src)
        sink.num(f"{part}NFlips", d.get("n_flips"), src)
        sink.num(f"{part}NMoreCautious", d.get("n_fuzzy_more_cautious"), src)
        sink.num(f"{part}NMoreLenient", d.get("n_fuzzy_more_lenient"), src)

    h22 = hyps.get("H22") or {}
    d22 = h22.get("details") or {}
    src = "results.json H22; " + EVAL_HINT
    point = _number(h22.get("point"))
    sink.put("HtwotwoPointPp", MISSING if point is None else f"${100 * point:+.0f}$", src)
    for group in ("small", "large"):
        g = d22.get(group) or {}
        sink.pct(f"Htwotwo{camel(group)}Pct", g.get("flip_rate"), src)
        sink.num(f"Htwotwo{camel(group)}N", g.get("n"), src)
        sink.num(f"Htwotwo{camel(group)}NFlips", g.get("n_flips"), src)

    tsrc = "results/tables/srq2_*.csv; " + EVAL_HINT
    for table, column, value, name in CHECKS:
        rate = next((_float(r.get("flip_rate")) for r in _read_csv(tables_dir, table)
                     if _float(r.get(column)) == _float(value)), None)  # fmt: skip
        sink.pct(name, rate, tsrc)
    missed = next((_float(r.get("flip_rate")) for r in _read_csv(tables_dir, "srq2_sensitivity")
                   if r.get("cancelled_days") == "missed"), None)  # fmt: skip
    sink.pct("CancelledMissedPct", missed, tsrc)


def _pp(x: Any, digits: int = 1) -> str:
    """Share -> percentage points without a unit, "--" if missing."""
    return MISSING if _number(x) is None else f"{100 * x:.{digits}f}"


def _agrees(x: Any, y: Any) -> bool:
    """Both numbers present and equal: a table and results.json describe the same data."""
    x, y = _float(x), _float(y)
    return x is not None and y is not None and math.isclose(x, y, rel_tol=1e-9)


def _masking_bound_macros(sink: _Sink, hyps: Mapping[str, Any], tables_dir: Path | None) -> None:
    """`\\Mask...`: what the H1.1 comparison leaves out, and official punctualities. The
    pairs kept must be the pairs H1.1 compared, else the macros are missing."""
    src = "tables/srq1_masking_bound.csv, srq1_masking_cases.csv; " + EVAL_HINT
    rows = {r["summarizer"].split(":")[-1]: r for r in _read_csv(tables_dir, "srq1_masking_bound")}
    total = {k: _float(v) for k, v in (rows.get("all") or {}).items()}
    kept = total["n_pairs"] - total["n_dropped"] if total else None
    if not _agrees(kept, ((hyps.get("H11") or {}).get("details") or {}).get("n_compared")):
        rows = {}
    get = lambda word, key: _float((rows.get(word) or {}).get(key))  # noqa: E731
    sink.num("MaskAllPairs", get("all", "n_pairs"), src)
    sink.num("MaskDroppedPairs", get("all", "n_dropped"), src)
    sink.num("MaskOntimePairs", get("on_time", "n_pairs"), src)
    sink.num("MaskOntimeDropped", get("on_time", "n_dropped"), src)
    below, n = get("on_time", "n_dropped_below_most"), get("on_time", "n_pairs")
    sink.num("MaskOntimeBelow", below, src)
    # Every stable on-time case has a local "about half", so its share is below "most" too.
    cases = [r for r in _read_csv(tables_dir, "srq1_masking_cases")
             if r["summarizer"].endswith(":on_time")]  # fmt: skip
    stable = all(r[f"local_quantifier_{h}"] == "about_half"
                 for r in cases for h in ("first", "second"))  # fmt: skip
    fail = below + len(cases) if below is not None and stable else None
    sink.num("MaskOntimeCases", len(cases) if below is not None else None, src)
    sink.num("MaskOntimeFail", fail, src)
    sink.pct("MaskOntimeFailPct", fail / n if fail is not None and n else None, src)
    src = "tables/srq1_masking_punctuality.csv; " + EVAL_HINT
    share = {r["restriction"]: _float(r["share_punctual"])
             for r in _read_csv(tables_dir, "srq1_masking_punctuality")}  # fmt: skip
    sink.pct("PunctualSwissPct", share.get("network"), src)
    sink.pct("PunctualRegionalPct", share.get("line=R36"), src)


def _check_macros(sink: _Sink, hyps: Mapping[str, Any], tables_dir: Path | None) -> None:
    """`\\Firm...`, `\\WorkedCI...`, `\\Carry...` and the bootstrap over arriving trains.

    A table over other patterns than those of results.json (number of patterns, H2.1 share)
    is not used."""
    h21 = hyps.get("H21") or {}
    src = "tables/srq2_firmness*.csv; " + EVAL_HINT
    firm = {(r["subset"], r["day_type"], r["word"]): r
            for r in _read_csv(tables_dir, "srq2_firmness")}  # fmt: skip
    if not _agrees((firm.get(("all", "", "")) or {}).get("n"),
                   (h21.get("details") or {}).get("n_patterns")):  # fmt: skip
        firm = {}
    for key, name in (
        (("all", "", ""), ""),
        (("all", "", "safe"), "Safe"),
        (("all", "", "at_risk"), "AtRisk"),
        (("all", "", "risky"), "Risky"),
        (("all", "weekday", ""), "Weekday"),
        (("all", "weekend", ""), "Weekend"),
        (("all", "weekday", "safe"), "WeekdaySafe"),
        (("all", "weekend", "safe"), "WeekendSafe"),
        (("crisp and fuzzy differ", "", ""), "Differ"),
    ):
        sink.pct(f"Firm{name}Pct", _float((firm.get(key) or {}).get("share_firm")), src)
    sink.pct("FirmSpanPct", _float((firm.get(("all", "", "")) or {}).get("share_spans")), src)
    total = firm.get(("all", "", "")) or {}
    n, n_firm, n_short = (_float(total.get(k)) for k in ("n", "n_firm", "n_open_no_shortfall"))
    n_open = None if None in (n, n_firm) else n - n_firm
    sink.pct("FirmShortRecordPct", n_short / n_open if n_open and n_short is not None else None,
             src)  # fmt: skip
    cases = {r["case"]: r for r in _read_csv(tables_dir, "srq2_firmness_cases")}
    sink.num("FirmSafeMinDays", _float((cases.get("min_days_firmly_safe") or {}).get("n_days")),
             src)  # fmt: skip
    worked = cases.get("worked_example") or {}
    for end, name in (("lo", "Low"), ("hi", "High")):
        x = _float(worked.get(end))
        sink.put(f"WorkedCI{name}", MISSING if x is None else f"{x:.2f}", src)

    src = "tables/srq2_carryover*.csv; " + EVAL_HINT
    carry = {r["rule"]: r for r in _read_csv(tables_dir, "srq2_carryover")}
    get = lambda rule, key: _float((carry.get(rule) or {}).get(key))  # noqa: E731
    sink.num("CarryN", get("fuzzy", "n"), src)
    sink.pct("CarrySamePct", get("fuzzy", "share_same_word"), src)
    sink.pct("CarryCrispSamePct", get("crisp", "share_same_word"), src)
    sink.pct("CarryBaseSafePct", get("fuzzy", "share_most_common_word"), src)
    sink.pct("CarryBaseCrispSafePct", get("crisp", "share_most_common_word"), src)
    for rule in ("fuzzy", "crisp", "train"):
        sink.put(f"Carry{rule.title()}ErrPp", _pp(get(rule, "mae_second_crisp_share")), src)
        sink.pct(f"Carry{rule.title()}WordPct", get(rule, "share_word_equals_second_crisp"), src)
    matrix = {(r["rule"], r["first"]): r for r in _read_csv(tables_dir, "srq2_carryover_matrix")}
    for w in WORDS:
        sink.pct(f"Carry{camel(w)}Pct",
                 _float((matrix.get(("fuzzy", w)) or {}).get("share_same_word")), src)  # fmt: skip

    src = "tables/srq2_cluster_ci.csv; " + EVAL_HINT
    ci = {r["measure"]: r for r in _read_csv(tables_dir, "srq2_cluster_ci")}
    if not _agrees((ci.get("H21_share") or {}).get("point"), h21.get("point")):
        ci = {}
    bounds = lambda key: [_float((ci.get(key) or {}).get(k)) for k in ("ci_low", "ci_high")]  # noqa: E731
    sink.put("HtwooneClusterCIPct", pct_ci(*bounds("H21_share")), src)
    lo, hi = bounds("H22_difference")
    sink.put("HtwotwoClusterCIPp", MISSING if None in (lo, hi) else f"[{_pp(lo)}, {_pp(hi)}]", src)
    sink.num("ClusterTrainsN", _float((ci.get("H21_share") or {}).get("n_clusters")), src)
    small, large = (_number((((hyps.get("H22") or {}).get("details") or {}).get(g) or {})
                            .get("flip_rate")) for g in ("small", "large"))  # fmt: skip
    ratio = small / large if small is not None and large else None
    sink.put("HtwotwoRatio", MISSING if ratio is None else f"{ratio:.0f}",
             "results.json H22; " + EVAL_HINT)  # fmt: skip


def _count(x: Any) -> str:
    """Count for a table: \\num{} with separators, "--" if missing."""
    return MISSING if _number(x) is None else f"\\num{{{int(x)}}}"


def _word(word: str | None) -> str:
    return (word or MISSING).replace("_", " ")


def _tabular(source: str, caption: str, label: str, columns: str, header: list[str],
             body: list[str], *, note: str = "") -> str:  # fmt: skip
    """One-column booktabs table (`body` lines are complete rows or rules)."""
    return "\n".join([
        f"% GENERATED by scripts/export_paper_numbers.py from {source} - do not edit (I6).",
        "\\begin{table}[t]",
        f"  \\caption{{{caption}}}",
        f"  \\label{{{label}}}",
        "  \\small",
        *([f"  {note}"] if note else []),
        f"  \\begin{{tabular}}{{{columns}}}",
        "    \\toprule",
        *(f"    {line}" for line in header),
        "    \\midrule",
        *(f"    {line}" for line in body),
        "    \\bottomrule",
        "  \\end{tabular}",
        "\\end{table}",
    ]) + "\n"  # fmt: skip


def _row(*cells: str) -> str:
    return " & ".join(cells) + " \\\\"


def _md_rows(text: str, heading: str) -> list[list[str]]:
    """Cells of the Markdown table below `## heading` (without its header)."""
    part = text.split(f"## {heading}\n", 1)
    if len(part) < 2:
        return []
    lines = [ln for ln in part[1].split("\n## ", 1)[0].splitlines() if ln.startswith("|")]
    return [[c.strip() for c in ln.strip("|").split("|")] for ln in lines[2:]]


def _data_macros(sink: _Sink, results: Mapping[str, Any], evidence: list[dict[str, str]],
                 quality: str | None) -> None:  # fmt: skip
    """Cumulative filters (tab:filters) and the measured share of some operators."""
    arrivals = _number(((results.get("invariant_details") or {}).get("I5") or {}).get("arrivals"))
    rows = [(r[0], int(r[1]), int(r[2])) for r in _md_rows(quality or "", "Cumulative filters")]
    if not rows or arrivals is None or rows[-1][2] != arrivals:
        rows = []  # sample results, or a report of another period
        quality = None
    # Arrivals at stops in Switzerland (the table SRQ1 uses): the line segments partition them,
    # so their sizes add up to it, provided every segment is in the evidence table.
    d12 = ((results.get("hypotheses") or {}).get("H12") or {}).get("details") or {}
    segments = {(r["segment_key"], r["half"]): int(r["n_segment"]) for r in evidence}
    complete = bool(segments) and len(segments) == d12.get("n_line_segments") and not d12.get(
        "n_rows_without_line_key")  # fmt: skip
    swiss = sum(segments.values()) if complete else None
    src = "docs/data-quality.md of the study period; run `make data-quality`"
    body = [_row(FILTER_LABEL.get(name, _tex_escape(name)), _count(after),
                 MISSING if name == "period" else pct1(after / before if before else None))
            for name, before, after in rows]  # fmt: skip
    if rows:
        body.append(_row("Stop in Switzerland (SRQ1)", _count(swiss),
                         pct1(None if swiss is None else swiss / rows[-1][2])))  # fmt: skip
    caption = ("Cumulative data filters: rows left after each filter and the share of the "
               "previous row that is kept. The delay is computable if the arrival was not "
               "cancelled, has both times and does not touch the repeated hour of the clock "
               "change.")  # fmt: skip
    text = _tabular("docs/data-quality.md and results/", caption, "tab:filters", "lrr",
                    [_row("Filter", "Rows left", "Kept")], body)  # fmt: skip
    sink.table("data_filters.tex", text, bool(rows) and swiss is not None, src)
    sink.num("RawRows", rows[0][1] if rows else None, src)
    sink.num("SwissArrivals", swiss, "tables/srq1_evidence_summaries.csv; " + EVAL_HINT)
    status = {(r[0], r[1], r[2]): r[4] for r in
              _md_rows(quality or "", "Arrival status by operator and product")}  # fmt: skip
    for op in MEASURED_OPERATORS:
        share = _float(status.get((op, "Zug", "REAL"), "").rstrip("%"))
        sink.pct(f"MeasuredShare{op}Pct", None if share is None else share / 100, src)


def _worked_example(sink: _Sink, patterns: list[dict[str, str]], groups: list[dict[str, str]]
                    ) -> None:  # fmt: skip
    """`\\Worked...` macros and tab:worked; absent patterns (sample) give "--" and no rows."""
    src = "tables/srq2_patterns.csv, srq2_worked_example.csv; " + EVAL_HINT
    same = lambda r: all(r.get(k) == v for k, v in WORKED.items())  # noqa: E731
    row = next((r for r in patterns if same(r)), {})
    groups = [g for g in groups if same(g)]
    get = lambda key: _float(row.get(key))  # noqa: E731
    n, crisp_days = get("n_days"), sum(int(g["n_crisp"]) for g in groups)
    mu = sum(float(g["sum_mu"]) for g in groups)
    p_crisp, p_miss = get("p_crisp"), get("p_miss")
    if (
        n is None
        or sum(int(g["n_days"]) for g in groups) != n
        or not (math.isclose(crisp_days / n, p_crisp) and math.isclose(mu / n, p_miss))
    ):  # the day groups must reproduce the pattern row
        row, groups, n = {}, [], None
        p_crisp = p_miss = None
    two = lambda x: MISSING if x is None else f"{x:.2f}"  # noqa: E731
    sink.num("WorkedDays", n, src)
    sink.num("WorkedCrispDays", crisp_days if groups else None, src)
    sink.pct("WorkedCrispPct", p_crisp, src)
    sink.put("WorkedCrispShare", two(p_crisp), src)
    sink.put("WorkedFuzzyShare", two(p_miss), src)
    sink.put("WorkedTrainShare", two(get("p_train")), src)
    sink.pct("WorkedTrainPct", get("p_train"), src)
    sink.num("WorkedMinT", get("t_mode"), src)
    sink.num("WorkedPlanned", get("planned"), src)
    for view in ("crisp", "fuzzy", "train"):
        sink.put(f"Worked{view.title()}Word", _word(row.get(view)), src)

    def margin(g: Mapping[str, str]) -> str:
        low, high = _float(g.get("margin_low")), _float(g.get("margin_high"))
        if low is None:
            return f"$c - T \\leq {high:g}$"
        if high is None:
            return f"$c - T \\geq {low:g}$"
        return f"${low:g} {'<' if low < 0 else chr(92) + 'leq'} c - T < {high:g}$"

    body = [_row(margin(g), g["n_days"], g["n_crisp"], two(float(g["sum_mu"]))) for g in groups]
    if groups:
        body += ["\\midrule", _row("Sum", fmt(n), str(crisp_days), two(mu)),
                 _row("Share of days", "", two(p_crisp), two(p_miss)),
                 _row("Word", "", _word(row["crisp"]), _word(row["fuzzy"]))]  # fmt: skip
    caption = ("The worked example, IR35 2359 to IR26 2308 at Olten on weekdays: counted days by "
               "margin $c - T$, the actual change time minus the official minimum, the days the "
               "crisp rule calls missed, and the sum of the memberships "
               "$\\mu_{\\text{missed}}$ of the fuzzy rule.")  # fmt: skip
    text = _tabular("results/tables/srq2_worked_example.csv", caption, "tab:worked", "lrrr",
                    [_row("Margin (min)", "Days", "Crisp $c < T$",
                          "Fuzzy $\\sum\\mu$")], body)  # fmt: skip
    sink.table("worked_example.tex", text, bool(groups), src)


def _masking_table(sink: _Sink, cases: list[dict[str, str]],
                   evidence: list[dict[str, str]], ran: bool) -> None:  # fmt: skip
    """tab:masking: the H1.1 cases with both words, truths, n and the evidence check."""
    of_line: dict[str, set[str]] = {}
    held: dict[tuple[str, str, str, str], bool] = {}
    for r in evidence:
        line = r["segment_key"].rsplit("/", 1)[-1]
        of_line.setdefault(line, set()).add(r["segment_key"])
        if r["restriction_family"] == "none":
            held[(line, r["half"], r["summarizer"], r["quantifier"])] = r["holds"] == "True"

    def holds(case: Mapping[str, str], name: str) -> str:
        """Halves in which the local sentence holds over its interval; "--" for operators and
        for lines run by several operators (H1.2 checks lines per operator)."""
        if case["family"] != "line" or len(of_line.get(name, ())) != 1:
            return MISSING
        ok = [held.get((name, h, case["summarizer"], case[f"local_quantifier_{h}"]), False)
              for h in ("first", "second")]  # fmt: skip
        return {(True, True): "both", (True, False): "first", (False, True): "second",
                (False, False): "none"}[tuple(ok)]  # fmt: skip

    body = []
    for c in sorted(cases, key=lambda c: (c["summarizer"], c["family"], -int(c["local_n"]))):
        name = c["restriction"].split("=", 1)[1]
        word = _word(c["summarizer"].split(":", 1)[1])
        body.append(_row(
            f"{FAMILY_LABEL[c['family']]} {_tex_escape(name)}", word,
            f"{_word(c['network_quantifier_first'])} ({float(c['network_truth']):.2f})",
            f"{_word(c['local_quantifier_first'])} ({float(c['local_truth']):.2f})",
            _count(int(c["local_n"])), holds(c, name)))  # fmt: skip
    caption = ("H1.1: the cases in which the network sentence ``$Q$ of the arrivals are $S$'' "
               "has another quantifier $Q$ than the local one, in both halves. Truth $v$ in "
               "brackets; $v$ and $n$ (measured local arrivals) are from the first half. Holds: "
               "halves in which the local sentence also passes the evidence check of H1.2, which "
               "is made for a line of one operator.")  # fmt: skip
    text = _tabular("results/tables/srq1_masking_cases.csv", caption, "tab:masking",
                    "@{}llllrl@{}",
                    [_row("Where", "$S$", "Network $Q$ ($v$)", "Local $Q$ ($v$)", "$n$",
                          "Holds")], body, note="\\setlength{\\tabcolsep}{2.8pt}")  # fmt: skip
    sink.table("masking_cases.tex", text, ran, "tables/srq1_masking_cases.csv; " + EVAL_HINT)


def _evidence_table(sink: _Sink, evidence: list[dict[str, str]], d12: Mapping[str, Any]) -> None:
    """tab:evidence: H1.2 by quantifier, restriction and half, with the hull and coverage."""
    truthy = lambda r, key: r.get(key) == "True"  # noqa: E731
    groups = (
        ("", "All", lambda r: True),
        ("Quantifier", "few", lambda r: r["quantifier"] == "few"),
        ("Quantifier", "about half", lambda r: r["quantifier"] == "about_half"),
        ("Quantifier", "most", lambda r: r["quantifier"] == "most"),
        ("Restriction", "whole line", lambda r: r["restriction_family"] == "none"),
        ("Restriction", "time band", lambda r: r["restriction_family"] == "time_band"),
        ("Restriction", "day group", lambda r: r["restriction_family"] == "weekday_group"),
        ("Half", "first", lambda r: r["half"] == "first"),
        ("Half", "second", lambda r: r["half"] == "second"),
    )
    body, last = [], ""
    for block, label, test in groups:
        rows = [r for r in evidence if test(r)]
        n = len(rows)
        share = lambda key, rows=rows, n=n: (  # noqa: E731
            pct1(sum(truthy(r, key) for r in rows) / n) if n else MISSING
        )
        if block != last:
            body.append("\\addlinespace")
            body.append(f"\\emph{{{block}}} & & & & \\\\")
            last = block
        body.append(_row(("\\quad " if block else "") + label, _count(n), share("holds"),
                         share("holds_wilson_hull"), share("coverage_ok")))  # fmt: skip
    ok = bool(evidence) and len(evidence) == d12.get("n_valid") and sum(
        truthy(r, "holds") for r in evidence) == d12.get("n_hold")  # fmt: skip
    caption = (
        "H1.2: valid sentences on a line ($n$) and the share that stays valid over the "
        "\\CILevel{} interval of its share (Holds), over the wider hull with a Wilson "
        "interval (Hull), and that reaches Hudec's coverage threshold (Coverage)."
    )
    text = _tabular("results/tables/srq1_evidence_summaries.csv", caption, "tab:evidence",
                    "lrrrr", [_row("Sentences", "$n$", "Holds", "Hull", "Coverage")],
                    body)  # fmt: skip
    sink.table("evidence_groups.tex", text, ok, "tables/srq1_evidence_summaries.csv; " + EVAL_HINT)


def _median(values: list[int]) -> float | None:
    return float(statistics.median(values)) if values else None


def _evidence_macros(sink: _Sink, evidence: list[dict[str, str]], d12: Mapping[str, Any],
                     tables_dir: Path | None) -> None:  # fmt: skip
    """Train runs behind sentences that hold / fail, and the interval with days as clusters."""
    src = "tables/srq1_evidence_*.csv; " + EVAL_HINT
    for name, value in (("Hold", "True"), ("Fail", "False")):
        runs = [int(r["n_clusters"]) for r in evidence if r["holds"] == value]
        sink.num(f"Honetwo{name}MedianRuns", _median(runs), src)
    diagnostic = {(r["clustering"], r["interval"], r["subset"]): _float(r["value"])
                  for r in _read_csv(tables_dir, "srq1_evidence_interval_diagnostic")
                  if r["measure"] == "share_hold"}  # fmt: skip
    for interval, subset, name in (
        ("cr1_t", "all", "Days"),
        ("cr1_t", "about_half", "DaysAboutHalf"),
        ("wilson_hull", "all", "DaysHull"),
    ):
        sink.pct(f"Honetwo{name}Pct", diagnostic.get(("days", interval, subset)), src)
    for family in ("operator", "canton"):
        d = (d12.get("secondary") or {}).get(family) or {}
        sink.pct(f"Honetwo{camel(family)}Pct", d.get("point"), "results.json H12; " + EVAL_HINT)
        sink.num(f"Honetwo{camel(family)}NValid", d.get("n_valid"),
                 "results.json H12; " + EVAL_HINT)  # fmt: skip


def _flips_table(sink: _Sink, d21: Mapping[str, Any]) -> None:
    """tab:flips: the two steps, train rule -> crisp change rule -> fuzzy change rule."""
    body, ok = [], True
    train = (d21.get("train_vs_crisp") or {}).get("matrix") or {}
    for title, matrix in (("Train rule to crisp change rule", train),
                          ("Crisp to fuzzy change rule", d21.get("flip_matrix") or {}),
                          ):  # fmt: skip
        ok = ok and bool(matrix)
        if body:
            body.append("\\addlinespace")
        body.append(f"\\multicolumn{{5}}{{@{{}}l}}{{\\emph{{{title}}}}} \\\\")
        for a in WORDS:
            cells = [_number((matrix.get(a) or {}).get(b)) for b in WORDS]
            total = None if None in cells else sum(cells)
            body.append(_row(f"\\quad {_word(a)}", *(
                f"\\textbf{{{x:,}}}" if a == b and x is not None else _count(x)
                for b, x in zip(WORDS, cells, strict=True)), _count(total)))  # fmt: skip
    caption = ("Change patterns by their verdict under two rules, for each of the two steps: "
               "first rule in rows, second rule in columns. Bold: same verdict; right of it the "
               "second rule is the more cautious, left of it the less cautious one.")  # fmt: skip
    text = _tabular("results/results.json", caption, "tab:flips", "@{}lrrrr@{}",
                    ["& \\multicolumn{3}{c}{Second rule} & \\\\",
                     "\\cmidrule(lr){2-4}",
                     _row("First rule", *(_word(w) for w in WORDS), "All")], body)  # fmt: skip
    sink.table("verdict_flips.tex", text, ok, "results.json H21; " + EVAL_HINT)


def _hubs_table(sink: _Sink, d21: Mapping[str, Any]) -> None:
    """tab:hubs: H2.1 share by hub and planned spare, with n."""
    by_hub = d21.get("flip_rate_by_hub_spare") or {}
    hubs = sorted(by_hub, key=lambda h: -sum(c["n"] for c in by_hub[h].values()))
    columns = [by_hub[h] for h in hubs]

    def cell(parts: list[Mapping[str, Any]]) -> str:
        n = sum(int(p["n"]) for p in parts)
        return f"{pct1(sum(int(p['n_flips']) for p in parts) / n)} ({_count(n)})" if n else MISSING

    body = []
    for b in SPARE_BINS if hubs else ():
        cells = [cell([c[b]] if b in c else []) for c in columns]
        label = b.replace("6+", "$\\geq 6$")
        body.append(_row(label, *cells, cell([c[b] for c in columns if b in c])))
    if hubs:
        body.append("\\midrule")
        body.append(_row("All", *(cell(list(c.values())) for c in columns),
                         cell([p for c in columns for p in c.values()])))  # fmt: skip
    caption = ("H2.1 by hub and planned spare $P - T$ in whole minutes: share of change patterns "
               "whose word differs between the crisp and the fuzzy change rule (number of "
               "patterns).")  # fmt: skip
    spec = "@{}l" + "r" * (len(hubs) + 1) + "@{}"
    text = _tabular("results/results.json", caption, "tab:hubs", spec,
                    [_row("$P - T$", *(_tex_escape(h) for h in hubs), "All")], body,
                    note="\\footnotesize\\setlength{\\tabcolsep}{3.5pt}")  # fmt: skip
    sink.table("hub_spare.tex", text, bool(hubs), "results.json H21; " + EVAL_HINT)


def _robustness_table(sink: _Sink, hyps: Mapping[str, Any], tables_dir: Path | None) -> None:
    """tab:robustness: H2.1, H2.2 groups and the train view under other settings."""
    d21 = (hyps.get("H21") or {}).get("details") or {}
    d22 = (hyps.get("H22") or {}).get("details") or {}
    group = lambda name: (d22.get(name) or {}).get("flip_rate")  # noqa: E731
    study = _row("Study setting", _count(d21.get("n_patterns")),
                 pct1((hyps.get("H21") or {}).get("point")), pct1(group("small")),
                 pct1(group("large")),
                 pct1((d21.get("train_vs_fuzzy") or {}).get("flip_rate")))  # fmt: skip
    found = 0

    def variant(label: str, table: str, column: str, value: str) -> str:
        nonlocal found
        row = next((r for r in _read_csv(tables_dir, table) if r.get(column) == value or
                    (_float(value) is not None and _float(r.get(column)) == _float(value))),
                   {})  # fmt: skip
        found += bool(row)
        return _row(
            label,
            _count(_float(row.get("n"))),
            *(
                pct1(_float(row.get(k)))
                for k in ("flip_rate", "flip_rate_small", "flip_rate_large", "train_flip_rate")
            ),
        )

    cuts = {c: next((r for r in _read_csv(tables_dir, "srq2_cutpoints")
                     if _float(r.get("at_risk")) == c), {}) for c in (0.05, 0.1)}  # fmt: skip
    label = lambda c: (  # noqa: E731
        f"\\quad {100 * c:g}\\% / {100 * (_float(cuts[c].get('risky')) or 0):.0f}\\%"
    )
    body = [
        study,
        "\\addlinespace", "\\emph{Soft edge $w$} & & & & & \\\\",
        variant("\\quad half a minute", "srq2_sweep", "width_min", "0.5"),
        variant("\\quad two minutes", "srq2_sweep", "width_min", "2.0"),
        "\\addlinespace", "\\emph{Cut points} & & & & & \\\\",
        variant(label(0.05), "srq2_cutpoints", "at_risk", "0.05"),
        variant(label(0.1), "srq2_cutpoints", "at_risk", "0.1"),
        "\\addlinespace", "\\emph{Cancelled days} & & & & & \\\\",
        variant("\\quad as missed", "srq2_sensitivity", "cancelled_days", "missed"),
    ]  # fmt: skip
    caption = ("Robustness of SRQ2: share of patterns whose word differs between the crisp and "
               "the fuzzy change rule, over all patterns and by spare $P - T$, and between the "
               "train rule and the fuzzy rule (Train). Study setting: $w = 1$~min, "
               "cut points 7.5\\% (at risk) and 25\\% (risky), cancelled days left out. "
               "The other cut points are applied without the tie rule of the verdict, which "
               "matters only for patterns that lie exactly on a cut point.")  # fmt: skip
    text = _tabular("results/results.json and results/tables/srq2_*.csv", caption,
                    "tab:robustness", "@{}lrrrrr@{}",
                    [_row("Setting", "$n$", "All", "$\\leq 1$", "$\\geq 3$", "Train")],
                    body, note="\\setlength{\\tabcolsep}{3.5pt}")  # fmt: skip
    sink.table("robustness.tex", text, bool(d21) and found == 5,
               "tables/srq2_*.csv; " + EVAL_HINT)  # fmt: skip


def _pattern_macros(sink: _Sink, hyps: Mapping[str, Any], patterns: list[dict[str, str]],
                    config: Mapping[str, Any]) -> None:  # fmt: skip
    """Weekday / weekend shares, shares of the words, and patterns that pool several trains."""
    d21 = (hyps.get("H21") or {}).get("details") or {}
    src = "results.json H21; " + EVAL_HINT
    for t in ("weekday", "weekend"):
        g = (d21.get("by_day_type") or {}).get(t) or {}
        sink.pct(f"Htwoone{camel(t)}Pct", g.get("flip_rate"), src)
        sink.num(f"Htwoone{camel(t)}N", g.get("n"), src)
    tv = d21.get("train_vs_fuzzy") or {}
    for view, shares in (("Crisp", d21.get("share_crisp")), ("Fuzzy", d21.get("share_fuzzy")),
                         ("Train", tv.get("share_base"))):  # fmt: skip
        for w in WORDS:
            sink.pct(f"Share{view}{camel(w)}Pct", (shares or {}).get(w), src)
    for a, b, name in (
        ("safe", "at_risk", "SafeAtRisk"),
        ("at_risk", "risky", "AtRiskRisky"),
        ("safe", "risky", "SafeRisky"),
        ("risky", "safe", "RiskySafe"),
    ):
        sink.num(f"Flips{name}N", ((d21.get("flip_matrix") or {}).get(a) or {}).get(b), src)
        sink.num(f"TrainFlips{name}N", ((tv.get("matrix") or {}).get(a) or {}).get(b), src)
        tc = (d21.get("train_vs_crisp") or {}).get("matrix") or {}
        sink.num(f"TrainCrisp{name}N", (tc.get(a) or {}).get(b), src)
    d22 = (hyps.get("H22") or {}).get("details") or {}
    for g in ("small", "large"):
        for d in ("cautious", "lenient"):
            sink.num(f"Htwotwo{camel(g)}NMore{camel(d)}", d22.get(f"n_fuzzy_more_{d}_{g}"),
                     "results.json H22; " + EVAL_HINT)  # fmt: skip
    # The step from the train rule to the crisp change rule for tight and generous changes
    # (the groups of H2.2), counted from the patterns.
    rank = {w: i for i, w in enumerate(WORDS)}
    for name, test in (("Small", lambda b: b <= 1), ("Large", lambda b: b >= 3)):
        steps = [rank[r["crisp"]] - rank[r["train"]] for r in patterns
                 if r.get("spare") and test(float(r["spare"])) and r["train"]]  # fmt: skip
        counts = {"NFlips": sum(x != 0 for x in steps), "NMoreCautious": sum(x > 0 for x in steps),
                  "NMoreLenient": sum(x < 0 for x in steps)}  # fmt: skip
        for key, k in counts.items():
            sink.num(f"TrainCrisp{name}{key}", k if steps else None,
                     "tables/srq2_patterns.csv; " + EVAL_HINT)  # fmt: skip
        sink.pct(f"TrainCrisp{name}FlipPct", counts["NFlips"] / len(steps) if steps else None,
                 "tables/srq2_patterns.csv; " + EVAL_HINT)  # fmt: skip
    # A pattern cannot have more counted days than the period has days of its type, unless
    # its journey ids carry no train number and several trains share the pattern's key.
    days = _days_by_type(config)
    pooled = [r for r in patterns if days and int(r["n_days"]) > days[r["day_type"]]]
    known = bool(patterns)
    src = "tables/srq2_patterns.csv; " + EVAL_HINT
    sink.num("PooledPatternsN", len(pooled) if known else None, src)
    sink.num("PooledPatternsNFlips", sum(r["flipped"] == "True" for r in pooled) if known
             else None, src)  # fmt: skip


def _days_by_type(config: Mapping[str, Any]) -> dict[str, int]:
    period = (config.get("data") or {}).get("period") or {}
    if not period.get("start") or not period.get("end"):
        return {}
    start, end = (date.fromisoformat(str(period[k])) for k in ("start", "end"))
    week = [(start + timedelta(days=i)).weekday() for i in range((end - start).days + 1)]
    weekend = sum(d >= 5 for d in week)
    return {"weekday": len(week) - weekend, "weekend": weekend}


def _invariant_macros(sink: _Sink, results: Mapping[str, Any]) -> None:
    statuses = results.get("invariants") or {}
    for iid in INVARIANTS:  # always defined: I3 runs on real data only ("not run" on the sample)
        sink.put(f"{macro_base(iid)}Status", _tex_escape(str(statuses.get(iid, "not run"))),
                 EVAL_HINT)  # fmt: skip
    details = results.get("invariant_details") or {}
    i4, i5 = details.get("I4") or {}, details.get("I5") or {}
    sink.num("IfourPatternsChecked", i4.get("patterns_checked"), "results.json I4")
    sink.num("IfiveArrivals", i5.get("arrivals"), "results.json I5")
    sink.pct("IfiveValuePct", i5.get("value"), "results.json I5")


def _baseline_table(sink: _Sink, tables_dir: Path | None) -> None:
    rows = _read_csv(tables_dir, "baseline_pincay")
    truth = {(r.get("summarizer"), r.get("quantifier")): _float(r.get("truth")) for r in rows}
    body = [
        f"    {DELAY_LABEL[w]} & "
        + " & ".join(
            MISSING if truth.get((w, q)) is None else f"{truth[(w, q)]:.2f}" for q in QUANTIFIERS
        )
        + " \\\\"  # fmt: skip
        for w in DELAY_WORDS
    ]
    text = "\n".join([
        "% GENERATED by scripts/export_paper_numbers.py from results/tables/baseline_pincay.csv"
        " - do not edit (I6).",
        "\\begin{table}[h]",
        "  \\caption{Truth of each network-wide sentence ``$Q$ of the arrivals are $S$'' with the",
        "  quantifier curves of \\citet[Fig.~2]{pincay2021}, pooled over the study period.}",
        "  \\label{tab:baseline-pincay}",
        "  \\begin{tabular}{lrrr}",
        "    \\toprule",
        "    Arrival-delay word & " + " & ".join(QUANTIFIER_LABEL[q] for q in QUANTIFIERS)
        + " \\\\",
        "    \\midrule",
        *body,
        "    \\bottomrule",
        "  \\end{tabular}",
        "\\end{table}",
    ]) + "\n"  # fmt: skip
    sink.table("baseline_pincay.tex", text, bool(rows), "tables/baseline_pincay.csv; " + EVAL_HINT)


def _study_macros(sink: _Sink, config: Mapping[str, Any]) -> None:
    """`\\StudyPeriod` ('12 Sep -- 11 Dec 2026'), `\\StudyDays` and `\\CILevel`."""
    period = (config.get("data") or {}).get("period") or {}
    start, end = (date.fromisoformat(str(period[k])) if period.get(k) else None
                  for k in ("start", "end"))  # fmt: skip
    if start is None or end is None:
        sink.put("StudyPeriod", MISSING, "data.period in config/study.yaml")
        sink.put("StudyDays", MISSING, "data.period in config/study.yaml")
    else:
        left = f"{start.day} {start:%b}" + ("" if start.year == end.year else f" {start.year}")
        sink.put("StudyPeriod", f"{left} -- {end.day} {end:%b} {end.year}", "data.period")
        sink.num("StudyDays", (end - start).days + 1, "data.period")
    alpha = float((config.get("evaluation") or {}).get("alpha", 0.05))
    sink.put("CILevel", f"{fmt(round(100 * (1 - alpha), 6))}\\%", "evaluation.alpha")


def render(results: Mapping[str, Any], config: Mapping[str, Any],
           tables_dir: Path | None, quality: str | None = None) -> _Sink:  # fmt: skip
    """All macros and tables for a parsed results.json (pure, deterministic). `quality` is
    the text of docs/data-quality.md."""
    meta = results.get("meta") or {}
    sample = bool(meta.get("sample"))
    sink = _Sink()
    sink.lines += [
        "% GENERATED by scripts/export_paper_numbers.py - do not edit (invariant I6).",
        f"% source: results/results.json; git {meta.get('git_sha') or MISSING}; "
        f"config {meta.get('config_hash') or MISSING}",
        "",
    ]
    hyps = results.get("hypotheses") or {}
    for hid in sorted(hyps):
        _hypothesis_macros(sink, hid, hyps[hid])
    _srq1_macros(sink, hyps)
    _srq2_macros(sink, hyps, tables_dir)
    _masking_bound_macros(sink, hyps, tables_dir)
    _check_macros(sink, hyps, tables_dir)
    _invariant_macros(sink, results)
    _baseline_table(sink, tables_dir)
    evidence = _read_csv(tables_dir, "srq1_evidence_summaries")
    patterns = _read_csv(tables_dir, "srq2_patterns")
    _data_macros(sink, results, evidence, quality)
    d12 = (hyps.get("H12") or {}).get("details") or {}
    d21 = (hyps.get("H21") or {}).get("details") or {}
    _masking_table(sink, _read_csv(tables_dir, "srq1_masking_cases"), evidence,
                   "H11" in hyps and tables_dir is not None)  # fmt: skip
    _evidence_macros(sink, evidence, d12, tables_dir)
    _evidence_table(sink, evidence, d12)
    _flips_table(sink, d21)
    _hubs_table(sink, d21)
    _robustness_table(sink, hyps, tables_dir)
    _pattern_macros(sink, hyps, patterns, config)
    _worked_example(sink, patterns, _read_csv(tables_dir, "srq2_worked_example"))
    _study_macros(sink, config)
    sink.lines += [
        _def("ResultsGitSha", _tex_escape(str(meta.get("git_sha") or MISSING)[:7])),
        _def("ResultsConfigHash", _tex_escape(str(meta.get("config_hash") or MISSING)[:12])),
        _def("ResultsSample", "yes" if sample else "no"),
        _def("ResultsBanner", r"\textcolor{red}{\textbf{Synthetic sample results (make "
             r"reproduce-sample): not for submission.}}" if sample else ""),
    ]  # fmt: skip
    return sink


def placeholder_results(hypotheses_file: Path = HYPOTHESES) -> dict[str, Any]:
    """results.json stand-in before any run: every hypothesis not run, every invariant
    not run, flagged as sample so the banner shows."""
    import yaml

    spec = yaml.safe_load(hypotheses_file.read_text(encoding="utf-8"))
    return {
        "hypotheses": {h["id"]: {"status": "not_run"} for h in spec["hypotheses"]},
        "invariants": {i["id"]: "not run" for i in spec["invariants"]},
        "meta": {"sample": True, "git_sha": None, "config_hash": None},
    }


def export(results_path: Path, out_path: Path, *, placeholder: bool = False,
           config_path: Path = CONFIG, quality_path: Path = QUALITY) -> int:  # fmt: skip
    """Write numbers.tex and paper/tables/*.tex, then run I6 on the paper.

    Returns the exit code: 0 ok, 1 I6 violation, 2 not exportable (an invariant failed,
    results.json missing, or real results missing a macro)."""
    import yaml

    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if placeholder:
        results, tables_dir = placeholder_results(), None
    else:
        if not results_path.exists():
            print(f"{results_path} missing: run `make eval` first, or use --placeholder",
                  file=sys.stderr)  # fmt: skip
            return 2
        results = json.loads(results_path.read_text(encoding="utf-8"))
        tables_dir = results_path.parent / "tables"
    sample = placeholder or bool((results.get("meta") or {}).get("sample"))
    failed = sorted(k for k, v in (results.get("invariants") or {}).items() if v == "fail")
    if failed and not sample:
        print(f"not exported: invariant(s) failed: {', '.join(failed)}", file=sys.stderr)
        return 2
    quality = quality_path.read_text(encoding="utf-8") if quality_path.exists() else None
    sink = render(results, config, tables_dir, quality)
    if not sample and sink.missing:
        print("not exported: real results, but these are missing:", file=sys.stderr)
        for line in sink.missing:
            print(f"  {line}", file=sys.stderr)
        return 2
    table_dir = out_path.parent / "tables"
    table_dir.mkdir(parents=True, exist_ok=True)
    for name, table in sink.tables.items():
        (table_dir / name).write_text(table, encoding="utf-8")
    violations = check_paper_numbers.check(out_path.parent)
    text = "\n".join(sink.lines) + "\n"
    text += _def("IsixStatus", "pass" if not violations else "fail") + "\n"
    out_path.write_text(text, encoding="utf-8")
    print(f"wrote {out_path} ({text.count(chr(92) + 'newcommand')} macros, "
          f"{len(sink.tables)} tables)")  # fmt: skip
    for v in violations:
        print(f"I6 violation: {v}", file=sys.stderr)
    print(f"I6 {'pass' if not violations else 'FAIL'}")
    return 1 if violations else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--results", type=Path, default=RESULTS)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--placeholder", action="store_true", help="macros = -- (no results yet)")
    ap.add_argument("--config", type=Path, default=CONFIG, help="study config")
    args = ap.parse_args(argv)
    return export(args.results, args.out, placeholder=args.placeholder, config_path=args.config)


if __name__ == "__main__":
    sys.exit(main())
