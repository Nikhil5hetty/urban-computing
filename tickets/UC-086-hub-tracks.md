---
id: UC-086
title: "Planned tracks of hub journeys from HRDF GLEISE_LV95 (app \"Exact trip\", D-035)"
epic: data
milestone: M4
status: in-progress
owner: nikhil
estimate_h: 3
depends_on: []                 # uses only merged code (UC-076 HRDF readers, hub_journeys)
soft_depends_on: []
agent: none                    # one interactive session, decided by Nikhil on 11 Dec 2026
touches: [Makefile, docs/data.md, docs/REALDATA_RUNS.md, scripts/build_hub_tracks.py,
          slurm/hub_tracks.sbatch, src/urban_computing/data/tracks.py, tests/test_tracks.py,
          tickets/UC-086-hub-tracks.md]
realdata: true
---

## Goal
The app's "Exact trip" view (D-035, proposed) shows the planned track of a journey at a hub.
Build `data/processed/hub_tracks.parquet`: the planned track of every matched hub journey
(`hub_journeys.parquet`, UC-076) on every study day at Zürich HB (8503000), Bern (8507000)
and Olten (8500218), read from the HRDF file `GLEISE_LV95` of the pinned 2026 release and
resolved per operating day with BITFELD. Decided by Nikhil on 11 Dec 2026; app-only, no
hypothesis or paper number reads it.

Output schema (another agent codes against it): hub str (config name), operating_day date,
journey_id str, trip_no str, admin str, hrdf_time str|None ("HHMM"), track str, sectors
str|None, platform_sloid str|None, lv95_e float|None, lv95_n float|None; one row per (hub,
operating_day, journey_id, hrdf_time). Plus `hub_tracks_log.json`.

The GLEISE layout was inferred from the file (11 Dec 2026); its field meanings are
`TODO(verify)` against HAFAS Rohdatenformat 5.40.41 / SKI V 2.0.7 (docs/data.md §8).

## Acceptance criteria
- [ ] `data/tracks.py` streams GLEISE once and keeps only the hub stops' lines; reads track,
      sectors, platform SLOID and LV95 per (stop, reference); checks the inferred columns
      (`LayoutError`) (tests).
- [ ] Day resolution with BITFELD (blank bit field = every day), rows with and without the
      time column, journeys without a row on a day, unmatched journeys, references without a
      definition and ambiguous rows are handled and counted (tests).
- [ ] The parquet has exactly the schema above, unique keys, deterministic bytes; the log has
      rows, the per-hub share of matched journeys with a track, rows without definition and
      library versions (test).
- [ ] `make data-hub-tracks` / `slurm/hub_tracks.sbatch` (batch H1 in docs/REALDATA_RUNS.md);
      the real run reproduces the Bern checks of 6 Oct 2026: S52 (016223 / 000033) track 13,
      sectors D-F; IC1 (000707 / 000011) track 8; IC81 (000809 / 000011) 0756 and 0802 track 2;
      IC81 without a track from 20 Oct.
- [ ] docs/data.md §8 documents source, inferred layout and the TODO(verify) items.
- [ ] `make check` green.
