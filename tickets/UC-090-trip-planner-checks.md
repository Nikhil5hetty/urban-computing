---
id: UC-090
title: "Exact trip as a journey planner: search, change verdict, late-feeder evidence (backend, D-036)"
epic: assistant
milestone: M4
status: done
owner: agent
estimate_h: 4
depends_on: [UC-087, UC-088]   # hard: finder / replay / plan B, trip answer
soft_depends_on: [UC-086]      # planned tracks
agent: claude
touches: [src/urban_computing/assistant/planner.py, src/urban_computing/assistant/trip_answer.py,
          tests/test_planner.py, tests/test_trip_answer.py, tests/planner_samples.py,
          docs/methods.md, tickets/UC-090-trip-planner-checks.md]
realdata: true
---

## Goal
Implement the stubs of `src/urban_computing/assistant/planner.py` (D-036): a journey-planner
search over offered connections (direct or one change at a study hub, change station found
by the app), a per-connection check whose verdict is about the CHANGE, no verdict below
`exact_trip.min_days`, and the evidence shown next to the verdict (feeder delays at the hub,
late-feeder what-if, plan B, destination arrival). Produce the two view models exactly in
the documented shapes (samples: tests/planner_samples.py).

## Acceptance criteria
- [x] `day_type_of`: Mon–Fri → "weekday", Sat/Sun → "weekend"
- [x] `search`: direct + via every study hub that is not origin/destination, built on
      `itinerary.find_itineraries` / `replay` / `plan_b` / `planned_tracks` (no copy of their
      logic); only offered itineraries; departing at or after `depart_after`; sorted by
      departure then arrival; at most `max_results`; unknown stop → ValueError from find_stop
- [x] Change pattern: itineraries with the same feeder train + planned hub arrival and the
      same connecting train + planned hub departure are ONE connection; the shown variant is
      the one with most days; `change_days / change_made / change_missed / p_miss` use the
      counted days of all variants
- [x] Verdict: `exact_trip.verdict: change` → `engine.decide(p_miss)`; `arrival` →
      the UC-088 rule; fewer than `exact_trip.min_days` counted change days → verdict None and
      `no_verdict_reason` ("only 3 Saturdays of history (minimum 10)" style; say "weekend days"
      if Saturday and Sunday mixed); direct trip: p_miss = share of cancelled days
- [x] `trip_answer` supports the change verdict (read from config) and `verify_trip_answer`
      stays exact for both rules; UC-088 tests still pass for `verdict: arrival`
- [x] FeederEvidence: buckets ≤ 2 min, 2..spare, > spare (spare = planned change − official
      minimum); `late_days_made` lists feeder-later-than-spare days on which the change was
      still made, with both delays
- [x] What-if: rows for feeder delays 0, spare, spare+1, spare+2, spare+4, spare+6 (deduplicated,
      ≥ 0, rounded to whole minutes, label "up to N min late" for the first row whose count
      equals all days), made iff planned change + departure delay − feeder delay ≥ official
      minimum, over the counted change days with a known departure delay
- [x] `list_view_model` / `detail_view_model` keys exactly as documented; faithfulness test:
      every number shown is a field of the ConnectionCheck / its answer
- [x] Real data (realdata test or command in the PR): Bern Bümpliz Nord (typed "Bumpliz Nord")
      → Zürich HB, Fri 11 Dec 2026, from 07:15 lists S52→IR16 (08:54, safe, 20 of 20),
      S52→IR35 (09:06, safe, 20 of 20), S5→IC81 (08:58, at risk, missed 1 of 12) and NOT
      S52→IC1; the S52→IR16 detail reproduces the board (feeder 18/1/1, 12 Oct note, what-if
      20/20 up to 5 min, 12/20 at 6, 4/20 at 8, 2/20 at 10); a Saturday search gives
      "No verdict" for S52→IR16 (3 Saturdays)
- [x] docs/methods.md §5.5 "Exact trip as a journey planner (D-036)"; `make check` green

## Notes
- The list comes from October runs of the day type, not yet from the travel date's timetable
  (D-036 (5)); say so in `day_note`.
- Real-data result (`uv run pytest -m realdata tests/test_planner.py`, UC_PROCESSED_DIR may
  point at another data/processed): the weekday list and the S52→IR16 detail reproduce the
  board exactly. The Saturday search gives "No verdict" for S52→IR16 with "only 2 weekend days
  of history (minimum 10)", not "3 Saturdays": the day type is weekend (Sat + Sun, D-036 (2)),
  and only Sat 10 / Sun 11 Oct count; 3-4 and 24-25 Oct are `not_planned` by the HRDF hub
  trips although the combination appears in Ist-Daten (UC-087 rule, TODO(verify)).
