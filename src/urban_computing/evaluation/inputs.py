"""Shared inputs of the evaluation: the study tables and the change inputs.

- `study_tables(ctx)`: (arrivals, connections, hub stop ids); built from the synthetic
  fixture in sample mode, read from `data/processed` in a real run.
- `change_inputs(ctx)`: connections annotated with the official minimum transfer time
  T_pair of each pair and whether the timetable offers the change (HRDF, D-033).
- `real_context(config_path)`: the runner's Context for a real-data run.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml

from urban_computing.data.ingest import ingest_all
from urban_computing.evaluation.registry import Context

VOCAB_PATH = "config/vocabulary.yaml"

# Hub identifiers documented in docs/data.md; used only to build the synthetic fixture's
# atlas in sample mode. Real runs resolve ids from the atlas export.
SAMPLE_HUB_IDS = {
    "Zürich HB": ("8503000", "ch:1:sloid:3000", "ZH"),
    "Bern": ("8507000", "ch:1:sloid:7000", "BE"),
    "Olten": ("8500218", "ch:1:sloid:218", "SO"),
}


def study_tables(ctx: Context):
    """(arrivals, connections, hub_stop_ids), cached in `ctx.cache`.

    Sample mode ingests the fixture and builds both tables into the context's temporary
    paths; a real run reads `ctx.paths["arrivals"]` and `ctx.paths["connections"]`."""
    from urban_computing.data.arrivals import build_arrivals_file
    from urban_computing.data.connections import _hub_ids, build_connections_file

    if "study_tables" in ctx.cache:
        return ctx.cache["study_tables"]
    interim, processed = Path(ctx.paths["interim_dir"]), Path(ctx.paths["processed_dir"])
    arr_path, con_path = Path(ctx.paths["arrivals"]), Path(ctx.paths["connections"])
    if ctx.sample:
        if not any((interim / "ist").glob("*.parquet")):
            ingest_all(Path(ctx.paths["raw_dir"]), interim / "ist")
        atlas = processed / "sample_atlas.csv"
        atlas.write_text(
            "designationOfficial;isoCountryCode;number;sloid;cantonAbbreviation\n"
            + "".join(f"{h};CH;{n};{s};{c}\n" for h, (n, s, c) in SAMPLE_HUB_IDS.items()),
            encoding="utf-8",
        )
        config_path = processed / "sample_study.yaml"
        config_path.write_text(yaml.safe_dump(ctx.config, allow_unicode=True), encoding="utf-8")
        build_arrivals_file(interim, atlas, config_path, arr_path)
        build_connections_file(interim, atlas, config_path, con_path)
    else:
        atlas = Path(ctx.paths["service_points_dir"]) / "actual-date-swiss-service-point.csv"
    hub_ids = _hub_ids(atlas, ctx.config["connections"]["hubs"]) if atlas.exists() else None
    tables = (pd.read_parquet(arr_path), pd.read_parquet(con_path), hub_ids)
    ctx.cache["study_tables"] = tables
    return tables


def change_inputs(ctx: Context):
    """(arrivals, annotated connections, config), cached.

    The connections carry `t_pair` (official minimum transfer time of the pair, minutes) and
    `offered` (the timetable offers the change). Sample mode builds a synthetic HRDF release;
    a real run reads `transfer_times.json` and `hub_journeys.parquet` from `make
    data-transfer-times`. Raises FileNotFoundError if those are missing."""
    from urban_computing.assistant.transfer import with_official
    from urban_computing.data import transfer_times as hrdf

    if "change_inputs" in ctx.cache:
        return ctx.cache["change_inputs"]
    arrivals, connections, hub_ids = study_tables(ctx)
    processed = Path(ctx.paths["processed_dir"])
    if ctx.sample:
        hub_ids = hub_ids or {h: [n, s] for h, (n, s, _) in SAMPLE_HUB_IDS.items()}
        zip_path = hrdf.synthetic_hrdf(processed / "official" / "synthetic_hrdf.zip")
        source = {"file": zip_path.name, "release": "synthetic", "url": None, "sha256": None}
        paths = hrdf.write_outputs(
            zip_path, Path(ctx.paths["interim_dir"]), hub_ids, ctx.config,
            processed / "official", source,
        )  # fmt: skip
    else:
        paths = {
            "transfer_times": processed / "transfer_times.json",
            "hub_journeys": processed / "hub_journeys.parquet",
        }
        missing = [str(p) for p in paths.values() if not p.exists()]
        if missing:
            raise FileNotFoundError(
                f"SRQ2 needs {', '.join(missing)}. Build them with `make data-transfer-times`."
            )
    transfer_times = hrdf.load_transfer_times(paths["transfer_times"])
    journeys = pd.read_parquet(paths["hub_journeys"])
    settings = {**ctx.config["connections"]}
    if hub_ids and not settings.get("hub_stop_ids"):
        settings["hub_stop_ids"] = hub_ids
    base = {
        **ctx.config,
        "connections": settings,
        "paths": {**ctx.config.get("paths", {}),
                  "vocabulary": str(ctx.paths.get("vocabulary", VOCAB_PATH))},
    }  # fmt: skip
    annotated, config = with_official(connections, base, transfer_times, journeys)
    ctx.cache["change_inputs"] = (arrivals, annotated, config)
    return ctx.cache["change_inputs"]


def real_context(config_path: Path) -> Context:
    """Context for a real-data run, with the paths `evaluation.run` uses (not sample)."""
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    data = config["data"]
    processed = Path(data["processed_dir"])
    paths = {
        "raw_dir": data["raw_dir"],
        "service_points_dir": data["service_points_dir"],
        "interim_dir": data["interim_dir"],
        "processed_dir": str(processed),
        "arrivals": str(processed / "arrivals.parquet"),
        "connections": str(processed / "connections.parquet"),
        "vocabulary": VOCAB_PATH,
        "results_dir": "results",
    }
    return Context(config=config, sample=False, paths=paths, seed=config["study"]["seed"])

