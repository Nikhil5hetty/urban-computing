"""Official transfer times (UC-076, D-033): fetch the pinned HRDF zip and build
data/processed/transfer_times.json, hrdf_hub_trips.parquet and hub_journeys.parquet.

    make data-transfer-times                     # download (pinned URL + SHA-256)
    make data-transfer-times HRDF_ZIP=/path.zip  # a manually copied zip (same SHA-256)

Needs data/interim/ist (batch A3) and the atlas export (batch A1). Streams the 3.7 GB FPLAN
once (minutes of CPU): run it in a Slurm job on UBELIX, not on the login node.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from urban_computing.data import download
from urban_computing.data.connections import _hub_ids
from urban_computing.data.transfer_times import write_outputs


def main() -> int:
    """Download or verify the HRDF zip, then write the transfer-time outputs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/study.yaml"))
    parser.add_argument("--hrdf-zip", type=Path, help="manually copied HRDF zip")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args()
    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    data = config["data"]
    raw_dir = args.data_dir / "raw"
    try:
        zip_path = download.download_hrdf(raw_dir, source=args.hrdf_zip)
        download.write_manifest([zip_path], args.data_dir / "MANIFEST.json")
        hub_ids = config["connections"].get("hub_stop_ids") or _hub_ids(
            Path(data["service_points_dir"]) / "actual-date-swiss-service-point.csv",
            config["connections"]["hubs"],
        )
        source = {
            "file": download.HRDF_NAME,
            "release": download.HRDF_RELEASE,
            "url": download.HRDF_URL,
            "sha256": download.HRDF_SHA256,
        }
        paths = write_outputs(
            zip_path,
            Path(data["interim_dir"]),
            hub_ids,
            config,
            Path(data["processed_dir"]),
            source,
        )
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    report = json.loads(paths["log"].read_text(encoding="utf-8"))["match"]
    print(f"Wrote {', '.join(str(p) for p in paths.values())}")
    print(f"SJYID match, hub arrivals: {report['arrivals']} -> {report['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
