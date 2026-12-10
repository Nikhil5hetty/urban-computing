"""Golden of the Batch C (preregistered) prompts on the fixture, for D-034 (UC-080).

    uv run python -m tests.make_prompt_golden

Renders both study conditions with `llm.runner._prompt_renderer` for the fixture's observed
question cells (I4's cells: one per hub x arriving line x time band x margin) on the
synthetic tables, exactly as Batch C rendered them. Written on main at 9425929, before any
D-034 edit; tests/test_revised_rules.py renders the same prompts with the revised defaults
and `rules: preregistered` and requires them to be byte-identical.
"""

from __future__ import annotations

import copy
import json
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "fixtures" / "regression" / "prompts_preregistered.json"
CONDITIONS = ("stats_only", "fuzzy_grounded")


def _context(base: Path, config: dict):
    from urban_computing.evaluation.registry import Context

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


def prompts(config_overrides=None, renderer=None) -> dict:
    """{question key: {condition: prompt or "NoDataError: ..."}} on the fixture.

    `renderer(condition, config)` defaults to `runner._prompt_renderer`; the test passes one
    with `rules="preregistered"` after D-034."""
    from urban_computing.assistant.engine import NoDataError
    from urban_computing.evaluation import invariants
    from urban_computing.llm import runner

    config = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
    for section, values in (config_overrides or {}).items():
        config[section] = {**config[section], **values}
    renderer = renderer or runner._prompt_renderer
    out = {}
    with tempfile.TemporaryDirectory(prefix="uc-prompts-") as tmp:
        ctx = _context(Path(tmp) / "ctx", config)
        arrivals, connections, hub_ids = invariants._i4_tables(ctx)
        processed = Path(tmp) / "prompt_data"
        processed.mkdir()
        arrivals.to_parquet(processed / "arrivals.parquet")
        connections.to_parquet(processed / "connections.parquet")
        missing = {**config["evaluation"], "questions_file": str(Path(tmp) / "none.jsonl")}
        questions = invariants._i4_questions(connections, {**config, "evaluation": missing})
        for condition in CONDITIONS:
            cfg = copy.deepcopy(config)
            cfg["data"]["processed_dir"] = str(processed)
            cfg["connections"]["hub_stop_ids"] = hub_ids
            render = renderer(condition, cfg)
            for q in questions:
                key = f"{q.hub}|{q.arr_line}|{q.time_band}|{q.margin_min:g}"
                try:
                    text = render(q)
                except NoDataError as err:
                    text = f"NoDataError: {err}"
                out.setdefault(key, {})[condition] = text
    return out


def main() -> None:
    GOLDEN.parent.mkdir(parents=True, exist_ok=True)
    data = prompts()
    GOLDEN.write_text(json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                      encoding="utf-8")  # fmt: skip
    print(f"Wrote {GOLDEN}: {len(data)} questions x {len(CONDITIONS)} conditions")


if __name__ == "__main__":
    main()
