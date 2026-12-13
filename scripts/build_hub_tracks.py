"""Planned tracks of hub journeys (UC-086): data/processed/hub_tracks.parquet and
hub_tracks_log.json from the HRDF file GLEISE_LV95 and data/processed/hub_journeys.parquet.

    make data-hub-tracks                     # pinned zip in data/raw/hrdf (checksum checked)
    make data-hub-tracks HRDF_ZIP=/path.zip  # a manually copied zip (same SHA-256)

Needs hub_journeys.parquet (batch F1, `make data-transfer-times`) and the atlas export (batch
A1). Streams the 1.6 GB GLEISE_LV95 once: run it in a Slurm job on UBELIX
(slurm/hub_tracks.sbatch), not on the login node.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from urban_computing.data import download
from urban_computing.data.connections import _hub_ids
from urban_computing.data.tracks import write_hub_tracks
from urban_computing.data.transfer_times import hrdf_hub_numbers


def main() -> int:
    """Verify the HRDF zip, then write hub_tracks.parquet and its log."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/study.yaml"))
    parser.add_argument("--hrdf-zip", type=Path, help="manually copied HRDF zip")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args()
    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    data = config["data"]
    processed = Path(data["processed_dir"])
    try:
        zip_path = download.download_hrdf(args.data_dir / "raw", source=args.hrdf_zip)
        hub_ids = config["connections"].get("hub_stop_ids") or _hub_ids(
            Path(data["service_points_dir"]) / "actual-date-swiss-service-point.csv",
            config["connections"]["hubs"],
        )
        paths = write_hub_tracks(
            zip_path, processed / "hub_journeys.parquet", hrdf_hub_numbers(hub_ids), processed
        )
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    log = json.loads(paths["log"].read_text(encoding="utf-8"))
    print(f"Wrote {', '.join(str(p) for p in paths.values())}")
    print(f"rows: {log['rows']}; coverage: {json.dumps(log['coverage'], ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
