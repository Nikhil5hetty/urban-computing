"""Build the study question set from the processed arrivals and connections.

    make questions             # eval/questions.jsonl, fixed 2-minute rule (UC-033)
    make questions-official    # eval/questions_official.jsonl, official rule (UC-076, D-033)

`--official` needs data/processed/transfer_times.json and hub_journeys.parquet
(`make data-transfer-times`); same sampling procedure and seed, segments of offered pairs,
margins = T_cell + buffer (`connections.official_buffers_minutes`).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
import yaml

from urban_computing.assistant.crisp import hub_stop_keys
from urban_computing.assistant.transfer import with_official
from urban_computing.data import connections as connection_data
from urban_computing.data.transfer_times import load_transfer_times
from urban_computing.evaluation.questions import _question_set, write_questions


def main() -> None:
    """Read the study configuration and write the JSONL set and adjacent JSON manifest."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/study.yaml"))
    parser.add_argument("--output", type=Path, default=Path("eval/questions.jsonl"))
    parser.add_argument("--official", action="store_true", help="official transfer rule (D-033)")
    args = parser.parse_args()

    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    settings = config["connections"]
    data = config["data"]
    processed = Path(data["processed_dir"])
    atlas = Path(data["service_points_dir"]) / "actual-date-swiss-service-point.csv"
    try:
        pairs = pd.read_parquet(processed / "connections.parquet")
        arrivals = pd.read_parquet(processed / "arrivals.parquet")
        if not settings.get("hub_stop_ids"):
            settings["hub_stop_ids"] = connection_data._hub_ids(atlas, settings["hubs"])
        for hub in settings["hubs"]:
            if not hub_stop_keys(hub, config):
                raise ValueError(f"No resolved stop identifiers for {hub}")
        rule = "fixed"
        if args.official:
            rule = "official"
            transfer_times = load_transfer_times(processed / "transfer_times.json")
            journeys = pd.read_parquet(processed / "hub_journeys.parquet")
            pairs, config = with_official(pairs, config, transfer_times, journeys)
        questions, manifest = _question_set(
            pairs, config, config["study"]["seed"], arrivals=arrivals, rule=rule
        )
    except (FileNotFoundError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")

    write_questions(questions, args.output)
    manifest_path = args.output.with_name(f"{args.output.stem}_manifest.json")
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Wrote {len(questions)} questions to {args.output} and {manifest_path}")


if __name__ == "__main__":
    main()
