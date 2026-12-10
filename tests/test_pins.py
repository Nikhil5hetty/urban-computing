"""UC-076 (D-033) and UC-078 (D-032 R2): H2a, H2b, H21, H22, SRQ3, I4 and the LLM prompts
stay on the fixed 2-minute rule and on the Qc-selected explanation sentences.

Each consumer pins `transfer_rule: fixed` and `assistant.explanation_rule: qc` explicitly, so
setting the study config to `official` / `evidence` must not change any of their numbers
(the Batch C prompts were built with 2 min and with the Qc-selected sentences).
"""

from __future__ import annotations

import copy
from pathlib import Path

import numpy as np
import pytest
import yaml

from tests import factories
from urban_computing.assistant.engine import (
    connection_segment,
    personal_slack,
    pin_preregistered,
)
from urban_computing.evaluation import invariants, srq2, srq2_official, srq3
from urban_computing.evaluation.registry import Context
from urban_computing.llm import runner

ROOT = Path(__file__).resolve().parents[1]
# The pre-registered base (D-034: the study defaults are now the revised rules); every test
# checks that switching it to official / evidence leaves the pre-registered consumers unchanged.
CONFIG = pin_preregistered(
    yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
)


def _official(config: dict, variant: str = "official") -> dict:
    """The study config with the official transfer rule, the evidence explanation rule, or
    both (`variant` official | evidence | both)."""
    out = copy.deepcopy(config)
    if variant in ("official", "both"):
        out["connections"]["transfer_rule"] = "official"
    if variant in ("evidence", "both"):
        out.setdefault("assistant", {})["explanation_rule"] = "evidence"
    return out


VARIANTS = ["official", "evidence", "both"]


def _ctx(tmp_path: Path, config: dict, name: str) -> Context:
    base = tmp_path / name
    (base / "interim").mkdir(parents=True)
    (base / "processed").mkdir()
    fixtures = ROOT / "tests" / "fixtures" / "ist_sample"
    return Context(
        config=config,
        sample=True,
        paths={"raw_dir": str(fixtures), "service_points_dir": str(fixtures),
               "interim_dir": str(base / "interim"), "processed_dir": str(base / "processed"),
               "arrivals": str(base / "processed" / "arrivals.parquet"),
               "connections": str(base / "processed" / "connections.parquet"),
               "vocabulary": str(ROOT / "config" / "vocabulary.yaml")},
        seed=config["study"]["seed"],
    )  # fmt: skip


def _checks(study) -> list:
    return [(r.condition, r.temperature, r.seed, r.question, r.checks) for r in study.runs]


@pytest.mark.parametrize("variant", VARIANTS)
def test_srq3_checker_values_use_two_minutes_regardless_of_transfer_rule(tmp_path, variant):
    assert CONFIG["connections"]["min_transfer_minutes_default"] == 2
    fixed = srq3._runs(_ctx(tmp_path, CONFIG, "fixed"))
    official = srq3._runs(_ctx(tmp_path, _official(CONFIG, variant), "official"))
    assert fixed.runs and _checks(fixed) == _checks(official)
    ctx = _ctx(tmp_path, _official(CONFIG, variant), "values")
    arrivals, connections, _ = invariants._i4_tables(ctx)
    question = fixed.runs[0].question
    values = srq3._values(question, arrivals, connections, 2.0)
    expected = personal_slack(connection_segment(question, connections), question.margin_min, 2.0)
    np.testing.assert_array_equal(values["connection_slack_minutes"], expected)


@pytest.mark.parametrize("variant", VARIANTS)
@pytest.mark.parametrize("key", ["H2a", "H2b", "H21", "H22"])
def test_srq2_experiments_unchanged_with_official_or_evidence_rule(tmp_path, key, variant):
    fn = {"H2a": srq2.h2a, "H2b": srq2.h2b, "H21": srq2_official.h21,
          "H22": srq2_official.h22}[key]  # fmt: skip
    fixed = fn(_ctx(tmp_path, CONFIG, "fixed"))
    official = fn(_ctx(tmp_path, _official(CONFIG, variant), "official"))
    assert fixed == official


@pytest.mark.parametrize("variant", VARIANTS)
def test_i4_unchanged_with_official_rule(tmp_path, variant):
    fixed = invariants.faithful_explanations(_ctx(tmp_path, CONFIG, "fixed"))
    official = invariants.faithful_explanations(
        _ctx(tmp_path, _official(CONFIG, variant), "official")
    )
    assert fixed.passed and fixed == official


@pytest.mark.parametrize("variant", VARIANTS)
@pytest.mark.parametrize("condition", ["stats_only", "fuzzy_grounded"])
def test_llm_prompts_unchanged_with_official_rule(tmp_path, condition, variant):
    ctx = _ctx(tmp_path, CONFIG, "tables")
    arrivals, connections, hub_ids = invariants._i4_tables(ctx)
    processed = tmp_path / "prompt_data"
    processed.mkdir()
    arrivals.to_parquet(processed / "arrivals.parquet")
    connections.to_parquet(processed / "connections.parquet")
    prompts = []
    for config in (CONFIG, _official(CONFIG, variant)):
        config = copy.deepcopy(config)
        config["data"]["processed_dir"] = str(processed)
        config["connections"]["hub_stop_ids"] = hub_ids
        render = runner._prompt_renderer(condition, config, "preregistered")
        question = factories.sample_question(
            hub="Zürich HB", arr_line="IC1", dep_line=None, time_band="morning_peak",
            weekday_group="all",
        )  # fmt: skip
        prompts.append(render(question))
    assert prompts[0] == prompts[1]
