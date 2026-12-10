"""UC-079: scripts/example_answers.py answers the paper's example questions exactly as the
app does (app.data.app_config), and its JSON carries the sample flag and the fingerprint of
the results it belongs to (checked by scripts/export_paper_numbers.py in a real build).

The fixture has no Bern IR35 arrivals, so the tests answer the same two kinds of question at
Zürich HB (IC1, morning peak): one above and one below the fixture's official minimum.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


ex = _load("example_answers")


def _examples(tmp_path: Path) -> Path:
    path = tmp_path / "examples.jsonl"
    line = {"hub": "Zürich HB", "arr_line": "IC1", "arr_product": None, "dep_line": None,
            "dep_product": None, "time_band": "morning_peak", "weekday_group": "all"}  # fmt: skip
    path.write_text(
        json.dumps({**line, "margin_min": 8.0, "question_id": "example_main"})
        + "\n"
        + json.dumps({**line, "margin_min": 4.0, "question_id": "example_flag"})
        + "\n",
        encoding="utf-8",
    )
    return path


def test_repository_examples_file_defines_both_questions():
    from urban_computing.assistant.contract import Question

    qs = ex.load_examples()
    assert [q.question_id for q in qs] == ["example_main", "example_flag"]
    main, flag = qs
    assert all(isinstance(q, Question) for q in qs)
    assert (main.hub, main.arr_line, main.time_band, main.weekday_group) == (
        "Bern",
        "IR35",
        "evening_peak",
        "all",
    )
    assert (main.margin_min, flag.margin_min) == (7.0, 4.0)
    assert main.model_copy(update={"margin_min": 4.0, "question_id": "example_flag"}) == flag


def test_sample_answers_equal_the_apps_answers(tmp_path):
    from app.data import app_config, load
    from urban_computing.assistant.engine import answer

    results = tmp_path / "results.json"
    meta = {"git_sha": "abc", "config_hash": "def", "timestamp": "t", "sample": True}
    results.write_text(json.dumps({"meta": meta}))
    report = ex.build(True, _examples(tmp_path), results)
    assert report["sample"] is True and report["transfer_rule"] == "official"
    assert report["results_fingerprint"] == {"git_sha": "abc", "config_hash": "def",
                                             "timestamp": "t"}  # fmt: skip
    assert report["data_manifest_sha256"] is None
    data = load(sample=True)
    connections, config = app_config(data)
    assert config["assistant"]["explanation_rule"] == "evidence"
    by_id = {a["question_id"]: a for a in report["answers"]}
    for q in ex.load_examples(_examples(tmp_path), config):
        expected = ex.describe(answer(q, connections, data.arrivals, data.vocab, config))
        assert json.loads(json.dumps(by_id[q.question_id])) == json.loads(json.dumps(expected))
    main, flag = by_id["example_main"], by_id["example_flag"]
    assert main["explanation_rule"] == "evidence" and main["official_min_transfer_min"] == 7.0
    assert main["below_official_minimum"] is False and flag["below_official_minimum"] is True
    assert flag["official_note"] and "not offered" in flag["official_note"]
    extras = [e for e in main["explanations"] if e["evidence"] is not None]
    assert extras and all(e["evidence_text"].startswith("holds over 95 % range") for e in extras)


def test_real_mode_needs_real_results(tmp_path):
    with pytest.raises(RuntimeError, match="make eval"):
        ex.build(False, _examples(tmp_path), tmp_path / "missing.json")
    sample = tmp_path / "results.json"
    sample.write_text(json.dumps({"meta": {"sample": True}}))
    with pytest.raises(RuntimeError, match="make eval"):
        ex.build(False, _examples(tmp_path), sample)
    assert ex.main(["--examples", str(_examples(tmp_path)), "--results", str(sample),
                    "--out", str(tmp_path / "out.json")]) == 2  # fmt: skip
    assert not (tmp_path / "out.json").exists()


def test_main_writes_json_only_to_out(tmp_path, capsys):
    out = tmp_path / "sub" / "example_answers.json"
    assert ex.main(["--sample", "--examples", str(_examples(tmp_path)),
                    "--results", str(tmp_path / "none.json"), "--out", str(out)]) == 0  # fmt: skip
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["sample"] is True and report["results_fingerprint"] is None
    assert [a["question_id"] for a in report["answers"]] == ["example_main", "example_flag"]
    printed = capsys.readouterr().out
    assert "== example_main" in printed and "badge:" in printed and "not offered" in printed


def test_export_refuses_this_sample_file_for_real_results(tmp_path):
    """A fixture-made example file never passes a real build (fingerprint and sample flag)."""
    exp = _load("export_paper_numbers")
    out = tmp_path / "example_answers.json"
    assert ex.main(["--sample", "--examples", str(_examples(tmp_path)),
                    "--results", str(tmp_path / "none.json"), "--out", str(out)]) == 0  # fmt: skip
    example = json.loads(out.read_text(encoding="utf-8"))
    real = {"meta": {"git_sha": "abc", "config_hash": "def", "timestamp": "t", "sample": False}}
    assert exp.example_problem(example, real) == "made on the synthetic sample"
    example["sample"] = False  # even relabelled, the fingerprint does not match
    assert "other results" in exp.example_problem(example, real)
