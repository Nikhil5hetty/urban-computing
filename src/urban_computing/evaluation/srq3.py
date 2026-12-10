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
from dataclasses import dataclass, field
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
    official_segment,
    own_arrivals,
    personal_slack,
    pin_preregistered,
    transfer_rule,
    with_app_rules,
)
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
    # revised runs only (D-034): questions whose prompt could not be built ("no_prompt"
    # records), counted per condition, and the questions left out of both conditions
    no_prompt: dict[str, int] = field(default_factory=dict)
    excluded_questions: list[str] = field(default_factory=list)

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
    connection_rows = connection_segment(question, connections)
    slack = personal_slack(connection_rows, question.margin_min, min_transfer)
    return _encode(question, arrivals, connection_rows, slack)


def checker_values(
    question: Question, hub_rows: pd.DataFrame, connections: pd.DataFrame, config: dict
) -> dict[str, np.ndarray]:
    """Values the checkers recompute a claim on, under the rules of `config`: with
    `transfer_rule: official` (D-033, D-034) the connection slack of the usable offered pairs
    against each pair's official minimum T_pair (connections annotated by
    `assistant.transfer.with_official`); else the fixed minimum (Batch C, as `_values`).
    `hub_rows` are the hub's arrivals (`engine.hub_arrivals`). SRQ3 revised and the app's
    chatbot view use it, so both check the same numbers the revised prompts were built on."""
    if transfer_rule(config) == "official":
        rows = official_segment(question, connections)
        slack = personal_slack(rows, question.margin_min, rows["t_pair"].to_numpy(dtype=float))
        return _encode(question, hub_rows, rows, slack)
    minimum = float(config["connections"]["min_transfer_minutes_default"])
    return _values(question, hub_rows, connections, minimum)


def _encode(
    question: Question, arrivals: pd.DataFrame, connection_rows: pd.DataFrame, slack: np.ndarray
) -> dict[str, np.ndarray]:
    arrival_rows = own_arrivals(arrivals, question)
    delay, slack_name = "arrival_delay_minutes", "connection_slack_minutes"
    values = {
        delay: arrival_rows["delay_min"].to_numpy(dtype=float, na_value=np.nan),
        slack_name: slack,
    }
    for attribute, rows in ((delay, arrival_rows), (slack_name, connection_rows)):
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


