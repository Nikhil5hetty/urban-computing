---
id: UC-087
title: "Exact trip: trip finder, per-day replay and plan B (app only, D-035)"
epic: assistant
milestone: M4
status: in-progress
owner: agent
estimate_h: 5
depends_on: [UC-085]   # hard: trip_contract models, itinerary stubs, factory scenario
soft_depends_on: [UC-086]  # hub tracks (data/track_schema.py, hub_tracks.parquet)
agent: claude
touches: [src/urban_computing/assistant/itinerary.py, tests/test_itinerary.py,
          docs/methods.md, tickets/UC-087-exact-trip-replay.md]
realdata: true
---

## Goal
Implement the stubs of `assistant/itinerary.py`: resolve stop names, find the concrete
train combinations of a `TripQuestion` in the October 2026 data, replay a chosen
`Itinerary` on every matching day (made / missed with plan B / not planned / timetable
changed), the plan-B train and the planned tracks at the hub. Signatures and models are
frozen by UC-085 (`tests/test_exact_trip_interfaces.py`).

## Context
- docs/decisions.md D-033 (official transfer times, T_pair, `offered`), D-035 (scope, cuts,
  skip rule, "planned track" wording).
- Inputs: `data/processed/arrivals.parquet` (every rail stop of every run, no departure
  rows), `connections.parquet` annotated by `assistant.transfer.with_official`,
  `hrdf_hub_trips.parquet`, `hub_tracks.parquet` (UC-086, `data/track_schema.py`).

## Acceptance criteria
All on `tests/factories.exact_trip_scenario()` with connections annotated by
`with_official(..., trip_transfer_times())` (Bern T_pair = 6), unless stated otherwise.
- [ ] `train_number("ch:1:sjyid:100015:16223-002") == "16223"`; ids of other shapes are
      returned stripped
- [ ] `find_stop`: exact, case/accent-insensitive and unique-prefix matches; ValueError for
      no match and for an ambiguous prefix (message lists the candidates)
- [ ] `find_itineraries(trip_question())` returns exactly three itineraries, sorted by
      origin departure then destination arrival: IC1 (key
      `S52#15201 07:20>07:29 | IC1#701 07:34>08:28`, planned_change_min 5, required_min 6,
      offered False, n_days 6), IR16 08:54 (offered True, n_days 5) and IR16 09:09 (the
      timetable-change day, n_days 1); the Saturday is excluded for `weekday`; a window
      07:30–08:00 returns none; ValueError if `connections` lacks `t_pair`
- [ ] Direct trip (`change_at=None`, origin Bern, destination Zürich HB): one-leg
      itineraries for IC1 and IR16; a trip whose origin is a train's first stop is not found
      (no arrival row there; documented cut)
- [ ] `replay` of the IC1 itinerary, official rule: 6 weekdays; every day missed (5 < 6)
      with plan B IR16 (`plan_b_source="connections"`, arrival_delay_min 26 on Mon 5 Oct,
      29 on the late-feeder day), `missed_no_plan_b` on TRIP_THU (IR16 not planned)
- [ ] `replay` of the IC1 itinerary with `my_change_min=4`: required_min 4 on every day;
      `made` on all days but the late-feeder day (`missed_plan_b`, slack −3, caught IR16)
- [ ] `replay` of the IR16 08:54 itinerary with `hub_trips`: TRIP_THU `not_planned`,
      TRIP_CHANGED `timetable_changed`, the others `made`; without `hub_trips` TRIP_THU is
      `missed_no_plan_b` with cancelled=True (test both)
- [ ] `no_data` when a needed actual time is missing (test with one actual_gap set to NaN)
- [ ] Plan-B search uses the same feeder's connection rows first; with the IR16 connection
      rows removed it is found in arrivals (`arrivals_fallback`)
- [ ] `plan_b` of the IC1 itinerary: IR16 #2001, wait_min 5, extra_min 26, planned_track
      "6" from the hub tracks, source "connections"; None for a direct trip
- [ ] `planned_tracks` of the IC1 itinerary: arrival "4", departure "7", varies True (IC1
      on track 8 on TRIP_FRI); None without matching rows
- [ ] Determinism: same input, same output (itinerary order, keys, day list)
- [ ] `@pytest.mark.realdata` test: the spike cases on the October data — S52 07:19 → IC1
      07:31 at Bern is found with offered False and required_min 6; IR16 2163 has days with
      status `timetable_changed` 12–18 Oct; IC81 at Bern from 19/20 Oct is `not_planned`
      with `hub_trips` (TODO(verify) the exact first day)
- [ ] docs/methods.md: a short "Exact trip (app only)" subsection with the replay rules
- [ ] `make check` green

## Notes
- Soft dependency by content: UC-086 writes `hub_tracks.parquet` against
  `data/track_schema.py: HUB_TRACKS`; code against the factory `trip_hub_tracks()` until it
  merges, then add UC-086 to `soft_depends_on`.
- The planned departure at the hub is the feeder's planned arrival + `planned_gap_min` (a
  train starting at the hub has no arrival row there). Leg 1's planned departure at the
  origin is its planned arrival there (no departure rows; D-035).
- Plan B and arrival delay: judged with the same required_min from the feeder's actual
  arrival; arrival delay is measured at the destination against the itinerary's planned
  arrival. Large recoveries before the destination are real (IR16 2163 on 12 Oct: +16 min
  at Baden, +1.3 min at Zürich HB, all REAL), so never extrapolate from the hub.
- A cancelled feeder → `missed_no_plan_b`, cancelled=True (no routing to an earlier or
  later feeder, D-035).
- Real-data command (Nikhil, batch to be added to docs/REALDATA_RUNS.md):
  `uv run pytest -m realdata tests/test_itinerary.py`
