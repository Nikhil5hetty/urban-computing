"""Audit stored LLM claims with the preregistered SRQ3 measures.

A claim keeps its parser slot even when it cannot be scored. McNemar pairs slots within
the same question, temperature and seed across the two primary conditions (one seed at
temperature 0.0, see below). Wilcoxon uses
one mean of the scored claims per question and condition. The false-share difference
uses all scored claims in each condition, including those without a scored counterpart.
Hypothesis estimates require every primary completion. The audit tables describe the
completions available at evaluation time.

Decoding at temperature 0.0 is greedy, so its seeds repeat the same output. Following
D-031 (option A), H3a, H3b and H3c and the pooled breakdown rows use only the first
configured seed at that temperature; per-seed breakdown rows keep every completion. The
number of greedy outputs that differ across seeds is reported as a check.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from urban_computing.assistant.contract import Question
from urban_computing.assistant.engine import (
    VOCAB_PATH,
    connection_segment,
    hub_arrivals,
    own_arrivals,
    personal_slack,
    pin_qc,
)
from urban_computing.assistant.transfer import pin_fixed
from urban_computing.evaluation.invariants import _i4_questions, _i4_tables
from urban_computing.evaluation.questions import write_questions
from urban_computing.evaluation.registry import Context, Result, Table, experiment, table
from urban_computing.evaluation.stats import mcnemar, wilcoxon_paired, wilson_ci
from urban_computing.fuzzy.vocabulary import load_vocabulary
from urban_computing.llm import runner
from urban_computing.llm.checkers import FUZZY_TRUE_THRESHOLD, CheckResult, check
from urban_computing.llm.parser import claim_stats, load_lexicon, parse_output
from urban_computing.llm.prompts import CONDITIONS, STUDY_CONDITIONS

_STATS, _GROUNDED = STUDY_CONDITIONS
_DISAGREEMENTS = ("crisp_true_fuzzy_false", "crisp_false_fuzzy_true")
_GREEDY_TEMPERATURE = 0.0


@dataclass
class _Run:
    condition: str
    temperature: float
    seed: int
    question: Question
    checks: list[CheckResult]
    raw_output: str = ""


@dataclass
class _StudyRuns:
    runs: list[_Run]
    missing_primary_completions: list[tuple[str, float, int, str]]

    def incomplete_result(self) -> Result | None:
        if not self.missing_primary_completions:
            return None
        return Result(
            details={
                "n_missing_primary_completions": len(self.missing_primary_completions),
                "missing_primary_completions": [
                    {
                        "condition": condition,
                        "temperature": temperature,
                        "seed": seed,
                        "question_id": qid,
                    }
                    for condition, temperature, seed, qid in self.missing_primary_completions
                ],
            }
        )


def _values(
    question: Question, arrivals: pd.DataFrame, connections: pd.DataFrame, min_transfer: float
) -> dict[str, np.ndarray]:
    """Encode values in minutes and row-aligned restriction columns for both checkers."""
    arrival_rows = own_arrivals(arrivals, question)
    connection_rows = connection_segment(question, connections)
    delay, slack = "arrival_delay_minutes", "connection_slack_minutes"
    values = {
        delay: arrival_rows["delay_min"].to_numpy(dtype=float, na_value=np.nan),
        slack: personal_slack(connection_rows, question.margin_min, min_transfer),
    }
    for attribute, rows in ((delay, arrival_rows), (slack, connection_rows)):
        for column in ("time_band", "weekday"):
            values[f"{attribute}.{column}"] = rows[column].to_numpy()
    return values


def _read_questions(path: Path, config: dict) -> dict[str, Question]:
    questions = {}
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            question = Question.model_validate_json(line, context={"study_config": config})
            qid = question.question_id
            if not qid or not qid.strip() or qid in questions:
                raise ValueError(f"{path}:{line_number}: missing or duplicate question_id")
            questions[qid] = question
    return questions


def _primary_jobs(settings: dict) -> Iterator[tuple[str, float, int]]:
    conditions = (
        condition for condition in settings["conditions"] if condition in STUDY_CONDITIONS
    )
    return product(conditions, settings["temperatures"], settings["seeds"])


def _stored_runs(ctx: Context, output_dir: Path, question_path: Path) -> _StudyRuns:
    settings = ctx.config["llm"]
    model = settings["model_id"]
    model_dir = model.replace("/", "--")
    files = [
        (condition, path)
        for condition in CONDITIONS
        for path in sorted((output_dir / condition / model_dir).glob("*/*.jsonl"))
    ]
    if not files and not question_path.exists():
        return _StudyRuns([], [])

    questions = _read_questions(question_path, ctx.config)
    revision = runner.model_revision(settings)
    max_new_tokens = int(settings["max_new_tokens"])
    outputs: dict[tuple[str, float, int, str], str] = {}
    for condition, path in files:
        temperature, seed = float(path.parent.name), int(path.stem)
        if temperature not in settings["temperatures"] or seed not in settings["seeds"]:
            raise ValueError(f"{path}: temperature or seed is outside the study configuration")
        with path.open("rb") as stream:
            for line_number, line in enumerate(stream, 1):
                if not line.endswith(b"\n"):
                    # UC-040 treats an unterminated final record as an interrupted write.
                    break
                if not line.strip():
                    continue
                row = json.loads(line)
                location = f"{path}:{line_number}"
                if (
                    row["condition"] != condition
                    or row["model_id"] != model
                    or row["temperature"] != temperature
                    or row["seed"] != seed
                    or row["mock"] is not ctx.sample
                ):
                    raise ValueError(f"{location}: completion metadata does not match the run")
                if row.get("model_revision") != revision:
                    raise ValueError(f"{location}: model_revision does not match the study config")
                if row.get("max_new_tokens") != max_new_tokens:
                    raise ValueError(f"{location}: max_new_tokens does not match the study config")
                qid = row["question_id"]
                if qid not in questions:
                    raise ValueError(f"{location}: unknown question {qid!r}")
                key = condition, temperature, seed, qid
                if key in outputs:
                    raise ValueError(f"{location}: Duplicate completion for {key!r}")
                outputs[key] = row["raw_output"]

    expected = {
        (condition, temperature, seed, qid)
        for condition, temperature, seed in _primary_jobs(settings)
        for qid in questions
    }
    missing = sorted(expected - outputs.keys())
    if not outputs:
        return _StudyRuns([], missing)
    arrivals, connections, hub_ids = _i4_tables(ctx)
    connection_config = ctx.config["connections"].copy()
    if hub_ids and not connection_config.get("hub_stop_ids"):
        connection_config["hub_stop_ids"] = hub_ids
    # SRQ3 recomputes the Batch C statistics: fixed 2-minute rule, pinned (D-033), and the
    # Qc-selected explanation sentences of the Batch C prompts (D-032 R2, UC-078).
    config = pin_qc(pin_fixed({**ctx.config, "connections": connection_config}))
    min_transfer = float(config["connections"]["min_transfer_minutes_default"])
    vocab = load_vocabulary(Path(ctx.paths.get("vocabulary", VOCAB_PATH)))
    lexicon = load_lexicon()

    # Work on one question at a time so its arrays can be shared across all completions.
    per_question = defaultdict(list)
    for (condition, temperature, seed, qid), raw in sorted(outputs.items()):
        per_question[qid].append((condition, temperature, seed, raw))

    runs = []
    hubs = {}
    for qid, completions in sorted(per_question.items()):
        question = questions[qid]
        if question.hub not in hubs:
            hubs[question.hub] = (
                hub_arrivals(question, arrivals, config),
                connections.loc[connections["hub"] == question.hub],
            )
        hub_rows, hub_pairs = hubs[question.hub]
        values = _values(question, hub_rows, hub_pairs, min_transfer)
        for condition, temperature, seed, raw in completions:
            checks = [
                check(claim, values, vocab, config) for claim in parse_output(qid, raw, lexicon)
            ]
            runs.append(_Run(condition, temperature, seed, question, checks, raw))
    return _StudyRuns(runs, missing)


def _sample_runs(ctx: Context) -> _StudyRuns:
    _, connections, _ = _i4_tables(ctx)
    with TemporaryDirectory(dir=ctx.paths["interim_dir"]) as scratch:
        question_path = Path(scratch) / "questions.jsonl"
        output_dir = Path(scratch) / "llm-mock"
        # Use I4's observed synthetic cells even if a real question file is present.
        config = {
            **ctx.config,
            "evaluation": {**ctx.config["evaluation"], "questions_file": str(question_path)},
        }
        questions = [
            question.model_copy(update={"question_id": f"sample-{index:04d}"})
            for index, question in enumerate(_i4_questions(connections, config), 1)
        ]
        if not questions:
            return _StudyRuns([], [])
        write_questions(questions, question_path)
        settings = ctx.config["llm"]
        for condition, temperature, seed in _primary_jobs(settings):
            runner.run(
                question_path,
                condition,
                settings["model_id"],
                temperature,
                seed,
                output_dir,
                mock=True,
            )
        return _stored_runs(ctx, output_dir, question_path)


def _runs(ctx: Context) -> _StudyRuns:
    if "srq3_runs" not in ctx.cache:
        if ctx.sample:
            runs = _sample_runs(ctx)
        else:
            questions = Path(ctx.config["evaluation"].get("questions_file", "eval/questions.jsonl"))
            runs = _stored_runs(ctx, Path(ctx.paths["interim_dir"]) / "llm", questions)
        ctx.cache["srq3_runs"] = runs
    return ctx.cache["srq3_runs"]


def _hypothesis_runs(ctx: Context, runs: list[_Run]) -> list[_Run]:
    """Keep every run except greedy (T = 0.0) runs of seeds after the first (D-031 A)."""
    first_seed = ctx.config["llm"]["seeds"][0]
    return [run for run in runs if run.temperature != _GREEDY_TEMPERATURE or run.seed == first_seed]


def _greedy_differences(runs: list[_Run]) -> int:
    """Count (condition, question) pairs whose greedy outputs differ across seeds."""
    outputs = defaultdict(set)
    for run in runs:
        if run.temperature == _GREEDY_TEMPERATURE:
            outputs[run.condition, run.question.question_id].add(run.raw_output)
    return sum(len(texts) > 1 for texts in outputs.values())


def _with_greedy_check(result: Result, runs: list[_Run]) -> Result:
    result.details["n_greedy_outputs_differing_across_seeds"] = _greedy_differences(runs)
    return result


def _interval(count: int, total: int) -> tuple[float | None, float | None, float | None]:
    return wilson_ci(count, total) if total else (None, None, None)


def _false_share(runs: list[_Run]) -> Result:
    checks = [result for run in runs for result in run.checks]
    counts = claim_stats(result.claim for result in checks)
    n_scored = sum(result.fuzzy_true is not None for result in checks)
    n_false = sum(result.fuzzy_true is False for result in checks)
    point, low, high = _interval(n_false, n_scored)
    return Result(
        point=point,
        ci_low=low,
        ci_high=high,
        details={
            "n_outputs": len(runs),
            "n_outputs_without_claims": sum(not run.checks for run in runs),
            "n_claims": len(checks),
            "n_parsable": int(counts["ok"]),
            "n_unverifiable": int(counts["unverifiable"] + counts["unverifiable_causal"]),
            "n_inconsistent": int(counts["inconsistent"]),
            "unverifiable_rate": counts["unverifiable_rate"] if checks else None,
            "n_scored": n_scored,
            "n_false": n_false,
            "n_no_fuzzy_truth": len(checks) - n_scored,
        },
    )


@experiment("H3a")
def h3a(ctx: Context) -> Result:
    """Return the stats-only fuzzy-false proportion, 95% Wilson CI and unverifiable rate."""
    study = _runs(ctx)
    if incomplete := study.incomplete_result():
        return incomplete
    runs = [run for run in _hypothesis_runs(ctx, study.runs) if run.condition == _STATS]
    return _with_greedy_check(_false_share(runs), study.runs)


@experiment("H3b")
def h3b(ctx: Context) -> Result:
    """Return grounded minus stats-only false share and paired McNemar and Wilcoxon tests."""
    study = _runs(ctx)
    if incomplete := study.incomplete_result():
        return incomplete
    slots = {_STATS: {}, _GROUNDED: {}}
    truths = {_STATS: defaultdict(list), _GROUNDED: defaultdict(list)}
    primary_runs = [
        run for run in _hypothesis_runs(ctx, study.runs) if run.condition in STUDY_CONDITIONS
    ]
    for run in primary_runs:
        for result in run.checks:
            qid = result.claim.question_id
            slots[run.condition][qid, run.temperature, run.seed, result.claim.slot] = result
            if result.fuzzy is not None:
                truths[run.condition][qid].append(result.fuzzy)

    baseline, grounded = slots[_STATS], slots[_GROUNDED]
    matched = baseline.keys() & grounded.keys()
    paired = [
        (baseline[key].fuzzy_true, grounded[key].fuzzy_true)
        for key in sorted(matched)
        if baseline[key].fuzzy_true is not None and grounded[key].fuzzy_true is not None
    ]
    improved = paired.count((False, True))
    worsened = paired.count((True, False))
    paired_questions = sorted(truths[_STATS].keys() & truths[_GROUNDED].keys())
    means = [
        np.array([np.mean(truths[condition][qid]) for qid in paired_questions])
        for condition in STUDY_CONDITIONS
    ]
    rates = {
        condition: _false_share([run for run in primary_runs if run.condition == condition]).point
        for condition in STUDY_CONDITIONS
    }
    difference = None
    if rates[_GROUNDED] is not None and rates[_STATS] is not None:
        difference = rates[_GROUNDED] - rates[_STATS]
    return Result(
        point=difference,
        p=mcnemar(improved, worsened) if paired else None,
        details={
            "false_share": rates,
            "n_paired_slots": len(paired),
            "n_unscorable_pairs": len(matched) - len(paired),
            "unpaired_slots": {
                _STATS: len(baseline.keys() - grounded.keys()),
                _GROUNDED: len(grounded.keys() - baseline.keys()),
            },
            "stats_only_false_fuzzy_grounded_true": improved,
            "stats_only_true_fuzzy_grounded_false": worsened,
            "n_paired_questions": len(paired_questions),
            "wilcoxon_p": wilcoxon_paired(*means) if paired_questions else None,
            "n_greedy_outputs_differing_across_seeds": _greedy_differences(study.runs),
        },
    )


def _disagreement(runs: list[_Run]) -> Result:
    counts = Counter(result.disagreement for run in runs for result in run.checks)
    n_disagreements = sum(counts[kind] for kind in _DISAGREEMENTS)
    n_compared = counts["none"] + n_disagreements
    point, low, high = _interval(n_disagreements, n_compared)
    details = {
        "n_compared": n_compared,
        "n_disagreements": n_disagreements,
        "n_uncomparable": counts["n/a"],
    }
    for kind in _DISAGREEMENTS:
        rate, ci_low, ci_high = _interval(counts[kind], n_compared)
        details[kind] = counts[kind]
        details[f"{kind}_rate"] = rate
        details[f"{kind}_ci_low"] = ci_low
        details[f"{kind}_ci_high"] = ci_high
    return Result(point=point, ci_low=low, ci_high=high, details=details)


@experiment("H3c")
def h3c(ctx: Context) -> Result:
    """Return the disagreement proportion, 95% Wilson CI and counts by checker outcome."""
    study = _runs(ctx)
    if incomplete := study.incomplete_result():
        return incomplete
    return _with_greedy_check(_disagreement(_hypothesis_runs(ctx, study.runs)), study.runs)


@table("srq3_breakdown")
def breakdown(ctx: Context) -> Table:
    """Return condition-level, per-temperature, per-seed, and joint claim rates and counts."""
    groups = defaultdict(list)
    runs = _runs(ctx).runs
    # Pooled rows follow the hypotheses (D-031 A); per-seed rows keep every completion.
    for run in _hypothesis_runs(ctx, runs):
        for temperature in (None, run.temperature):
            groups[run.condition, temperature, None].append(run)
    for run in runs:
        for temperature in (None, run.temperature):
            groups[run.condition, temperature, run.seed].append(run)
    rows = []
    for (condition, temperature, seed), runs in groups.items():
        false = _false_share(runs)
        disagreement = _disagreement(runs)
        rows.append(
            {
                "condition": condition,
                "temperature": temperature,
                "seed": seed,
                "false_share": false.point,
                "false_ci_low": false.ci_low,
                "false_ci_high": false.ci_high,
                **false.details,
                "disagreement_rate": disagreement.point,
                "disagreement_ci_low": disagreement.ci_low,
                "disagreement_ci_high": disagreement.ci_high,
                **disagreement.details,
            }
        )
    return Table("srq3_breakdown", rows)


@table("srq3_examples")
def examples(ctx: Context) -> Table:
    """Return up to five distinct claims nearest truth 0.5, favoring disagreement on ties."""
    candidates = []
    for run in _runs(ctx).runs:
        for result in run.checks:
            if result.crisp is not None and result.fuzzy is not None:
                distance = abs(result.fuzzy - FUZZY_TRUE_THRESHOLD)
                candidates.append((distance, run, result))

    rows = []
    seen = set()
    for distance, run, result in sorted(
        candidates, key=lambda item: (item[0], item[2].disagreement == "none")
    ):
        claim = result.claim
        identity = (claim.question_id, claim.quantifier, claim.summarizer, claim.restriction)
        if identity in seen:
            continue
        seen.add(identity)
        rows.append(
            {
                **run.question.model_dump(),
                "condition": run.condition,
                "temperature": run.temperature,
                "seed": run.seed,
                **claim.model_dump(
                    include={"slot", "text", "source", "quantifier", "summarizer", "restriction"}
                ),
                **result.model_dump(exclude={"claim", "reason"}),
                "distance_to_threshold": distance,
            }
        )
        if len(rows) == 5:
            break
    return Table("srq3_examples", rows)
