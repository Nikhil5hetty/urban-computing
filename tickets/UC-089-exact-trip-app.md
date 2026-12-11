---
id: UC-089
title: "Exact trip: Streamlit view in the prototype (app only, D-035)"
epic: prototype
milestone: M4
status: done
owner: agent
estimate_h: 4
depends_on: [UC-085]               # hard: trip_contract models and stubs
soft_depends_on: [UC-086, UC-087, UC-088]  # tracks; finder / replay and verdict; mock them until merged
agent: claude
touches: [app/main.py, app/data.py, app/trip_view.py, tests/test_app_trip.py,
          docs/USER_MANUAL.md, tickets/UC-089-exact-trip-app.md]
realdata: true
---

## Goal
Add an "Exact trip" view to the Streamlit prototype: the passenger enters origin,
destination, change station (one of the three hubs, or none), weekday group, departure
window and optionally their own change time, picks one of the found train combinations and
sees the verdict, the "Why" sentences, the plan-B line, the planned tracks and a per-day
table. The existing views and their tests stay unchanged.

## Context
- docs/decisions.md D-035 (scope, cuts, "planned track" wording, app only).
- `assistant/itinerary.py` (UC-087), `assistant/trip_answer.py` (UC-088),
  `app/data.py` (loading, `app_config`), `data/track_schema.py` (UC-085).

## Acceptance criteria
- [x] The view is selectable in the app (`?view=trip` and the view selector) without
      changing the three existing views (tests/test_app_smoke.py green, unchanged)
- [x] Form: origin / destination (resolved by `find_stop`, a clear message on no or
      ambiguous match), change station (study hubs or "none"), weekday group, depart from /
      to, optional own change time; the itinerary picker lists every found combination with
      its planned times and flags not-offered ones ("below the official minimum of 6 min")
- [x] Answer card: decision badge, Why sentences with truth badge and evidence caption (as
      in the answer view), plan-B line, planned tracks worded "planned track", day table
      with status per day and a note on skipped days; footer with the data period
- [x] `app/data.py` loads `hrdf_hub_trips.parquet` and `hub_tracks.parquet` if present
      (None otherwise: the view then omits tracks and uses the arrivals-only not-planned
      rule, with a caption saying so); in `--sample` mode the view says when the synthetic
      fixture has no matching trip
- [x] AppTest smoke test on `tests/factories.exact_trip_scenario()` (AppData monkeypatched):
      the IC1 itinerary renders "Risky" with `my_change_min` 4 and the plan-B line; the
      IR16 itinerary renders the skipped-days note; with UC-087 / UC-088 not merged the
      test mocks them with `monkeypatch`
- [x] Real-data command for Nikhil: `uv run streamlit run app/main.py` and the example
      Bern Bümpliz Nord → Bern → Zürich HB, weekdays 07:00–08:00 (screenshot for the
      demo, not the paper)
- [x] docs/USER_MANUAL.md: one section "Exact trip" (what it answers, the cuts, planned
      tracks are planned)
- [x] `make check` green

## Notes
- Soft dependency by content: UC-086 (`hub_tracks.parquet`); add it to `soft_depends_on`
  once its ticket file is merged.
- The view needs the official transfer times (`t_pair`); without them it shows the
  existing `official_problem` warning and does not answer.
- Never claim the actual platform (Ist-Daten has no platform-level ids for trains, D-035).

## Real-data command (Nikhil)
Needs `data/processed/{arrivals,connections}.parquet`, `transfer_times.json`,
`hrdf_hub_trips.parquet`, `hub_journeys.parquet` (`make data-transfer-times`) and
`hub_tracks.parquet` (`make data-hub-tracks`), and UC-087 / UC-088 merged (before that the
view shows "not available yet"):

    uv run streamlit run app/main.py

then open (demo screenshot, not the paper)
`http://localhost:8501/?view=trip&from=Bern%20B%C3%BCmpliz%20Nord&to=Z%C3%BCrich%20HB&change=Bern&day=weekday&dep_from=07:00&dep_to=08:00`
(add `&my_change=4` for the passenger's own change time).

## Done (UC-089)
`app/trip_view.py` (view; pure helpers `itinerary_rows`, `offered_flag`, `explanation_blocks`,
`day_table`, …), `app/data.py` (`AppData.hub_trips` / `hub_tracks`, `load_trip_tables`,
`stop_names`), `app/main.py` (view "Exact trip"; the three existing views unchanged),
`tests/test_app_trip.py` (AppTest on `exact_trip_scenario()` with UC-087 / UC-088 replaced by
`monkeypatch` stand-ins), docs/USER_MANUAL.md §5.
