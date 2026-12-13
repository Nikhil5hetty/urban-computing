---
id: UC-101
title: "Exact trip on the 2027 timetable: list from HRDF 2027, history matched by train and planned times"
epic: prototype
milestone: M4
status: todo
owner: nikhil
estimate_h: 5
depends_on: [UC-099]
soft_depends_on: []
agent: none                    # one interactive session; paths cross both agent lanes (D-020)
touches: [config/app_data.yaml, src/urban_computing/data/planned_trips.py, scripts/build_planned_trips.py,
          Makefile, src/urban_computing/assistant/planner.py, app/trip_view.py, app/data.py,
          tests/test_planned_trips.py, tests/test_planner.py, docs/REALDATA_RUNS.md,
          docs/data.md, docs/methods.md, docs/USER_MANUAL.md, tickets/UC-101-timetable-2027.md]
realdata: true
---

## Goal
D-040 (3): searches from the timetable change (Sun 13 Dec 2026, TODO(verify)) list the trains
of the 2027 timetable; each is matched to the Sep–Dec 2026 history by train number and planned
hub times.

## Plan (approved 12 Dec 2026)
- HRDF 2027 zip pinned in `config/app_data.yaml` (TODO(verify) published file name).
- `data/planned_trips.py`, reusing `data/transfer_times.py` (`scan_fplan`, `parse_bitfeld`,
  `runs_on`, `parse_eckdaten`): all rail trips with stop times and bit fields →
  `data/processed/app/planned_2027.parquet` + `bitfields_2027.json`; transfer times 2027 via
  `build_transfer_times.py --hrdf-zip`.
- `planner.search`: travel date ≥ the 2027 start → candidates from the planned trips running
  that day (direct or one change at a hub; offered by the 2027 minimum); matched history =
  same feeder line + number + planned hub arrival and connecting line + number + planned hub
  departure; else no verdict "new in the 2027 timetable, no history yet".
- View: day note "Timetable 2027 for {date}; verdicts from Sep–Dec 2026 runs of the same
  trains"; unmatched card "No verdict · new timetable".
- Batch J3: `make app-timetable-2027`, realdata test on Tue 15 Dec 2026.

## Acceptance criteria
- [ ] FPLAN fixture (synthetic HRDF with a 2027-style period): planned trips and matching
- [ ] A 2027 date lists only 2027 trips; changed trains get the "new timetable" reason
- [ ] After J3: Bern Bümpliz Nord → Zürich HB on Tue 15 Dec 2026 shows 2027 trains, matched
      S52 / IR16 / IR35 keep their history
