"""UC-076 (D-033): eval/questions.jsonl is unchanged; the official question set uses
segments of offered pairs and margins T_cell + buffer."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from tests import factories
from urban_computing.assistant.transfer import with_official
from urban_computing.evaluation.questions import _question_set

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
# sha256 of eval/questions.jsonl as committed at 8a072a2 (Batch B, before D-033).
# UC-103 (D-041): drawn again from the 13 weeks (12 Sep - 11 Dec 2026), batch K3 on UBELIX.
QUESTIONS_SHA256 = "5fd9c5c73c1d051aab3e13861c41512e4ccc21051b5944d59b526c60e213d731"
# _question_set(_pairs()) of src/urban_computing/evaluation/questions.py at 8a072a2:
# questions + manifest without library versions, see _digest(); 162 questions. The data has no
# p_miss on a borderline edge, so the result does not depend on platform float rounding.
FIXED_DIGEST = "9f74c095dbd5387f708491ec2a8b0a10f23408ede06399d8f26605080f1ab436"


def _pairs(planned: float = 4.0, missed_gap: float = -10.0, made_gap: float = 20.0):
    frames = []
    for hub in CONFIG["connections"]["hubs"]:
        for band in ("early", "morning_peak", "evening"):
            for route in ("IC1", "IR16", "RE3"):
                seg = factories.connections(
                    [None, missed_gap, *([made_gap] * 18), None],
                    planned_gap_min=planned, hub=hub, time_band=band, arr_line=route,
                )  # fmt: skip
                seg.loc[20, "b_cancelled"] = False  # unknown gap
                frames.append(seg)
    return pd.concat(frames, ignore_index=True)


def _digest(questions, manifest) -> str:
    manifest = {k: v for k, v in manifest.items() if k != "versions"}
    blob = "".join(q.model_dump_json() + "\n" for q in questions)
    blob += json.dumps(manifest, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()


def test_committed_question_file_is_byte_identical():
    digest = hashlib.sha256((ROOT / "eval" / "questions.jsonl").read_bytes()).hexdigest()
    assert digest == QUESTIONS_SHA256


def test_fixed_sampler_output_equals_pre_d033_code():
    questions, manifest = _question_set(_pairs(), CONFIG, CONFIG["study"]["seed"])
    assert len(questions) == 162
    assert _digest(questions, manifest) == FIXED_DIGEST
    explicit = _question_set(_pairs(), CONFIG, CONFIG["study"]["seed"], rule="fixed")
    assert _digest(*explicit) == FIXED_DIGEST


def _transfer_times():
    def hub(minutes):
        return {"umsteigb": {"ic_ic": minutes, "other": minutes}, "umsteigl": [],
                "umsteigv": [], "umsteigz": []}  # fmt: skip

    return {"hubs": {"Zürich HB": hub(7), "Bern": hub(6), "Olten": hub(5)}}


def test_official_margins_are_t_cell_plus_buffer_on_offered_segments():
    offered = _pairs(planned=8.0, missed_gap=-6.0, made_gap=24.0)
    # Same cells with a planned gap below every hub minimum: never offered, never sampled.
    blocked = _pairs(planned=3.0).assign(arr_line=lambda f: f["arr_line"] + "x")
    pairs, config = with_official(pd.concat([offered, blocked], ignore_index=True), CONFIG,
                                  _transfer_times())  # fmt: skip
    questions, manifest = _question_set(pairs, config, CONFIG["study"]["seed"], rule="official")
    buffers = config["connections"]["official_buffers_minutes"]
    t_hub = {"Zürich HB": 7, "Bern": 6, "Olten": 5}
    for q in questions:
        assert q.margin_min - t_hub[q.hub] in buffers
        assert not (q.arr_line or "").endswith("x")
    assert {(q.hub, q.margin_min) for q in questions} == {
        (h, t + b) for h, t in t_hub.items() for b in buffers
    }
    assert manifest["transfer_rule"] == "official"
    assert manifest["margins_by_hub"]["Bern"] == {b: 6 + b for b in buffers}
    assert {row["buffer_min"] for row in manifest["strata_counts"]} == set(buffers)
    again, _ = _question_set(pairs, config, CONFIG["study"]["seed"], rule="official")
    assert [q.model_dump() for q in again] == [q.model_dump() for q in questions]


def test_unknown_rule_is_rejected():
    with pytest.raises(ValueError, match="rule"):
        _question_set(_pairs(), CONFIG, 1, rule="nearest")
