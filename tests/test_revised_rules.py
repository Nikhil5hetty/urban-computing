"""UC-080 (D-034): the defaults are the revised rules; the pre-registered parts are pinned.

- the study config's defaults are the revised rules; `pin_preregistered` restores the old ones;
- the Batch C (preregistered) prompts are byte-identical to the golden written before the
  change (tests/make_prompt_golden.py); revised prompts carry the official minimum, the
  buffer and the evidence ranges;
- revised runner records carry `rules`, Batch C records do not; a revised question without a
  prompt gets a "no_prompt" record;
- I4 checks the prototype (the app's settings) on the official cells plus the examples, and
  the example rule (fail in real mode, count in sample mode);
- the app's chatbot view reads only the revised answers.
"""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest
import yaml

from tests import factories
from tests.make_prompt_golden import GOLDEN, _context, prompts
from urban_computing.assistant.contract import Question
from urban_computing.assistant.engine import NoDataError, pin_preregistered, with_app_rules
from urban_computing.evaluation import invariants, srq2_official
from urban_computing.llm import runner

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
BERN_IR35 = {"hub": "Bern", "arr_line": "IR35", "time_band": "evening_peak",
             "weekday_group": "all"}  # fmt: skip


# ---------------------------------------------------------------------------- defaults


def test_defaults_are_the_revised_rules_and_pin_restores_the_old_ones():
    assert CONFIG["connections"]["transfer_rule"] == "official"
    assert CONFIG["assistant"]["explanation_rule"] == "evidence"
    assert CONFIG["mining"]["evidence_interval"] == "cr1_t"
    assert CONFIG["llm"]["rules"] == "revised" and runner.llm_rules(CONFIG) == "revised"
    old = pin_preregistered(CONFIG)
    assert old["connections"]["transfer_rule"] == "fixed"
    assert old["assistant"]["explanation_rule"] == "qc"
    assert CONFIG["connections"]["transfer_rule"] == "official"  # a copy, not in place
    assert runner.llm_rules({"llm": {}}) == "preregistered"  # older configs: Batch C
    with pytest.raises(ValueError, match="rules"):
        runner.llm_rules(CONFIG, "both")


# ---------------------------------------------------------------------------- prompts


def test_preregistered_prompts_are_byte_identical_to_the_golden():
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    fresh = prompts(renderer=lambda c, cfg: runner._prompt_renderer(c, cfg, "preregistered"))
    assert fresh == golden and len(golden) > 0
    assert all("Official minimum" not in p for q in golden.values() for p in q.values())


def _revised_prompts(tmp_path: Path, questions) -> dict:
    """Render revised prompts on the fixture (synthetic HRDF as in srq2_official)."""
    ctx = _context(tmp_path / "ctx", copy.deepcopy(CONFIG))
    arrivals, connections, hub_ids = invariants._i4_tables(ctx)
    srq2_official.official_inputs(ctx)  # writes the synthetic transfer times
    data = tmp_path / "prompt_data"
    data.mkdir()
    arrivals.to_parquet(data / "arrivals.parquet")
    connections.to_parquet(data / "connections.parquet")
    official = Path(ctx.paths["processed_dir"]) / "official"
    for name in ("transfer_times.json", "hub_journeys.parquet"):
        shutil.copy(official / name, data / name)
    out = {}
    for condition in ("stats_only", "fuzzy_grounded"):
        cfg = copy.deepcopy(CONFIG)
        cfg["data"]["processed_dir"] = str(data)
        cfg["connections"]["hub_stop_ids"] = hub_ids or {
            h: [n, s] for h, (n, s, _) in invariants.SAMPLE_HUB_IDS.items()
        }
        render = runner._prompt_renderer(condition, cfg, "revised")
        for q in questions:
            try:
                out[(q.margin_min, condition)] = render(q)
            except NoDataError as err:
                out[(q.margin_min, condition)] = f"NoDataError: {err}"
    return out


def test_revised_prompts_carry_the_official_minimum_buffer_and_evidence_ranges(tmp_path):
    base = {"hub": "Zürich HB", "arr_line": "IC1", "time_band": "morning_peak",
            "weekday_group": "all"}  # fmt: skip
    above, below = Question(**base, margin_min=8.0), Question(**base, margin_min=4.0)
    out = _revised_prompts(tmp_path, [above, below])
    line = "Official minimum transfer time for this change at Zürich HB: 7 minutes"
    assert (
        line + " (Swiss timetable 2026); your buffer above it: 1 minutes."
        in out[(8.0, "stats_only")]
    )
    assert "with 4 minutes this connection is not offered." in out[(4.0, "fuzzy_grounded")]
    for key in out:
        assert line in out[key], key
    grounded = out[(8.0, "fuzzy_grounded")]
    assert "holds over 95 % range" in grounded  # evidence-selected sentences with their range
    stats = json.loads(out[(8.0, "stats_only")].split("shares from 0 to 1):\n")[1].split("\n")[0])
    assert "official_min_transfer_min" not in stats and "buffer_min" not in stats


