---
id: UC-101
title: "Exact trip on the 2027 timetable: list from HRDF 2027, history matched by train and planned times"
epic: prototype
milestone: M4
status: done
owner: nikhil
estimate_h: 5
depends_on: [UC-099]
soft_depends_on: []
agent: none                    # one interactive session; paths cross both agent lanes (D-020)
touches: [src/urban_computing/data/planned_trips.py, src/urban_computing/data/download.py,
          src/urban_computing/assistant/planner.py, scripts/app_update.py, app/trip_view.py,
          app/main.py, app/data.py, tests/test_planned_trips.py, tests/test_app_update.py,
          docs/REALDATA_RUNS.md, tickets/UC-101-timetable-2027.md]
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

## Done (12 Dec 2026)
- "Timetable 2027 (HRDF) Format 5.4" is published (catalogue `timetable-54-2027-hrdf`; newest
  release 20261211, updated about twice a week; ECKDATEN 13.12.2026–11.12.2027, confirming the
  timetable change). Not pinned by hand: the updater takes the newest release and records its
  SHA-256 in data/app/MANIFEST.json and planned/meta.json (Nikhil: "pick the new timetable once
  it is published"; "set up a cron job to fetch this").
- `data/planned_trips.py`: rail trips (≥ 2 of the 1,613 history stations; line = *G category +
  *L line, e.g. IC1) with stop times and bit fields; 2027 release: 42,427 rail trips, 454,343
  stop rows, built in 14 s; official minimum at the hubs from UMSTEIGZ pairs, else UMSTEIGB
  (IC column when both product classes are 0/1, ZUGART), else the network default.
- `planner.search_planned`: travel dates the timetable covers list its connections (direct or
  one change at a hub, offered), each matched to the history by train numbers and planned
  change times; no match → "new in the 2027 timetable, no history yet". Times after midnight
  are left out (as in the replay). Real data, Tue 15 Dec 2026: Bern Bümpliz Nord → Zürich HB
  from 14:15, all 6 matched (S52 16251 → IR35 2375 safe); Zürich HB → Bern Bümpliz Nord from
  17:15, 5 matched + IR16 2182 → S52 16274 new.
- `scripts/app_update.py` (cron, nightly): newest timetable release (rebuild if newer) and new
  published days (one day at a time, appended, window moves), stamp file → the app clears its
  caches.

## Deviations
- No separate `make app-timetable-2027` / batch J3: the timetable is built by the updater on
  the laptop (download 383 MB, build 14 s); UBELIX is not needed for it.
- Planned tracks are not extended to new days.

## Acceptance criteria
- [x] FPLAN fixture: planned trips, operating days, minimum, itineraries, history match
- [x] A covered date lists the timetable's trips; unmatched get the "new timetable" reason
- [x] Real data on Tue 15 Dec 2026: the 2027 trains, matched S52 / IR16 / IR35 keep history
