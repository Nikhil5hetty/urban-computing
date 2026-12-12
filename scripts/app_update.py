#!/usr/bin/env python3
"""Nightly update of the Exact trip's data (UC-101, D-040): new days and new timetables.

    uv run python scripts/app_update.py            # what cron runs (see docs/REALDATA_RUNS.md)
    uv run python scripts/app_update.py --dry-run  # only report what would change

1. Timetable: the newest release of the timetable datasets (`timetable-54-<year>-hrdf`, this
   year and next) in the opendata.swiss catalogue; if it is newer than the built one, it is
   downloaded into data/app/raw/hrdf/ (manifest) and data/app/processed/planned/ is rebuilt.
2. History: every day after the window's end that has a published daily Ist-Daten file is
   added on its own (download, ingest, arrivals, connections, HRDF hub trips and journey
   matches of that day, with the study's own functions in a temporary directory) and appended
   to data/app/processed/; days older than the window (13 weeks) are dropped from the tables;
   data/app/study.yaml moves to the new window. Needs the first full build (`make app-data`,
   batch J1) and its station atlas in data/app/raw/service-points/.
3. Writes data/app/updated_at, so a running app clears its caches (app/data.py), and appends
   one JSON line per run to data/app/update_log.jsonl.

Raw files are only added (rule 1). Planned tracks are not extended to new days (the most
frequent track of the window is still shown).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
APP = Path("data") / "app"
CONFIG = APP / "study.yaml"
PROCESSED = APP / "processed"
PLANNED = PROCESSED / "planned"
ATLAS_NAME = "actual-date-swiss-service-point.csv"
TABLES = ("arrivals.parquet", "connections.parquet", "hrdf_hub_trips.parquet",
          "hub_journeys.parquet")  # fmt: skip
TIMETABLE_PATTERN = r"OeV_Sammlung_CH_HRDF_5_40_41_(\d{4})_\d{8}_\d{6}\.zip$"


# ---------------------------------------------------------------------------- pure helpers


def days_to_add(window_end: date, published: list[date]) -> list[date]:
    """Published days after the window's end, in order."""
    return sorted(d for d in published if d > window_end)


def merge_day(old: pd.DataFrame | None, new: pd.DataFrame, first_day: date) -> pd.DataFrame:
    """Old rows + the new day's rows, without days before `first_day` (operating_day)."""
    frame = new if old is None or old.empty else pd.concat([old, new], ignore_index=True)
    days = pd.to_datetime(frame["operating_day"]).dt.date
    return frame.loc[days >= first_day].reset_index(drop=True)


def newer_release(built: str | None, candidate: str) -> bool:
    """True if the catalogue's release file name sorts after the built one."""
    return built is None or candidate > built


# ---------------------------------------------------------------------------- steps


def _newest_timetable() -> dict | None:
    """Newest HRDF release among this year's and next year's timetable datasets."""
    from urban_computing.data import download

    best = None
    year = date.today().year
    for y in (year, year + 1):
        try:
            rel = download.newest_release(f"timetable-54-{y}-hrdf", TIMETABLE_PATTERN)
        except OSError:
            continue
        if best is None or rel["name"] > best["name"]:
            best = rel
    return best


def update_timetable(dry_run: bool) -> dict:
    from urban_computing.data import download, planned_trips

    built = planned_trips.Timetable.load(PLANNED)
    current = built.meta["release"] if built else None
    rel = _newest_timetable()
    if rel is None or not newer_release(current, rel["name"]):
        return {"timetable": current, "changed": False}
    if dry_run:
        return {"timetable": current, "would_build": rel["name"]}
    zip_path = download.download_release(APP / "raw", rel)
    download.write_manifest([zip_path], APP / "MANIFEST.json")
    source = PROCESSED / "arrivals.parquet"  # the app window, else the study's October data
    if not source.exists():
        source = Path("data") / "processed" / "arrivals.parquet"
    arrivals = pd.read_parquet(source, columns=["stop_id", "stop_name"])
    pairs = arrivals.drop_duplicates()
    config = yaml.safe_load((CONFIG if CONFIG.exists() else ROOT / "config" / "study.yaml")
                            .read_text(encoding="utf-8"))  # fmt: skip
    hubs = {h: str(pairs.loc[pairs["stop_name"] == h, "stop_id"].iloc[0])
            for h in config["connections"]["hubs"]}  # fmt: skip
    with TemporaryDirectory(dir=PROCESSED) as tmp:
        planned_trips.build(zip_path, set(pairs["stop_id"].astype(str)), hubs, Path(tmp) / "p")
        if PLANNED.exists():
            for f in PLANNED.iterdir():
                f.unlink()
            PLANNED.rmdir()
        (Path(tmp) / "p").replace(PLANNED)
    return {"timetable": rel["name"], "changed": True}


