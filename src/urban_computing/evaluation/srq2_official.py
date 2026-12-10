"""SRQ2 on the official transfer times (UC-076, D-033): post-hoc hypotheses H21, H22.

H21 ("H2.1"): flip rate between the crisp official view (UC-032, unchanged) and the fuzzy
verdict under `connections.transfer_rule: official` on the cells of
eval/questions_official.jsonl (`make questions-official`): margin = T_cell + b. H22 ("H2.2"):
flip rate of small buffers (b <= 1) minus large buffers (b >= 3), Fisher exact test.

Tables: `srq2_official_cells` (one row per cell), `srq2_official_sensitivity` (the same
cells under the official rule and under the fixed 2-minute rule, the optimistic bound) and
`srq2_official_pairs` (per hub: offered pairs, blocked pairs, rule sources, SJYID match
coverage per rule type).

Inputs on real data: data/processed/transfer_times.json, hub_journeys.parquet and
hub_journeys_log.json (`make data-transfer-times`). In sample mode they are built from the
synthetic HRDF zip (`data/transfer_times.py: synthetic_hrdf`), and if the official question
file does not exist the cells are derived like I4's (observed hub x arriving line x band,
all days, every buffer).
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from urban_computing.assistant.contract import Answer, Question
from urban_computing.assistant.engine import (
    CAUTION,
    FALLBACK_MIN_CONNECTIONS,
    VOCAB_PATH,
    NoDataError,
    answer,
    connection_segment,
    hub_arrivals,
    pin_qc,
)
from urban_computing.assistant.transfer import (
    cell_minimum,
    pin_fixed,
    usable_mask,
    with_official,
)
from urban_computing.data import transfer_times as hrdf
from urban_computing.evaluation.invariants import SAMPLE_HUB_IDS, _i4_tables
from urban_computing.evaluation.registry import Context, Result, Table, experiment, table
from urban_computing.evaluation.srq2 import _cell_key
from urban_computing.evaluation.stats import fisher_exact, wilson_ci
from urban_computing.fuzzy.vocabulary import load_vocabulary

QUESTIONS_FILE = "eval/questions_official.jsonl"
SMALL_BUFFER_MAX = 1.0  # H22: b <= 1 min above the official minimum
LARGE_BUFFER_MIN = 3.0  # H22: b >= 3 min


@dataclass
class _Cell:
    question: Question
    buffer: float
    t_cell: float
    t_source: str
    n_pairs: int
    n_offered: int
    n_usable: int
    n_excluded_t_pair: int  # offered pairs with T_pair > margin (not usable, D-033)
    official: Answer | None = None
    fixed: Answer | None = None
    excluded: str | None = None


@dataclass
class _Study:
    n_questions: int = 0
    missing_questions: bool = False
    cells: list[_Cell] = field(default_factory=list)
    pairs: list[dict] = field(default_factory=list)
    match: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------- inputs


def official_inputs(ctx: Context):
    """(arrivals, annotated connections, official config, match log, hub journeys,
    transfer times), cached. The config is the study config on the official rule, with its
    own `assistant.explanation_rule` (D-034: the revised default, `evidence`); I4 and SRQ3
    revised use it as is, H21 / H22 pin `qc` (`_official_inputs`)."""
    if "official_inputs" in ctx.cache:
        return ctx.cache["official_inputs"]
    arrivals, connections, hub_ids = _i4_tables(ctx)
    processed = Path(ctx.paths["processed_dir"])
    if ctx.sample:
        hub_ids = hub_ids or {h: [n, s] for h, (n, s, _) in SAMPLE_HUB_IDS.items()}
        zip_path = hrdf.synthetic_hrdf(processed / "official" / "synthetic_hrdf.zip")
        source = {"file": zip_path.name, "release": "synthetic", "url": None, "sha256": None}
        paths = hrdf.write_outputs(
            zip_path,
            Path(ctx.paths["interim_dir"]),
            hub_ids,
            ctx.config,
            processed / "official",
            source,
        )
    else:
        paths = {
            "transfer_times": processed / "transfer_times.json",
            "hub_journeys": processed / "hub_journeys.parquet",
            "log": processed / "hub_journeys_log.json",
        }
        missing = [str(p) for p in paths.values() if not p.exists()]
        if missing:
            raise FileNotFoundError(
                f"H21/H22 need {', '.join(missing)}. Build them with `make data-transfer-times`."
            )
    transfer_times = hrdf.load_transfer_times(paths["transfer_times"])
    journeys = pd.read_parquet(paths["hub_journeys"])
    log = json.loads(Path(paths["log"]).read_text(encoding="utf-8"))
    settings = {**ctx.config["connections"]}
    if hub_ids and not settings.get("hub_stop_ids"):
        settings["hub_stop_ids"] = hub_ids
    vocab_path = ctx.paths.get("vocabulary", VOCAB_PATH)
    base = {
        **ctx.config,
        "connections": settings,
        "paths": {**ctx.config.get("paths", {}), "vocabulary": str(vocab_path)},
    }
    annotated, config = with_official(connections, base, transfer_times, journeys)
    ctx.cache["official_inputs"] = (arrivals, annotated, config, log, journeys, transfer_times)
    return ctx.cache["official_inputs"]


def _official_inputs(ctx: Context):
    """`official_inputs` with `explanation_rule: qc` pinned: H21 / H22 are experiments on the
    Qc-selected explanations (D-032 R2, UC-078), whatever the default (D-034)."""
    arrivals, annotated, config, log, journeys, transfer_times = official_inputs(ctx)
    return arrivals, annotated, pin_qc(config), log, journeys, transfer_times


def _sample_questions(annotated: pd.DataFrame, config: dict) -> list[Question]:
    """Sample mode without a question file: observed hub x arriving line x band of offered
    pairs, all days, margin = T_cell + b for every buffer (like I4's cells)."""
    rows = annotated.loc[annotated["offered"] & annotated["arr_line"].notna()]
    cells = (
        rows[["hub", "arr_line", "time_band"]]
        .drop_duplicates()
        .sort_values(["hub", "arr_line", "time_band"])
    )
    out = []
    official = config["connections"]["official"]
    for hub, line, band in cells.itertuples(index=False):
        probe = Question.model_construct(hub=hub, arr_line=line, dep_line=None)
        t_cell, _, _ = cell_minimum(probe, official)
        for b in config["connections"]["official_buffers_minutes"]:
            out.append(
                Question(
                    hub=hub,
                    arr_line=line,
                    time_band=band,
                    weekday_group="all",
                    margin_min=t_cell + float(b),
                )  # fmt: skip
            )
    return out


def _load_questions(path: Path, config: dict) -> list[Question]:
    lines = path.read_text(encoding="utf-8").splitlines()
    context = {"study_config": config}
    return [Question.model_validate_json(x, context=context) for x in lines if x.strip()]


def _read_questions(ctx: Context, annotated: pd.DataFrame, config: dict) -> list[Question] | None:
    """H2.1 cells. Real mode: `evaluation.questions_official_file` (default
    eval/questions_official.jsonl, the committed real question set). Sample mode never reads
    that file: it uses `evaluation.questions_official_sample_file` if the config sets one,
    else cells derived from the fixture (`_sample_questions`)."""
    evaluation = ctx.config["evaluation"]
    if ctx.sample:
        sample_file = evaluation.get("questions_official_sample_file")
        if sample_file:
            return _load_questions(Path(sample_file), ctx.config)
        return _sample_questions(annotated, config)
    path = Path(evaluation.get("questions_official_file", QUESTIONS_FILE))
    if path.exists():
        return _load_questions(path, ctx.config)
    raise FileNotFoundError(f"H21 requires {path}. Generate it with `make questions-official`.")


# ---------------------------------------------------------------------------- study


def _pair_rows(annotated: pd.DataFrame, log: dict) -> list[dict]:
    rows = []
    hubs = log.get("match", {}).get("hubs", {})
    for hub, a in annotated.groupby("hub", sort=True):
        t = a["t_pair"].astype("float64")
        gap = a["planned_gap_min"].astype("float64")
        offered = a["offered"].astype(bool)
        both = a["arr_trip"].notna() & a["dep_trip"].notna()
        src = a.loc[offered, "t_source"].value_counts()
        n_off = int(offered.sum())
        line_rows = a["t_source"] == "line"
        match = hubs.get(hub, {})
        rows.append(
            {
                "measure": "hub_summary",
                "hub": hub,
                "n_pairs": len(a),
                "n_offered": n_off,
                "share_offered": n_off / len(a) if len(a) else None,
                "n_below_t": int(((gap < t) & (t != hrdf.NOT_OFFERED)).sum()),
                "share_below_t": float(((gap < t) & (t != hrdf.NOT_OFFERED)).mean()),
                "n_blocked_999": int((t == hrdf.NOT_OFFERED).sum()),
                "n_offered_stop_rule": int(src.get("stop", 0)),
                "n_offered_line_rule": int(src.get("line", 0)),
                "n_offered_operator_rule": int(src.get("operator", 0)),
                "n_offered_trip_pair_rule": int(src.get("trip_pair", 0)),
                "share_offered_line_or_operator": (
                    (int(src.get("line", 0)) + int(src.get("operator", 0))) / n_off
                    if n_off
                    else None
                ),
                "n_trip_pair_applied": int((a["t_source"] == "trip_pair").sum()),
                "n_operator_applied": int((a["t_source"] == "operator").sum()),
                "n_line_applied": int(line_rows.sum()),
                "n_line_operator_checked": int((line_rows & both).sum()),
                "n_line_label_only": int((line_rows & ~both).sum()),
                "n_pairs_both_matched": int(both.sum()),
                "share_pairs_both_matched": float(both.mean()) if len(a) else None,
                "n_pairs_unmatched": int((~both).sum()),
                "arrival_match_rate": (match.get("arrivals") or {}).get("rate"),
                "departure_match_rate": (match.get("departures") or {}).get("rate"),
                "n_line_ambiguous": int(a["line_ambiguous"].astype(bool).sum()),
            }
        )
    return rows


def _match_rows(journeys: pd.DataFrame) -> list[dict]:
    """Long format (UC-078): SJYID match per hub x operator (`operator_abbr` of the hub stop
    events) x side (arrival: events with a planned arrival; departure: with a planned
    departure)."""
    rows = []
    sides = (("arrival", "planned_arr_min"), ("departure", "planned_dep_min"))
    for (hub, operator), j in journeys.groupby(["hub", "operator_abbr"], sort=True, dropna=False):
        for side, column in sides:
            sub = j.loc[j[column].notna()]
            if sub.empty:
                continue
            n, k = len(sub), int(sub["matched"].astype(bool).sum())
            rows.append({"measure": "match_rate", "hub": hub, "operator": operator,
                         "side": side, "n": n, "n_matched": k, "match_rate": k / n})  # fmt: skip
    return rows


def _operator_rule_rows(annotated: pd.DataFrame, transfer_times: dict) -> list[dict]:
    """Long format (UC-078): per hub x UMSTEIGV rule at the stop ("RBS->RBS"), the pairs
    whose minimum comes from that rule and their share of the hub's pairs."""
    rows = []
    for hub, a in annotated.groupby("hub", sort=True):
        rules = transfer_times["hubs"].get(hub) or {}
        names = rules.get("operators") or {}
        operator = a["t_source"] == "operator"
        for rule in rules.get("umsteigv", []):
            hit = operator & (a["arr_admin"] == rule["admin1"]) & (a["dep_admin"] == rule["admin2"])
            label = (f"{names.get(rule['admin1']) or rule['admin1']}->"
                     f"{names.get(rule['admin2']) or rule['admin2']}")  # fmt: skip
            n_rule = int(hit.sum())
            rows.append({"measure": "operator_rule_share", "hub": hub, "operator": label,
                         "n_pairs": len(a), "n_rule": n_rule,
                         "share": n_rule / len(a) if len(a) else None})  # fmt: skip
    return rows


def _study(ctx: Context) -> _Study:
    if "srq2_official" in ctx.cache:
        return ctx.cache["srq2_official"]
    arrivals, annotated, config, log, journeys, transfer_times = _official_inputs(ctx)
    study = _Study(match=log.get("match", {}))
    study.pairs = [
        *_pair_rows(annotated, log),
        *_match_rows(journeys),
        *_operator_rule_rows(annotated, transfer_times),
    ]
    questions = _read_questions(ctx, annotated, config)
    study.n_questions = len(questions)
    cells: dict[tuple, Question] = {}
    for q in questions:
        cells.setdefault(_cell_key(q), q)
    if not cells:
        raise ValueError("H21 question set is empty")
    vocab = load_vocabulary(Path(config["paths"]["vocabulary"]))
    fixed_config = pin_fixed(config)
    official = config["connections"]["official"]
    hubs = {}
    for q in cells.values():
        if q.hub not in hubs:
            hubs[q.hub] = (
                annotated.loc[annotated["hub"] == q.hub],
                hub_arrivals(q, arrivals, config),
            )
        pairs, hub_rows = hubs[q.hub]
        t_cell, source, _ = cell_minimum(q, official)
        seg = connection_segment(q, pairs)
        offered = seg["offered"].astype(bool)
        usable = usable_mask(seg, q.margin_min)
        cell = _Cell(
            question=q,
            buffer=q.margin_min - t_cell,
            t_cell=t_cell,
            t_source=source,
            n_pairs=len(seg),
            n_offered=int(offered.sum()),
            n_usable=int(usable.sum()),
            n_excluded_t_pair=int((offered & ~usable).sum()),
        )
        try:
            cell.official = answer(q, pairs, hub_rows, vocab, config)
        except NoDataError:
            cell.excluded = "no_fuzzy_verdict"
        if cell.official is not None and cell.official.crisp_decision is None:
            cell.excluded = "no_crisp_verdict"
        try:
            cell.fixed = answer(q, pairs, hub_rows, vocab, fixed_config)
        except NoDataError:
            cell.fixed = None
        study.cells.append(cell)
    ctx.cache["srq2_official"] = study
    return study


def _compared(study: _Study) -> list[_Cell]:
    return [c for c in study.cells if c.excluded is None]


def _flipped(cell: _Cell) -> bool:
    return cell.official.crisp_decision != cell.official.decision


def _rate(cells: list[_Cell]) -> dict:
    n, k = len(cells), sum(map(_flipped, cells))
    return {"n": n, "n_flips": k, "flip_rate": k / n if n else None}


# ---------------------------------------------------------------------------- hypotheses


@experiment("H21")
def h21(ctx: Context) -> Result:
    """Flip proportion (Wilson 95% CI) on the official-rule cells, with counts (D-033)."""
    from urban_computing.evaluation.srq2 import h2a

    study = _study(ctx)
    compared = _compared(study)
    matrix = {crisp: dict.fromkeys(CAUTION, 0) for crisp in CAUTION}
    by_hub_buffer: dict[str, dict[str, dict]] = {}
    for c in compared:
        matrix[c.official.crisp_decision][c.official.decision] += 1
    for hub in sorted({c.question.hub for c in compared}):
        by_hub_buffer[hub] = {
            f"{b:g}": _rate([c for c in compared if c.question.hub == hub and c.buffer == b])
            for b in sorted({c.buffer for c in compared if c.question.hub == hub})
        }
    n, flips = len(compared), sum(map(_flipped, compared))
    point, low, high = wilson_ci(flips, n) if n else (None, None, None)
    h2a_result = h2a(ctx)
    fixed = [c for c in compared if c.fixed is not None]
    fixed_flips = sum(c.official.crisp_decision != c.fixed.decision for c in fixed)
    details = {
        "n_questions": study.n_questions,
        "n_cells": len(study.cells),
        "n_compared": n,
        "n_flips": flips,
        "flip_matrix": matrix,
        "flip_rate_by_hub_buffer": by_hub_buffer,
        "n_fallback": sum(c.official.provenance.fallback for c in compared),
        "n_cells_lt20_usable": sum(c.n_usable < FALLBACK_MIN_CONNECTIONS for c in study.cells),
        "n_excluded_t_pair_above_margin": sum(c.n_excluded_t_pair for c in study.cells),
        "n_below_official_minimum": sum(c.buffer < 0 for c in study.cells),
        "cells_by_t_cell_source": dict(sorted(Counter(c.t_source for c in study.cells).items())),
        "excluded": dict(Counter(c.excluded for c in study.cells if c.excluded)),
        "h2a_point": h2a_result.point,
        "flip_rate_fixed_2min": fixed_flips / len(fixed) if fixed else None,
        "umsteigz_status": study.match.get("status"),
        "arrival_match_rate": (study.match.get("arrivals") or {}).get("rate"),
    }
    return Result(point=point, ci_low=low, ci_high=high, details=details)


@experiment("H22")
def h22(ctx: Context) -> Result:
    """Small (b <= 1) minus large (b >= 3) buffer flip proportions, two-sided Fisher p."""
    compared = _compared(_study(ctx))
    small = _rate([c for c in compared if c.buffer <= SMALL_BUFFER_MAX])
    large = _rate([c for c in compared if c.buffer >= LARGE_BUFFER_MIN])
    details = {
        "small": small,
        "large": large,
        "n_between": len(compared) - small["n"] - large["n"],
        **{f"{k}_{name}": g[k] for name, g in (("small", small), ("large", large)) for k in g},
    }
    if not small["n"] or not large["n"]:
        return Result(details=details)
    counts = [[g["n_flips"], g["n"] - g["n_flips"]] for g in (small, large)]
    return Result(
        point=small["flip_rate"] - large["flip_rate"], p=fisher_exact(counts), details=details
    )


# ---------------------------------------------------------------------------- tables


@table("srq2_official_cells")
def cells_table(ctx: Context) -> Table:
    """One row per cell: question, T_cell and its source, buffer, pair counts, verdicts."""
    rows = []
    for c in _study(ctx).cells:
        q, ans = c.question, c.official
        rows.append(
            {
                "hub": q.hub,
                "arr_line": q.arr_line,
                "arr_product": q.arr_product,
                "dep_line": q.dep_line,
                "dep_product": q.dep_product,
                "time_band": q.time_band,
                "weekday_group": q.weekday_group,
                "margin_min": q.margin_min,
                "buffer_min": c.buffer,
                "t_cell_min": c.t_cell,
                "t_cell_source": c.t_source,
                "n_pairs": c.n_pairs,
                "n_offered": c.n_offered,
                "n_usable": c.n_usable,
                "n_excluded_t_pair_above_margin": c.n_excluded_t_pair,
                "fallback": None if ans is None else ans.provenance.fallback,
                "p_miss": None if ans is None else ans.p_miss,
                "fuzzy_decision": None if ans is None else ans.decision,
                "crisp_decision": None if ans is None else ans.crisp_decision,
                "flipped": None if c.excluded else _flipped(c),
                "fixed_rule_decision": None if c.fixed is None else c.fixed.decision,
                "excluded": c.excluded,
            }
        )
    return Table("srq2_official_cells", rows)


@table("srq2_official_sensitivity")
def sensitivity_table(ctx: Context) -> Table:
    """Flip rate on the same cells: official rule vs fixed 2-minute rule (optimistic bound)."""
    compared = _compared(_study(ctx))
    fixed = [c for c in compared if c.fixed is not None]
    n_fixed = len(fixed)
    k_fixed = sum(c.official.crisp_decision != c.fixed.decision for c in fixed)
    official = _rate(compared)
    return Table(
        "srq2_official_sensitivity",
        [
            {"transfer_rule": "official", **official},
            {
                "transfer_rule": "fixed_2min",
                "n": n_fixed,
                "n_flips": k_fixed,
                "flip_rate": k_fixed / n_fixed if n_fixed else None,
            },
        ],
    )


@table("srq2_official_pairs")
def pairs_table(ctx: Context) -> Table:
    """Rows by `measure`: hub_summary (per hub: pairs, offered pairs, share below T, blocked
    (999), rule sources, SJYID match coverage per rule type; D-033), match_rate (hub x
    operator x side: n, n_matched, match_rate) and operator_rule_share (hub x UMSTEIGV rule:
    n_pairs, n_rule, share); UC-078."""
    return Table("srq2_official_pairs", _study(ctx).pairs)
