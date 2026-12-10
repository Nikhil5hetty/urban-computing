"""SRQ3 on the revised rules (D-034, UC-080): post-hoc hypotheses H31, H32, H33.

The paper calls them H3.1, H3.2 and H3.3. They mirror H3a, H3b and H3c (same metrics,
tests and decision rules, `srq3.py`) on the Batch G completions: the language model wrote
its answers to `evaluation.questions_llm_file` (eval/questions_llm_revised.jsonl) from
prompts on the official transfer rule (D-033) with evidence-selected explanation sentences
(D-032 R2), and the checkers recompute every claim with the same revised settings
(`srq3.checker_values`, the app's rules `engine.with_app_rules`).

- H31: stats_only fuzzy-false share, Wilson 95 % CI (as H3a).
- H32: fuzzy_grounded minus stats_only false share, McNemar on paired claim slots and
  Wilcoxon on the per-question mean truth (as H3b).
- H33: crisp vs fuzzy checker disagreement, Wilson 95 % CI (as H3c).

Greedy decoding at temperature 0 counts the first seed only (D-031), with the same check.
A question whose revised prompt could not be built ("no_prompt" records of the runner) is
left out of both conditions, so H32 compares the same questions; the counts per condition
and the excluded questions are in each Result's details. Tables: `srq3_revised_breakdown`,
`srq3_revised_examples`. Sample mode: mock revised runs on the fixture's official cells plus
the example questions (eval/examples.jsonl; the fixture has no Bern IR35 data, so their
claims cannot be scored there).
"""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from urban_computing.assistant.transfer import cell_minimum
from urban_computing.evaluation import srq3
from urban_computing.evaluation.invariants import _examples
from urban_computing.evaluation.questions import llm_questions, write_questions
from urban_computing.evaluation.registry import Context, Result, Table, experiment, table
from urban_computing.evaluation.srq3 import _StudyRuns, checker_values  # noqa: F401 (re-export)
from urban_computing.llm import runner

QUESTIONS_FILE = "eval/questions_llm_revised.jsonl"
OUTPUT_DIR = "llm_revised"  # under data/interim/ (never data/interim/llm/, Batch C)
CACHE_KEY = "srq3_revised_runs"


def _sample_runs(ctx: Context) -> _StudyRuns:
    """Mock revised runs on the fixture: the official cells (as srq2_official, never the real
    question file) sampled like `make questions-llm`, plus the example questions."""
    from urban_computing.evaluation.srq2_official import _sample_questions, official_inputs

    _, annotated, config, *_ = official_inputs(ctx)
    cells = [q.model_copy(update={"question_id": f"sample-{i:04d}"})
             for i, q in enumerate(_sample_questions(annotated, config), 1)]  # fmt: skip
    official = config["connections"]["official"]
    buffers = [q.margin_min - cell_minimum(q, official)[0] for q in cells]
    settings = ctx.config["llm"]
    questions, _ = llm_questions(
        cells, buffers, _examples(ctx.config), int(settings.get("n_questions", 120)), ctx.seed
    )
    with TemporaryDirectory(dir=ctx.paths["interim_dir"]) as scratch:
        question_path = Path(scratch) / "questions_llm_revised.jsonl"
        output_dir = Path(scratch) / "llm-mock-revised"
        write_questions(questions, question_path)
        for condition, temperature, seed in srq3._primary_jobs(settings):
            runner.run(question_path, condition, settings["model_id"], temperature, seed,
                       output_dir, mock=True, rules=runner.REVISED)  # fmt: skip
        return srq3._stored_runs(ctx, output_dir, question_path, rules=runner.REVISED)


def revised_runs(ctx: Context) -> _StudyRuns:
    """The Batch G study runs (cached): data/interim/llm_revised/ and the revised question set
    in real mode, mock revised runs in sample mode."""
    if CACHE_KEY not in ctx.cache:
        if ctx.sample:
            study = _sample_runs(ctx)
        else:
            path = Path(ctx.config["evaluation"].get("questions_llm_file", QUESTIONS_FILE))
            output_dir = Path(ctx.paths["interim_dir"]) / OUTPUT_DIR
            study = srq3._stored_runs(ctx, output_dir, path, rules=runner.REVISED)
        ctx.cache[CACHE_KEY] = study
    return ctx.cache[CACHE_KEY]


def _with_no_prompt(result: Result, study: _StudyRuns) -> Result:
    result.details["n_no_prompt"] = dict(study.no_prompt)
    result.details["n_questions_excluded_no_prompt"] = len(study.excluded_questions)
    result.details["questions_excluded_no_prompt"] = list(study.excluded_questions)
    return result


@experiment("H31")
def h31(ctx: Context) -> Result:
    """H3.1: stats-only fuzzy-false proportion on the revised runs (as H3a)."""
    study = revised_runs(ctx)
    return _with_no_prompt(srq3.false_share_result(ctx, study), study)


@experiment("H32")
def h32(ctx: Context) -> Result:
    """H3.2: grounded minus stats-only false share on the revised runs (as H3b)."""
    study = revised_runs(ctx)
    return _with_no_prompt(srq3.grounding_result(ctx, study), study)


@experiment("H33")
def h33(ctx: Context) -> Result:
    """H3.3: crisp vs fuzzy checker disagreement on the revised runs (as H3c)."""
    study = revised_runs(ctx)
    return _with_no_prompt(srq3.disagreement_result(ctx, study), study)


@table("srq3_revised_breakdown")
def breakdown(ctx: Context) -> Table:
    """`srq3_breakdown` for the revised runs."""
    return Table("srq3_revised_breakdown", srq3.breakdown_rows(ctx, revised_runs(ctx).runs))


@table("srq3_revised_examples")
def examples(ctx: Context) -> Table:
    """`srq3_examples` for the revised runs."""
    return Table("srq3_revised_examples", srq3.example_rows(revised_runs(ctx).runs))
