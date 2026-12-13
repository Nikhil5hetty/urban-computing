---
id: UC-099
title: "App data window 14 Sep – 12 Dec 2026 (13 weeks) for the Exact trip"
epic: data
milestone: M4
status: done
owner: nikhil
estimate_h: 3
depends_on: [UC-100]
soft_depends_on: []
agent: none                    # one interactive session; paths cross both agent lanes (D-020)
touches: [config/app_data.yaml, src/urban_computing/data/app_window.py, scripts/app_config.py,
          scripts/app_smoke.py, src/urban_computing/data/download.py, scripts/download_data.py,
          src/urban_computing/data/ingest.py, scripts/ingest.py,
          src/urban_computing/data/arrivals.py, scripts/build_arrivals.py, Makefile,
          slurm/app_data.sbatch, app/data.py, tests/test_app_data_window.py,
          tests/test_parallel_build.py, docs/REALDATA_RUNS.md, tickets/UC-099-app-data-window.md]
realdata: true
---

## Goal
D-040 (1): the Exact trip uses its own 13-week history so weekends get verdicts; the study
stays on October (D-005).

## Plan (approved 12 Dec 2026)
- `config/app_data.yaml` (overrides): `data.period` 2026-09-14..2026-12-12, `raw_dir:
  data/raw/ist-daten-app`, `interim_dir: data/interim/app`, `processed_dir:
  data/processed/app`, `exact_trip.window`; own manifest `data/MANIFEST.app.json` (the
  study's I3 check of the October files stays unchanged; raw read-only).
- `scripts/app_config.py`: merges study.yaml + app_data.yaml into `data/interim/app/study.yaml`;
  `make app-data` runs download (`--period 2026-09-14:2026-12-12`), verify, ingest, arrivals,
  connections, transfer-times (HRDF 2026), hub-tracks with `--config` that file.
  TODO(verify): December days only as daily files.
- `app/data.py` loads `data/processed/app/` if present (env `UC_APP_DATA_DIR`), else
  `data/processed/`; footer and day note name the window.
- Batch J in docs/REALDATA_RUNS.md: J1 `make app-data` (Slurm, ~3x October), J2 realdata tests
  against the app dir, copy to the laptop.

## Deviations from the plan (12 Dec 2026)
- One root `data/app/` (raw, MANIFEST.json, interim, processed) instead of
  `data/raw/ist-daten-app` + `data/processed/app`: the downloader's manifest lives beside its
  raw dir, so the app's manifest is separate without new code.
- The window is 13 weeks ending on the newest published day (12 Sep – 11 Dec on 12 Dec; the
  daily file of 12 Dec appears on 13 Dec), not a fixed 14 Sep – 12 Dec, so the nightly update
  can move it forward.
- December has no monthly archive yet: such months come from the catalogue's daily files
  (ckan.opendata.swiss API; the portal API answers 403).
- Speed for UBELIX (Nikhil: "make the most of parallelism"): download months in parallel
  threads, ingest and arrivals one day per process, all tested equal to one worker.

## Acceptance criteria
- [x] Config merge (`data/app/study.yaml`), `--config` chain in `make app-data`, tested
- [x] App loads the window when built (`app_config_path`), else the October data
- [x] Months without an archive from the daily files; manifest URL per daily file (test)
- [x] Parallel ingest / arrivals equal to one worker (test)
- [ ] After J1 (UBELIX): `scripts/app_smoke.py` shows Saturday verdicts
