---
id: UC-085
title: "Exact trip: interfaces, factory scenario and follow-up tickets (app only, D-035)"
epic: assistant
milestone: M4
status: done
owner: agent
estimate_h: 2
depends_on: []
soft_depends_on: []
agent: claude
touches: [src/urban_computing/assistant/trip_contract.py,
          src/urban_computing/assistant/itinerary.py,
          src/urban_computing/assistant/trip_answer.py,
          src/urban_computing/data/track_schema.py, tests/factories.py,
          tests/test_exact_trip_interfaces.py, docs/decisions.md,
          tickets/UC-085-exact-trip-interfaces.md, tickets/UC-087-exact-trip-replay.md,
          tickets/UC-088-exact-trip-answer.md, tickets/UC-089-exact-trip-app.md]
realdata: false
---

## Goal
Freeze the interfaces of the app-only "Exact trip" feature (Nikhil, 11 Dec 2026; D-035,
`proposed`) so that UC-086 (planned hub tracks, another agent), UC-087 (finder, replay,
plan B), UC-088 (verdict and "Why") and UC-089 (Streamlit view) can be built in parallel.
A passenger asks about one exact trip with at most one change at a study hub, e.g. Bern
Bümpliz Nord → (S52) Bern → (IC1) Zürich HB, weekdays, leaving 07:00–08:00. Not part of
the paper, the hypotheses or results/.

## Acceptance criteria
- [x] New pydantic models, fully defined, in `assistant/trip_contract.py`: `TripQuestion`
      (incl. `my_change_min`, None = official T_pair), `Leg`, `Itinerary` (deterministic
      `key` from lines, train numbers and planned times; `offered`, `required_min`,
      `planned_change_min`), `DayReplay` (`status` Literal made / missed_plan_b /
      missed_no_plan_b / not_planned / timetable_changed / no_data, `plan_b_source`),
      `PlanB`, `TrackInfo`, `TripAnswer` reusing `contract.Explanation` / `Provenance`;
      the frozen `Question` / `Answer` contract is unchanged (tests/test_interfaces.py green)
- [x] Stubs with type hints and docstrings (inputs, outputs, units): `assistant/itinerary.py`
      (UC-087) and `assistant/trip_answer.py` (UC-088), each body raising
      `NotImplementedError("UC-0xx")` of its owner
- [x] `HUB_TRACKS` schema (+ nullable set, row key) in the new `data/track_schema.py`;
      `data/schemas.py` untouched
- [x] `tests/factories.py` gains the exact-trip scenario (functions only, existing ones
      unchanged): S52 via a small stop to Bern, IC1 (planned gap 5, not offered under Bern's
      6 min) and IR16 (10) to Zürich HB over 7 days, with a late-feeder day, a day the IR16
      is not planned (cancelled in Ist-Daten, absent from HRDF), a Saturday, and a day with
      an IR16 timetable change; plus HRDF hub trips, hub tracks and transfer times
- [x] `tests/test_exact_trip_interfaces.py` guards signatures, model fields, validators, the
      schema, the stubs' ticket ids and the scenario's shape
- [x] D-035 (`proposed`) in docs/decisions.md; tickets UC-087, UC-088, UC-089 written
- [x] `python3 scripts/tickets.py validate` and `UV_OFFLINE=1 make check` green

## Notes
- UC-086 (hub tracks producer, written by another agent) is a soft dependency of UC-087 and
  UC-089 by content. It is named in their Notes instead of `soft_depends_on`, because
  `scripts/tickets.py validate` rejects unknown ticket ids and UC-086's file is not in this
  branch; add it to `soft_depends_on` once UC-086 is merged.
- Spike on real October data (main session, 11 Dec 2026) folded in: train numbers are not
  stable across days (11–24 % of hub train numbers have other planned times on some days,
  e.g. IR16 2163 at Zürich HB 08:54 on 21 days, 09:09/09:10 on 12–18 Oct), hence the
  itinerary `key` and the `timetable_changed` status; S52 07:19 → IC1 07:31 at Bern has a
  5-min planned gap below T_pair 6 min (not offered), hence `offered` and `my_change_min`.
- `no_data` is an addition to the five statuses of the spike note: a planned day whose
  needed actual time is missing (non-REAL, DST window) must not count as made or missed.
- TODO(verify): the HRDF trip number (`hrdf_hub_trips.trip_no`) equals the train number in
  the SJYID for every operator; UC-087 should join on `sjyid` = `journey_id` first.
