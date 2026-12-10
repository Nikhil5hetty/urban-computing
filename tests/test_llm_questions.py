"""UC-080 (D-034): the revised language-model question set eval/questions_llm_revised.jsonl.

120 questions drawn from eval/questions_official.jsonl with the study seed, 8 per (hub,
buffer), plus the two example questions of eval/examples.jsonl unchanged; built from
committed files only, so the committed set is reproduced byte for byte.
"""

from __future__ import annotations

import importlib.util
import json
from collections import Counter
from pathlib import Path

import pytest
import yaml

from urban_computing.assistant.contract import Question
from urban_computing.evaluation.questions import buffers_from_manifest, llm_questions

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
OFFICIAL = ROOT / "eval" / "questions_official.jsonl"
MANIFEST = ROOT / "eval" / "questions_official_manifest.json"
EXAMPLES = ROOT / "eval" / "examples.jsonl"
COMMITTED = ROOT / "eval" / "questions_llm_revised.jsonl"


def _read(path: Path) -> list[Question]:
    return [Question.model_validate_json(x) for x in path.read_text("utf-8").splitlines() if x]


def _build(seed: int | None = None):
    official = _read(OFFICIAL)
    buffers = buffers_from_manifest(official, json.loads(MANIFEST.read_text("utf-8")))
    return official, buffers, llm_questions(
        official, buffers, _read(EXAMPLES), CONFIG["llm"]["n_questions"],
        CONFIG["study"]["seed"] if seed is None else seed,
    )  # fmt: skip


def test_120_plus_two_stratified_by_hub_and_buffer_with_the_examples():
    official, buffers, (questions, manifest) = _build()
    assert len(questions) == 122 and manifest["n_questions"] == 122
    sampled, examples = questions[:120], questions[120:]
    assert examples == _read(EXAMPLES)  # exactly as in eval/examples.jsonl, not redefined
    assert [q.question_id for q in examples] == ["example_main", "example_flag"]
    buffer_of = {q.question_id: b for q, b in zip(official, buffers, strict=True)}
    strata = Counter((q.hub, buffer_of[q.question_id]) for q in sampled)
    assert len(strata) == 15 and set(strata.values()) == {8}
    assert set(buffer_of.values()) == {0.0, 1.0, 2.0, 3.0, 5.0}
    assert len({q.question_id for q in sampled}) == 120
    assert all(q in official for q in sampled)


def test_deterministic_for_a_seed_and_different_for_another():
    assert _build()[2] == _build()[2]
    assert _build(seed=1)[2][0][:120] != _build()[2][0][:120]


def test_committed_file_is_reproduced_byte_for_byte(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "make_llm_questions", ROOT / "scripts" / "make_llm_questions.py"
    )
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    out = tmp_path / "questions_llm_revised.jsonl"
    assert cli.main(["--output", str(out)]) == 0
    assert out.read_bytes() == COMMITTED.read_bytes()
    manifest = json.loads((tmp_path / "questions_llm_revised_manifest.json").read_text("utf-8"))
    committed = json.loads(COMMITTED.with_name("questions_llm_revised_manifest.json").read_text())
    assert manifest == committed and manifest["seed"] == CONFIG["study"]["seed"]


def test_small_strata_give_all_their_questions_and_buffers_must_be_unique():
    q = [Question(hub="Bern", arr_line="IR35", time_band="midday", weekday_group="all",
                  margin_min=6.0 + i % 2, question_id=f"q{i}") for i in range(5)]  # fmt: skip
    chosen, manifest = llm_questions(q, [float(i % 2) for i in range(5)], [], 4, 7)
    assert len(chosen) == 4 and [s["n"] for s in manifest["strata"]] == [2, 2]
    chosen, manifest = llm_questions(q[:3], [0.0, 1.0, 0.0], [], 10, 7)
    assert len(chosen) == 3  # fewer questions than requested: all of them
    with pytest.raises(ValueError, match="unique"):
        llm_questions(q[:2], [0.0, 0.0], [q[0]], 2, 7)
    with pytest.raises(ValueError, match="buffer"):
        buffers_from_manifest(q[:1], {"strata_counts": []})
