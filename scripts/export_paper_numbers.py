#!/usr/bin/env python3
"""Export results/results.json to paper/numbers.tex (LaTeX macros), then check I6.

    make paper-numbers                                     # results.json -> numbers.tex
    python3 scripts/export_paper_numbers.py --placeholder  # no results yet: macros = --

Macro names derive from ids: digits become words, so hypothesis `H21` gives `\\HtwoonePoint`,
`\\HtwooneCILow`, `\\HtwooneCIHigh`, `\\HtwooneCI`, `\\HtwooneP`, `\\HtwooneValue`,
`\\HtwooneVerdict`, `\\HtwoonePointPct` and `\\HtwooneCIPct`; invariant `I3` gives
`\\IthreeStatus`. Further macros: the details the paper quotes (`\\HoneoneNCompared`,
`\\HonetwoAboutHalfPct`, `\\HtwooneNFlips`, `\\TrainViewFlipPct`, ...), the study period
(`\\StudyPeriod`, `\\StudyDays`), `\\CILevel`, provenance (`\\ResultsGitSha`,
`\\ResultsConfigHash`, `\\ResultsSample`) and `\\ResultsBanner`, a red warning on synthetic
results. Also writes paper/tables/baseline_pincay.tex.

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
import sys
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_paper_numbers  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "results.json"
OUT = ROOT / "paper" / "numbers.tex"
HYPOTHESES = ROOT / "eval" / "hypotheses.yaml"
CONFIG = ROOT / "config" / "study.yaml"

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
EVAL_HINT = "run `make eval`"
INVARIANTS = ("I1", "I2", "I3", "I4", "I5")  # I6 is checked here, after writing
QUANTIFIERS = ("few", "about_half", "most")
QUANTIFIER_LABEL = {"few": "Few", "about_half": "About half", "most": "Most"}
DELAY_WORDS = ("on_time", "slightly_late", "late", "very_late")
DELAY_LABEL = {"on_time": "On time", "slightly_late": "Slightly late", "late": "Late",
               "very_late": "Very late"}  # fmt: skip
# SRQ2, descriptive: the official train view (3-minute rule on the arriving train) against
# the fuzzy change rule, from results.json H21 details -> macro part.
TRAIN_VIEWS = (("train_vs_fuzzy", "TrainView"), ("train_vs_fuzzy_small", "TrainViewSmall"),
               ("train_vs_fuzzy_large", "TrainViewLarge"))  # fmt: skip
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
    """Point, CI, p, value, verdict, PointPct, CIPct ("--" = not applicable, not missing)."""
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
    verdict = str(h.get("verdict") or "not_run")
    sink.put(f"{base}Verdict", VERDICTS.get(verdict, _tex_escape(verdict)), EVAL_HINT)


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
    sink.put("HonetwoHullVerdict", VERDICTS.get(str(hull.get("verdict") or ""), MISSING), src)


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
           tables_dir: Path | None) -> _Sink:  # fmt: skip
    """All macros and tables for a parsed results.json (pure, deterministic)."""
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
    _invariant_macros(sink, results)
    _baseline_table(sink, tables_dir)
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
        "hypotheses": {h["id"]: {"verdict": "not_run"} for h in spec["hypotheses"]},
        "invariants": {i["id"]: "not run" for i in spec["invariants"]},
        "meta": {"sample": True, "git_sha": None, "config_hash": None},
    }


def export(results_path: Path, out_path: Path, *, placeholder: bool = False,
           config_path: Path = CONFIG) -> int:  # fmt: skip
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
    sink = render(results, config, tables_dir)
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
