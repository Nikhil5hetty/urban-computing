"""UC-080 / UC-081 (D-034 and its correction of 10 Dec 2026): the revised language-model
question set eval/questions_llm_revised.jsonl.

All 450 questions of eval/questions_official.jsonl in file order plus the two example
questions of eval/examples.jsonl, unchanged (parity with Batch C, which answered all of
eval/questions.jsonl); built from committed files only, so the committed set is reproduced
byte for byte. The runner resumes per question id: rows stored for a question count as
done under the full set. UC-103 (D-041) drew the set again from the 13 weeks with the same
question ids, so rows of the October runs must not be resumed (batch K0 moved them aside).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest
import yaml

from urban_computing.assistant.contract import Question
from urban_computing.evaluation.questions import buffers_from_manifest, llm_questions
from urban_computing.llm import runner

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
OFFICIAL = ROOT / "eval" / "questions_official.jsonl"
MANIFEST = ROOT / "eval" / "questions_official_manifest.json"
EXAMPLES = ROOT / "eval" / "examples.jsonl"
COMMITTED = ROOT / "eval" / "questions_llm_revised.jsonl"
FIRST_ATTEMPT = (
    ROOT / "tests" / "fixtures" / "regression" / "questions_llm_batch_g_first_attempt.json"
)


def _read(path: Path) -> list[Question]:
    return [Question.model_validate_json(x) for x in path.read_text("utf-8").splitlines() if x]


def test_full_official_set_in_order_plus_the_examples():
    official, examples = _read(OFFICIAL), _read(EXAMPLES)
    questions, manifest = llm_questions(official, examples)
    assert len(official) == 450 and len(questions) == 452 == manifest["n_questions"]
    assert questions[:450] == official  # every official question, in file order, no sampling
    assert questions[450:] == examples  # exactly as in eval/examples.jsonl, not redefined
    assert manifest["examples"] == ["example_main", "example_flag"]
    assert "n_questions" not in CONFIG["llm"]  # no sample size any more (UC-081)


def test_manifest_counts_per_hub_and_buffer_are_descriptive():
    official = _read(OFFICIAL)
    buffers = buffers_from_manifest(official, json.loads(MANIFEST.read_text("utf-8")))
    _, manifest = llm_questions(official, _read(EXAMPLES), buffers)
    assert len(manifest["strata"]) == 15 and {s["n"] for s in manifest["strata"]} == {30}
    assert sum(s["n"] for s in manifest["strata"]) == 450


def test_committed_file_is_reproduced_byte_for_byte(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "make_llm_questions", ROOT / "scripts" / "make_llm_questions.py"
    )
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    out = tmp_path / "questions_llm_revised.jsonl"
    assert cli.main(["--output", str(out)]) == 0
    assert out.read_bytes() == COMMITTED.read_bytes()
    assert len(COMMITTED.read_text().splitlines()) == 452
    manifest = json.loads((tmp_path / "questions_llm_revised_manifest.json").read_text("utf-8"))
    committed = json.loads(COMMITTED.with_name("questions_llm_revised_manifest.json").read_text())
    assert manifest == committed


def test_october_rows_would_be_resumed_under_the_same_ids_with_other_questions():
    """D-041: the 13-week set keeps the question ids of the October set (job 24823008's first
    attempt answered 122 of them) but most records differ, so resuming October rows would pair
    old answers with new questions. Batch K0 moved data/interim/llm* to data/october/ before
    K4 (docs/REALDATA_RUNS.md); only the two examples are unchanged."""
    first = json.loads(FIRST_ATTEMPT.read_text(encoding="utf-8"))["records"]
    lines = COMMITTED.read_bytes().splitlines(keepends=True)
    new = {json.loads(x)["question_id"]: hashlib.sha256(x).hexdigest() for x in lines}
    assert len(first) == 122 and set(first) <= set(new)
    same = {qid for qid in first if new[qid] == first[qid]}
    assert {"example_main", "example_flag"} <= same and len(same) == 8


def test_stored_first_attempt_rows_count_as_done_under_the_full_set(tmp_path):
    """The runner's resume check compares only the run settings (condition, model, revision,
    temperature, seed, max_new_tokens, mock, rules), not the question set: rows of the first
    attempt stay, and a rerun on the full set only adds the missing questions."""
    first = set(json.loads(FIRST_ATTEMPT.read_text(encoding="utf-8"))["records"])
    lines = COMMITTED.read_text(encoding="utf-8").splitlines(keepends=True)
    subset = tmp_path / "first_attempt.jsonl"
    subset.write_text("".join(x for x in lines if json.loads(x)["question_id"] in first))
    model = CONFIG["llm"]["model_id"]
    path = runner.run(subset, "fuzzy_grounded", model, 0.0, 1, tmp_path / "out", mock=True,
                      rules="revised")  # fmt: skip
    before = path.read_bytes()
    assert len(before.splitlines()) == 122
    with path.open("rb") as stream:
        settings = {k: json.loads(before.splitlines()[0])[k]
                    for k in ("condition", "model_id", "model_revision", "temperature", "seed",
                              "max_new_tokens", "mock", "rules")}  # fmt: skip
        assert runner._completed(stream, settings) == first
    assert runner.run(COMMITTED, "fuzzy_grounded", model, 0.0, 1, tmp_path / "out", mock=True,
                      rules="revised") == path  # fmt: skip
    after = path.read_bytes()
    assert after.startswith(before)  # the 122 stored rows are kept as they are
    ids = [json.loads(x)["question_id"] for x in after.splitlines()]
    assert len(ids) == 452 and len(set(ids)) == 452
    assert set(ids[122:]) == {json.loads(x)["question_id"] for x in lines} - first


def test_ids_must_be_present_and_unique():
    q = Question(hub="Bern", arr_line="IR35", time_band="midday", weekday_group="all",
                 margin_min=6.0, question_id="q1")  # fmt: skip
    with pytest.raises(ValueError, match="unique"):
        llm_questions([q], [q])
    with pytest.raises(ValueError, match="unique"):
        llm_questions([q.model_copy(update={"question_id": None})], [])
    with pytest.raises(ValueError, match="buffer"):
        buffers_from_manifest([q], {"strata_counts": []})
    with pytest.raises(ValueError, match="one buffer"):
        llm_questions([q], [], buffers=[])