# ---------------------------------------------------------------------------- runner


def _records(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def test_revised_records_carry_rules_and_batch_c_records_do_not(tmp_path):
    qfile = tmp_path / "q.jsonl"
    qfile.write_text(factories.sample_question(question_id="q1").model_dump_json() + "\n")
    model = CONFIG["llm"]["model_id"]
    rev = runner.run(qfile, "stats_only", model, 0.0, 1, tmp_path / "rev", mock=True,
                     rules="revised")  # fmt: skip
    old = runner.run(qfile, "stats_only", model, 0.0, 1, tmp_path / "old", mock=True,
                     rules="preregistered")  # fmt: skip
    assert _records(rev)[0]["rules"] == "revised" and "rules" not in _records(old)[0]
    # resuming a Batch C file (no `rules` key) with the preregistered rules still works
    assert runner.run(qfile, "stats_only", model, 0.0, 1, tmp_path / "old", mock=True,
                      rules="preregistered") == old  # fmt: skip


def test_render_turns_no_data_into_no_prompt_only_for_revised():
    def render(question):
        raise NoDataError("no arrivals")

    q = factories.sample_question()
    assert runner._render(render, q, "revised") == (None, "no arrivals")
    with pytest.raises(NoDataError):
        runner._render(render, q, "preregistered")


def test_run_writes_a_no_prompt_record_and_resumes(tmp_path, monkeypatch):
    qfile = tmp_path / "q.jsonl"
    qfile.write_text(
        factories.sample_question(question_id="q1").model_dump_json()
        + "\n"
        + factories.sample_question(question_id="q2", margin_min=9.0).model_dump_json()
        + "\n"
    )

    def renderer(condition, config, rules):
        assert rules == "revised"

        def render(question):
            if question.question_id == "q1":
                raise NoDataError("no usable offered connections")
            return "prompt"

        return render

    monkeypatch.setattr(runner, "_prompt_renderer", renderer)
    monkeypatch.setattr(runner, "_model_generator",
                        lambda *a: (lambda prompt: "Few connections are missed.", {}))  # fmt: skip
    model = CONFIG["llm"]["model_id"]
    path = runner.run(qfile, "fuzzy_grounded", model, 0.0, 1, tmp_path / "out", rules="revised")
    rows = {r["question_id"]: r for r in _records(path)}
    assert rows["q1"]["parse_status"] == "no_prompt" and rows["q1"]["raw_output"] == ""
    assert rows["q1"]["prompt_hash"] is None and "usable" in rows["q1"]["no_prompt_reason"]
    assert rows["q2"]["parse_status"] == "free_text" and rows["q2"]["rules"] == "revised"
    before = path.read_bytes()
    runner.run(qfile, "fuzzy_grounded", model, 0.0, 1, tmp_path / "out", rules="revised")
    assert path.read_bytes() == before  # both questions count as done


def test_run_llm_cli_defaults_and_guard(tmp_path, monkeypatch, capsys):
    import importlib.util

    spec = importlib.util.spec_from_file_location("run_llm", ROOT / "scripts" / "run_llm.py")
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    calls = []
    monkeypatch.setattr(cli.runner, "run", lambda *a, **k: calls.append((a, k)) or "x")
    cli.main(["--mock", "--condition", "stats_only", "--temperature", "0.0", "--seed", "1"])
    (args, kwargs) = calls[-1]
    assert kwargs["rules"] == "revised" and str(args[0]).endswith("questions_llm_revised.jsonl")
    assert Path(args[5]).name == "llm-mock-revised"
    cli.main(["--rules", "preregistered", "--mock", "--condition", "stats_only",
              "--temperature", "0.0", "--seed", "1"])  # fmt: skip
    (args, kwargs) = calls[-1]
    assert kwargs["rules"] == "preregistered" and str(args[0]).endswith("questions.jsonl")
    assert Path(args[5]).name == "llm-mock"
    with pytest.raises(SystemExit):
        cli.main(["--out-dir", str(Path(CONFIG["data"]["interim_dir"]) / "llm"),
                  "--condition", "stats_only", "--temperature", "0.0", "--seed", "1"])  # fmt: skip
    assert "must not write into data/interim/llm/" in capsys.readouterr().err


# ---------------------------------------------------------------------------- I4


def _i4_ctx(tmp_path: Path, examples: list[Question], sample: bool = True, official=None):
    config = copy.deepcopy(CONFIG)
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "examples.jsonl"
    path.write_text("".join(q.model_dump_json() + "\n" for q in examples), encoding="utf-8")
    config["evaluation"]["examples_file"] = str(path)
    if official is not None:
        config["evaluation"]["questions_official_file"] = str(official)
    ctx = _context(tmp_path / ("s" if sample else "r"), config)
    ctx.sample = sample
    return ctx


def _fixture_cell(tmp_path: Path) -> Question:
    ctx = _context(tmp_path / "cells", copy.deepcopy(CONFIG))
    _, annotated, config, *_ = srq2_official.official_inputs(ctx)
    return srq2_official._sample_questions(annotated, config)[0]


def test_i4_checks_the_app_settings_on_official_cells_and_examples(tmp_path):
    cell = _fixture_cell(tmp_path)
    answerable = cell.model_copy(update={"question_id": "ok"})
    no_data = Question(**BERN_IR35, margin_min=7.0, question_id="no_data")
    ctx = _i4_ctx(tmp_path, [answerable, no_data])
    result = invariants.faithful_explanations(ctx)
    d = result.details
    assert result.passed, d  # sample mode: the unanswerable example is only counted
    assert d["question_set"] == "fixture official cells" and d["n_questions"] > 0
    assert (d["n_examples"], d["n_examples_answered"]) == (2, 1)
    assert [e["question_id"] for e in d["examples_unanswered"]] == ["no_data"]
    assert (d["transfer_rule"], d["explanation_rule"]) == ("official", "evidence")


def test_i4_fails_in_real_mode_when_an_example_cannot_be_answered(tmp_path):
    cell = _fixture_cell(tmp_path)
    official = tmp_path / "official.jsonl"
    official.write_text(cell.model_copy(update={"question_id": "q1"}).model_dump_json() + "\n")
    sample_ctx = _context(tmp_path / "data", copy.deepcopy(CONFIG))
    inputs = srq2_official.official_inputs(sample_ctx)
    answerable = cell.model_copy(update={"question_id": "ok"})
    no_data = Question(**BERN_IR35, margin_min=7.0, question_id="no_data")
    for examples, passed in (([answerable], True), ([answerable, no_data], False)):
        ctx = _i4_ctx(tmp_path / str(len(examples)), examples, sample=False, official=official)
        ctx.cache["official_inputs"] = inputs  # the fixture's tables, read as "real" data
        result = invariants.faithful_explanations(ctx)
        assert result.passed is passed, result.details
        assert result.details["question_set"] == str(official)


def test_i4_uses_the_same_settings_as_the_app():
    from app.data import app_config, load

    data = load(sample=True)
    _, app_cfg = app_config(data)
    ctx = _context(Path(data.tmp.name) / "i4", copy.deepcopy(CONFIG))
    _, _, official, *_ = srq2_official.official_inputs(ctx)
    i4_cfg = with_app_rules(official)
    for keys in (("connections", "transfer_rule"), ("assistant", "explanation_rule"),
                 ("connections", "official"), ("mining",)):  # fmt: skip
        a, b = app_cfg, i4_cfg
        for k in keys:
            a, b = a[k], b[k]
        assert a == b, keys


# ---------------------------------------------------------------------------- app


def test_app_chatbot_reads_only_the_revised_answers(tmp_path):
    from app.data import cached_llm_answer

    q = Question(**BERN_IR35, margin_min=7.0)
    (tmp_path / "eval").mkdir()
    for name in ("questions.jsonl", "questions_llm_revised.jsonl"):
        (tmp_path / "eval" / name).write_text(
            q.model_copy(update={"question_id": "example_main"}).model_dump_json() + "\n"
        )
    model = CONFIG["llm"]["model_id"]
    old = tmp_path / "data" / "interim" / "llm"  # Batch C answers, planted: must be ignored
    runner.run(tmp_path / "eval" / "questions.jsonl", "fuzzy_grounded", model, 0.0, 1, old,
               mock=True, rules="preregistered")  # fmt: skip
    assert cached_llm_answer(q, root=tmp_path) is None
    new = tmp_path / "data" / "interim" / "llm_revised"
    runner.run(tmp_path / "eval" / "questions_llm_revised.jsonl", "fuzzy_grounded", model, 0.0,
               1, new, mock=True, rules="revised")  # fmt: skip
    qid, raw = cached_llm_answer(q, root=tmp_path)
    assert qid == "example_main" and raw.startswith('{"claims"')
    other = Question(**{**BERN_IR35, "arr_line": "IC8"}, margin_min=7.0)
    assert cached_llm_answer(other, root=tmp_path) is None  # "no stored answer"
