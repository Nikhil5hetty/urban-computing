"""UC-080 (D-034): SRQ3 on the revised rules, H31-H33 (paper H3.1-H3.3).

Verdict rules equal to H3a-H3c at constructed points; the checkers recompute claims on the
official rule (slack against T_pair); revised and Batch C completions are never mixed; a
question without a prompt ("no_prompt") is left out of both conditions and counted; the
sample run, its details and the ablation rows.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
import pytest
import yaml

from tests.make_prompt_golden import _context
from urban_computing.assistant.engine import official_segment, personal_slack, with_app_rules
from urban_computing.evaluation import ablations, srq2_official, srq3, srq3_revised
from urban_computing.evaluation.questions import write_questions
from urban_computing.evaluation.registry import Result
from urban_computing.evaluation.run import verdict
from urban_computing.evaluation.srq3 import checker_values
from urban_computing.llm import runner

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
SPECS = {h["id"]: h for h in yaml.safe_load(
    (ROOT / "eval" / "hypotheses.yaml").read_text(encoding="utf-8"))["hypotheses"]}  # fmt: skip


@pytest.mark.parametrize(
    "hid,result,expected",
    [
        ("H31", Result(point=0.25, ci_low=0.2, ci_high=0.3), "supported"),
        ("H31", Result(point=0.03, ci_low=0.01, ci_high=0.06), "not_supported"),
        ("H31", Result(point=0.10, ci_low=0.08, ci_high=0.12), "inconclusive"),
        ("H32", Result(point=-0.1, p=0.01), "supported"),
        ("H32", Result(point=-0.1, p=0.2), "not_supported"),
        ("H32", Result(point=0.05, p=0.01), "inconclusive"),
        ("H33", Result(point=0.15, ci_low=0.05, ci_high=0.2), "supported"),
        ("H33", Result(point=0.01, ci_low=0.0, ci_high=0.03), "not_supported"),
        ("H33", Result(point=0.05, ci_low=0.03, ci_high=0.08), "inconclusive"),
    ],
)
def test_verdict_rules_mirror_h3a_h3c(hid, result, expected):
    assert verdict(SPECS[hid], result) == expected
    old = {"H31": "H3a", "H32": "H3b", "H33": "H3c"}[hid]
    assert verdict(SPECS[old], result) == expected  # the same rules
    assert SPECS[hid]["post_hoc"] is True and SPECS[hid]["decision"] == "D-034"


def _sample(tmp_path: Path):
    ctx = _context(tmp_path / "ctx", copy.deepcopy(CONFIG))
    arrivals, annotated, config, *_ = srq2_official.official_inputs(ctx)
    cells = srq2_official._sample_questions(annotated, config)
    return ctx, arrivals, annotated, with_app_rules(config), cells


def test_checker_values_use_t_pair_under_the_official_rule(tmp_path):
    from urban_computing.assistant.engine import hub_arrivals

    ctx, arrivals, annotated, config, cells = _sample(tmp_path)
    seen_other = False
    for q in cells:
        values = checker_values(q, hub_arrivals(q, arrivals, config), annotated, config)
        rows = official_segment(q, annotated)
        expected = personal_slack(rows, q.margin_min, rows["t_pair"].to_numpy(dtype=float))
        np.testing.assert_array_equal(values["connection_slack_minutes"], expected)
        assert len(values["connection_slack_minutes.time_band"]) == len(rows)
        seen_other |= bool((rows["t_pair"] != 2.0).any())
    assert seen_other  # the official minimum differs from the fixed 2 min on the fixture


def _mock_revised(ctx, tmp_path: Path, questions, rules="revised") -> tuple[Path, Path]:
    qpath = tmp_path / "q.jsonl"
    write_questions(questions, qpath)
    out = tmp_path / "out"
    settings = ctx.config["llm"]
    for condition, temperature, seed in srq3._primary_jobs(settings):
        runner.run(qpath, condition, settings["model_id"], temperature, seed, out, mock=True,
                   rules=rules)  # fmt: skip
    return qpath, out


def test_revised_and_batch_c_completions_are_never_mixed(tmp_path):
    ctx, _, _, _, cells = _sample(tmp_path)
    qs = [q.model_copy(update={"question_id": f"q{i}"}) for i, q in enumerate(cells[:2])]
    qpath, out = _mock_revised(ctx, tmp_path / "rev", qs)
    with pytest.raises(ValueError, match="not a preregistered run"):
        srq3._stored_runs(ctx, out, qpath)
    qpath, out = _mock_revised(ctx, tmp_path / "old", qs, rules="preregistered")
    with pytest.raises(ValueError, match="not a revised run"):
        srq3._stored_runs(ctx, out, qpath, rules="revised")


def test_no_prompt_question_is_left_out_of_both_conditions(tmp_path):
    ctx, _, _, _, cells = _sample(tmp_path)
    qs = [q.model_copy(update={"question_id": f"q{i}"}) for i, q in enumerate(cells[:3])]
    qpath, out = _mock_revised(ctx, tmp_path, qs)
    for path in (out / "fuzzy_grounded").rglob("*.jsonl"):  # q0 has no grounded prompt
        rows = [json.loads(x) for x in path.read_text().splitlines()]
        for row in rows:
            if row["question_id"] == "q0":
                row.update(parse_status="no_prompt", raw_output="", prompt_hash=None,
                           no_prompt_reason="fewer than 20 usable offered connections")  # fmt: skip
        path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    study = srq3._stored_runs(ctx, out, qpath, rules="revised")
    assert study.excluded_questions == ["q0"]
    assert study.no_prompt == {"stats_only": 0, "fuzzy_grounded": 1}
    assert not study.missing_primary_completions  # excluded, not missing
    assert {r.question.question_id for r in study.runs} == {"q1", "q2"}
    for condition in ("stats_only", "fuzzy_grounded"):
        assert {r.question.question_id for r in study.runs if r.condition == condition} == {
            "q1", "q2"}  # fmt: skip
    ctx.cache[srq3_revised.CACHE_KEY] = study
    result = srq3_revised.h32(ctx)
    assert result.details["n_questions_excluded_no_prompt"] == 1
    assert result.details["n_no_prompt"] == {"stats_only": 0, "fuzzy_grounded": 1}
    assert result.details["n_paired_questions"] <= 2


def test_sample_run_reports_h31_h33_with_examples_and_no_prompt_counts(tmp_path):
    ctx, *_ = _sample(tmp_path)
    study = srq3_revised.revised_runs(ctx)
    ids = {r.question.question_id for r in study.runs}
    assert {"example_main", "example_flag"} <= ids  # the examples are part of the set
    assert any(i.startswith("sample-") for i in ids)
    for fn in (srq3_revised.h31, srq3_revised.h32, srq3_revised.h33):
        result = fn(ctx)
        assert result.details["n_no_prompt"] == {"stats_only": 0, "fuzzy_grounded": 0}
        assert result.details["n_questions_excluded_no_prompt"] == 0
        assert "n_greedy_outputs_differing_across_seeds" in result.details
    assert srq3_revised.h31(ctx).details["n_outputs"] > 0
    rows = srq3_revised.breakdown(ctx).rows
    assert rows and {r["condition"] for r in rows} == {"stats_only", "fuzzy_grounded"}


def test_ablations_cover_h31_h33_like_h3a_h3c():
    by_setting = {(a.name, a.setting): a.hypotheses for a in ablations.ablations(CONFIG)}
    for (name, setting), hyps in by_setting.items():
        old = [h for h in hyps if h in ("H3a", "H3b", "H3c")]
        new = [h for h in hyps if h in ("H31", "H32", "H33")]
        assert [h.replace("H3a", "H31").replace("H3b", "H32").replace("H3c", "H33")
                for h in old] == new, (name, setting)  # fmt: skip
        if new:  # appended after the existing hypotheses of the setting
            assert list(hyps[-len(new) :]) == new
    assert by_setting[("crisp_late", "official_ge_3")] == ("H3c", "H33")