def _stored_runs(
    ctx: Context, output_dir: Path, question_path: Path, rules: str = runner.PREREGISTERED
) -> _StudyRuns:
    """Stored completions of one rule set, checked claim by claim. `rules` "preregistered"
    (Batch C, H3a-H3c; records without a `rules` key, values on the pinned pre-registered
    rules) or "revised" (Batch G, H31-H33, D-034; records with `rules: revised`, values from
    `checker_values` on the official rule, "no_prompt" records counted and their question
    left out of both conditions)."""
    revised = rules == runner.REVISED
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
    no_prompt_keys: set[tuple[str, float, int, str]] = set()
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
                if (row.get("rules") == runner.REVISED) is not revised:
                    raise ValueError(f"{location}: completion is not a {rules} run (D-034)")
                qid = row["question_id"]
                if qid not in questions:
                    raise ValueError(f"{location}: unknown question {qid!r}")
                key = condition, temperature, seed, qid
                if key in outputs or key in no_prompt_keys:
                    raise ValueError(f"{location}: Duplicate completion for {key!r}")
                if revised and row.get("parse_status") == runner.NO_PROMPT:
                    no_prompt_keys.add(key)
                    continue
                outputs[key] = row["raw_output"]

    expected = {
        (condition, temperature, seed, qid)
        for condition, temperature, seed in _primary_jobs(settings)
        for qid in questions
    }
    # A question without a prompt in any condition is left out of both conditions, so the
    # paired comparison (H32) stays on the same questions (D-034, PM review of the plan).
    excluded = sorted({key[3] for key in no_prompt_keys})
    no_prompt = {c: len({k[3] for k in no_prompt_keys if k[0] == c}) for c in STUDY_CONDITIONS}
    outputs = {k: v for k, v in outputs.items() if k[3] not in excluded}
    expected = {k for k in expected if k[3] not in excluded}
    missing = sorted(expected - outputs.keys())
    extra = {"no_prompt": no_prompt, "excluded_questions": excluded} if revised else {}
    if not outputs:
        return _StudyRuns([], missing, **extra)
    if revised:
        from urban_computing.evaluation.srq2_official import official_inputs

        arrivals, connections, config, *_ = official_inputs(ctx)
        config = with_app_rules(config)  # the settings the revised prompts were built with
    else:
        arrivals, connections, hub_ids = _i4_tables(ctx)
        connection_config = ctx.config["connections"].copy()
        if hub_ids and not connection_config.get("hub_stop_ids"):
            connection_config["hub_stop_ids"] = hub_ids
        # SRQ3 (H3a-H3c) recomputes the Batch C statistics on the pre-registered rules: fixed
        # 2-minute rule and the Qc-selected sentences of the Batch C prompts (D-033, D-032 R2,
        # D-034), pinned explicitly.
        config = pin_preregistered({**ctx.config, "connections": connection_config})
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
        values = checker_values(question, hub_rows, hub_pairs, config)
        for condition, temperature, seed, raw in completions:
            checks = [
                check(claim, values, vocab, config) for claim in parse_output(qid, raw, lexicon)
            ]
            runs.append(_Run(condition, temperature, seed, question, checks, raw))
    return _StudyRuns(runs, missing, **extra)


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
                rules=runner.PREREGISTERED,  # Batch C mock runs (D-034)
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
    return false_share_result(ctx, _runs(ctx))


def false_share_result(ctx: Context, study: _StudyRuns) -> Result:
    """H3a / H31: stats-only fuzzy-false proportion of the study's runs."""
    if incomplete := study.incomplete_result():
        return incomplete
    runs = [run for run in _hypothesis_runs(ctx, study.runs) if run.condition == _STATS]
    return _with_greedy_check(_false_share(runs), study.runs)


@experiment("H3b")
def h3b(ctx: Context) -> Result:
    """Return grounded minus stats-only false share and paired McNemar and Wilcoxon tests."""
    return grounding_result(ctx, _runs(ctx))


def grounding_result(ctx: Context, study: _StudyRuns) -> Result:
    """H3b / H32: grounded minus stats-only false share, McNemar and Wilcoxon."""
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
    return disagreement_result(ctx, _runs(ctx))


def disagreement_result(ctx: Context, study: _StudyRuns) -> Result:
    """H3c / H33: crisp vs fuzzy checker disagreement proportion of the study's runs."""
    if incomplete := study.incomplete_result():
        return incomplete
    return _with_greedy_check(_disagreement(_hypothesis_runs(ctx, study.runs)), study.runs)


@table("srq3_breakdown")
def breakdown(ctx: Context) -> Table:
    """Return condition-level, per-temperature, per-seed, and joint claim rates and counts."""
    return Table("srq3_breakdown", breakdown_rows(ctx, _runs(ctx).runs))


def breakdown_rows(ctx: Context, runs: list[_Run]) -> list[dict]:
    """Rows of `srq3_breakdown` (and `srq3_revised_breakdown`) for the given runs."""
    groups = defaultdict(list)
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
    return rows


@table("srq3_examples")
def examples(ctx: Context) -> Table:
    """Return up to five distinct claims nearest truth 0.5, favoring disagreement on ties."""
    return Table("srq3_examples", example_rows(_runs(ctx).runs))


def example_rows(runs: list[_Run]) -> list[dict]:
    """Rows of `srq3_examples` (and `srq3_revised_examples`) for the given runs."""
    candidates = []
    for run in runs:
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
    return rows
