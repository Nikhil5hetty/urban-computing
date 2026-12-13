---
id: UC-096
title: "Exact trip: From / To suggest stations while typing"
epic: prototype
milestone: M4
status: done
owner: agent
estimate_h: 1
depends_on: [UC-091]          # hard: journey-planner search card
soft_depends_on: []
agent: claude
touches: [app/trip_view.py, tests/test_app_trip.py, docs/USER_MANUAL.md,
          tickets/UC-096-stop-suggestions.md]
realdata: false
---

## Goal
Requested by Nikhil (12 Dec 2026): "I am not able to see the drop down for source and
destination in the app; it should suggest after I type." From / To were plain text inputs.

## Acceptance criteria
- [x] From / To are type-to-filter dropdowns over every station in ARRIVALS (1,613 rail
      stations in the October 2026 data), empty by default, with a placeholder
- [x] Typing without accents finds stations with accents: labels carry the plain spelling
      ("Zürich HB (Zurich HB)"); the value stays the station name
- [x] A name outside the list can still be typed and confirmed (accept_new_options); it is
      resolved to the station it names (`itinerary.find_stop`), else kept, and the search
      says why it does not match; links with "Bumpliz Nord" open on "Bern Bümpliz Nord"
- [x] Swap and Search work with the dropdowns; no horizontal scroll at 390 px
- [x] Tests: tests/test_app_trip.py; `make check` green; browser check (headless Chrome:
      "bumpliz" -> both Bümpliz stations, "zurich hb" -> Zürich HB first, "geneve" ->
      Genève, "olten" -> Olten)

## Note
AppTest cannot hold a selectbox value outside its options, so the free-text path is
checked in the browser and by `stop_value` unit tests.
