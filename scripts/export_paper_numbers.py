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
DATA_TABLE = ROOT / "paper" / "tables" / "data_filters.tex"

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
    "H22": (
        "n_small",
        "n_flips_small",
        "flip_rate_small",
        "n_large",
        "n_flips_large",
        "flip_rate_large",
        "n_between",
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
POINT_PCT = ("H1a", "H2a", "H3a", "H3c", "H11", "H21")  # shares: `\HoneaPointPct`, `\HoneaCIPct`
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
    if float(x).is_integer() and abs(x) >= 1:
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
) -> int:
    """Write numbers.tex and tables/data_filters.tex, then run I6.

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
    llm = config.get("llm") or {}
    text += _def("LlmModelId", _tex_escape(str(llm.get("model_id") or MISSING))) + "\n"
    text += _def("LlmRevision", _tex_escape(str(llm.get("model_revision") or MISSING)[:7])) + "\n"
    quality = None if placeholder or not quality_path.exists() else json.loads(
        quality_path.read_text(encoding="utf-8"))  # fmt: skip
    table_path = out_path.parent / "tables" / DATA_TABLE.name
    table_path.parent.mkdir(parents=True, exist_ok=True)
    table_path.write_text(data_table(quality), encoding="utf-8")
    violations = check_paper_numbers.check(out_path.parent)
    text += _def("IsixStatus", "pass" if not violations else "fail") + "\n"
    out_path.write_text(text, encoding="utf-8")
    print(f"wrote {out_path} ({text.count(chr(92) + 'newcommand')} macros)")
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
    args = ap.parse_args(argv)
    return export(args.results, args.out, placeholder=args.placeholder, config_path=args.config,
                  quality_path=args.quality)  # fmt: skip


if __name__ == "__main__":
    sys.exit(main())
