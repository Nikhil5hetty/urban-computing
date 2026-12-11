---
id: UC-088
title: "Exact trip: fuzzy verdict, Why sentences and view model (app only, D-035)"
epic: assistant
milestone: M4
status: in-progress
owner: agent
estimate_h: 4
depends_on: [UC-085]     # hard: trip_contract models, trip_answer stubs
soft_depends_on: [UC-087]  # replayed days; build them with trip_contract.DayReplay meanwhile
agent: claude
touches: [src/urban_computing/assistant/trip_answer.py, tests/test_trip_answer.py,
          docs/methods.md, tickets/UC-088-exact-trip-answer.md]
realdata: false
---

## Goal
Implement `assistant/trip_answer.py`: a fuzzy verdict (safe / at risk / risky) and "Why"
sentences for one itinerary from its replayed days, on two inputs — slack at the change and
arrival delay at the destination — with the existing engine pieces, a faithfulness check,
and the view model of the "Exact trip" view (plan-B line, planned tracks, day table).

## Context
- docs/decisions.md D-029 (decision sets, core quantifiers), D-032 R2 (evidence check),
  D-035 (verdict rule, wording); docs/methods.md §5.
- Pure module: only `TripQuestion`, `Itinerary`, `DayReplay`, `PlanB`, `TrackInfo`,
  `Vocabulary`, config. No data access.

## Acceptance criteria
Days are built directly as `DayReplay` lists (the UC-087 expectations on the factory
scenario), so the tests do not need UC-087's code.
- [ ] Only `COUNTED_STATUSES` days enter the verdict; `NoDataError` if none counts;
      `not_planned`, `timetable_changed` and `no_data` days are reported in the view model
      (`skipped_note`, e.g. "1 day skipped: the timetable did not run the IR16 that day")
- [ ] p_miss = fuzzy proportion of mu_missed(slack_min) (`connection_slack_minutes:missed`;
      cancelled or slack None on a missed day = 1); p_late = fuzzy proportion of
      max(mu_late, mu_very_late)(arrival_delay_min) (`arrival_delay_minutes`; days without
      arrival delay are left out of p_late and counted)
- [ ] decision = `engine.decide(p_late)`: **arrival-based** (D-035 (7), decided by Nikhil on
      11 Dec 2026). p_miss does not set the verdict; it is always explained in "Why" (count
      sentence plus quantifier sentence), so a change that is often missed but cheap to miss
      can still be "safe". IC1 itinerary with `my_change_min=4` (made on 5 days, late-feeder
      day missed → IR16 +29): p_miss = 1/6, p_late = 2/6, decision risky; IR16 08:54
      itinerary (4 counted days, Thu not planned, 12 Oct timetable changed): p_miss = 0,
      p_late = 0, safe; a test where every miss is followed by a plan B arriving < 3 min
      late gives p_miss > 0, p_late = 0 and decision safe
- [ ] Explanations: per input the best core-quantifier sentence (citizen wording, e.g. "On
      few weekdays you miss the change at Bern.", "On few weekdays you reach Zürich HB 5 or
      more minutes late."), truth and n, kept only if it passes the H1.1 evidence check
      (`fuzzy/evidence.py`, clusters = operating days, config level and interval), plus a
      count sentence ("You missed the change on 1 of 6 weekdays."); `judged_against` is
      "own" with `my_change_min`, else "official"
- [ ] `verify_trip_answer` returns [] for every answer `trip_answer` builds and names the
      mismatch for a tampered truth, p_miss or decision
- [ ] `trip_view_model` keys as in the docstring; `plan_b_text` = "If you miss the IC1, the
      IR16 leaves 5 min later, arrives 08:54, +26 min." for the IC1 itinerary; `tracks_text`
      always says "planned track" and never claims the actual platform; `offered_note` for
      a not-offered itinerary names the official minimum (6 min at Bern) and that the
      answer is judged against the passenger's own change time if given
- [ ] Faithfulness: every number shown by the view model is a field of the TripAnswer
      (test like `render.answer_view_model`)
- [ ] docs/methods.md: verdict rule and sentence templates in the "Exact trip (app only)"
      subsection
- [ ] `make check` green

## Notes
- The verdict rule is arrival-based (decide(p_late); late = 5+ min fully, from 3 min partly),
  accepted by the PM with D-035 on 11 Dec 2026.
- With few counted days the evidence check often hides the extra sentences; the count
  sentence is always shown (no truth badge, like the engine's measured-share sentence).