def _zip_for(day: date) -> Path | None:
    """The HRDF release whose period covers `day` (newest first), or None."""
    from urban_computing.data.transfer_times import _member_lines, parse_eckdaten

    for path in sorted((APP / "raw" / "hrdf").glob("*.zip"), reverse=True) + sorted(
        (Path("data") / "raw" / "hrdf").glob("*.zip"), reverse=True
    ):
        eck = parse_eckdaten(_member_lines(path, "ECKDATEN"))
        if date.fromisoformat(eck["start"]) <= day <= date.fromisoformat(eck["end"]):
            return path
    return None


def add_day(day: date, config: dict) -> dict:
    """Build one day's tables in a temporary directory and return them (see docstring)."""
    from urban_computing.data import download, transfer_times
    from urban_computing.data.arrivals import build_arrivals_file
    from urban_computing.data.connections import _hub_ids, build_connections_file
    from urban_computing.data.ingest import ingest_day

    atlas = APP / "raw" / "service-points" / ATLAS_NAME
    if not atlas.exists():
        raise FileNotFoundError(f"{atlas} missing: run the first full build (make app-data)")
    files = download.download_ist_daten(day, day, APP / "raw")
    download.write_manifest(files, APP / "MANIFEST.json")
    with TemporaryDirectory(dir=APP) as tmp:
        base = Path(tmp)
        day_config = {**config, "data": {**config["data"], "period": {"start": day, "end": day},
                                         "interim_dir": str(base / "interim"),
                                         "processed_dir": str(base / "out")}}  # fmt: skip
        cfg_path = base / "day.yaml"
        cfg_path.write_text(yaml.safe_dump(day_config, allow_unicode=True), encoding="utf-8")
        ingest_day(files[0], base / "interim" / "ist")
        out = {
            "arrivals.parquet": build_arrivals_file(base / "interim", atlas, cfg_path,
                                                    base / "out" / "arrivals.parquet"),
            "connections.parquet": build_connections_file(base / "interim", atlas, cfg_path,
                                                          base / "out" / "connections.parquet"),
        }  # fmt: skip
        zip_path = _zip_for(day)
        if zip_path is not None:
            hub_ids = _hub_ids(atlas, config["connections"]["hubs"])
            source = {"file": zip_path.name, "release": None, "url": None, "sha256": None}
            paths = transfer_times.write_outputs(zip_path, base / "interim", hub_ids, day_config,
                                                 base / "out" / "official", source)  # fmt: skip
            out["hrdf_hub_trips.parquet"] = paths["hub_trips"]
            out["hub_journeys.parquet"] = paths["hub_journeys"]
        return {name: pd.read_parquet(path) for name, path in out.items()}


def update_days(dry_run: bool) -> dict:
    from urban_computing.data import app_window, download

    if not CONFIG.exists() or not (PROCESSED / "arrivals.parquet").exists():
        return {"days": [], "note": "no app data yet: run make app-data (batch J1) first"}
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    end = config["exact_trip"]["window"]["end"]
    end = end if isinstance(end, date) else date.fromisoformat(str(end))
    listed = download.daily_files(download.catalogue_resources(download.IST_DATASET))
    published = [date.fromisoformat(d) for d in listed]
    todo = days_to_add(end, published)
    if dry_run or not todo:
        return {"days": [d.isoformat() for d in todo], "dry_run": dry_run}
    weeks = int(config.get("app_window", {}).get("weeks", 13))
    for day in todo:
        new = add_day(day, config)
        first_day = app_window.window(day, weeks)[0]
        for name in TABLES:
            if name not in new:
                continue
            path = PROCESSED / name
            old = pd.read_parquet(path) if path.exists() else None
            merged = merge_day(old, new[name], first_day)
            staged = path.with_suffix(".parquet.tmp")
            merged.to_parquet(staged, index=False)
            staged.replace(path)
        app_window.write(ROOT / "config" / "study.yaml", ROOT / "config" / "app_data.yaml", day,
                         CONFIG)  # fmt: skip
        config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    return {"days": [d.isoformat() for d in todo]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--skip-days", action="store_true", help="only the timetable")
    args = ap.parse_args()
    report: dict = {"at": datetime.now(UTC).isoformat(timespec="seconds")}
    status = 0
    for name, step in (("timetable", update_timetable), ("history", update_days)):
        if name == "history" and args.skip_days:
            continue
        try:
            report[name] = step(args.dry_run)
        except Exception as error:  # noqa: BLE001 - one failing step must not stop the other
            report[name] = {"error": f"{type(error).__name__}: {error}"}
            status = 1
    changed = report.get("timetable", {}).get("changed") or report.get("history", {}).get("days")
    if changed and not args.dry_run:
        (APP / "updated_at").write_text(report["at"] + "\n", encoding="utf-8")
    APP.mkdir(parents=True, exist_ok=True)
    with (APP / "update_log.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(report, default=str) + "\n")
    print(json.dumps(report, indent=1, default=str))
    return status


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    raise SystemExit(main())
