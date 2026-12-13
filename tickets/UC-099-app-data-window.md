---
id: UC-099
title: "App data window 14 Sep – 12 Dec 2026 (13 weeks) for the Exact trip"
epic: data
milestone: M4
status: todo
owner: nikhil
estimate_h: 3
depends_on: [UC-100]
soft_depends_on: []
agent: none                    # one interactive session; paths cross both agent lanes (D-020)
touches: [config/app_data.yaml, scripts/app_config.py, Makefile, app/data.py,
          src/urban_computing/assistant/planner.py, tests/test_app_data_window.py,
          docs/REALDATA_RUNS.md, docs/data.md, docs/USER_MANUAL.md,
          tickets/UC-099-app-data-window.md]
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

## Acceptance criteria
- [ ] Config merge and `--config` chain tested on the fixture
- [ ] App picks the app dir; texts name Sep–Dec 2026
- [ ] After J1: a Saturday search (Sat 19 Dec, Bern Bümpliz Nord → Zürich HB) gets verdicts;
      share of weekend patterns with a verdict reported
