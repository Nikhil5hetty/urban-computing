---
id: UC-104
title: "Exact trip on the 2027 timetable: trains whose planned times moved keep their history"
epic: prototype
milestone: M4
status: done
owner: nikhil
estimate_h: 2
depends_on: [UC-101]
soft_depends_on: []
agent: none                    # one interactive session (D-020)
touches: [src/urban_computing/assistant/planner.py, tests/test_planned_trips.py,
          docs/decisions.md, docs/methods.md, docs/USER_MANUAL.md,
          tickets/UC-104-moved-trains.md]
realdata: false
---

## Goal
D-042: from the timetable change (13 Dec 2026) almost every Exact-trip connection showed
"No verdict". UC-101 matched a 2027 connection to its history only when train numbers *and*
planned hub times were equal, and the new timetable moved most trains by a few minutes (IC1
707 Bern → Zürich HB: 07:26 in the history, 07:31 in 2027). On Mon 14 Dec 2026, 40 of 240
listed connections on six routes matched exactly and 57 more had the same trains moved by
1–10 min.

## Acceptance criteria
- [x] A 2027 connection without an exact match uses the history of the same train numbers and
      change station whose planned times differ by at most 15 min (the closest); 20 min apart
      is not matched; an exact match wins (`test_search_keeps_the_history_of_trains_whose_times_moved`,
      `test_exact_history_wins_over_a_moved_one`).
- [x] The moved check keeps each day's delays: real change times move with the planned change
      time, the verdict against the planned change time is unchanged, the answer and evidence
      name the new planned change time, plan B and tracks of the old timetable are dropped
      (`test_moved_check_keeps_each_days_delays`); no verdict stays no verdict
      (`test_moved_check_without_a_verdict_stays_without_one`).
- [x] The history search starts 15 min before "depart at" so moved trains are found.
- [x] Unmatched connections say why: direct train, first train starts at the origin, or new
      (`test_unmatched_connections_say_why_they_have_no_verdict`).
- [x] No text on the card about the move (Nikhil, 12 Dec 2026).
- [x] D-042 in docs/decisions.md; docs/methods.md §5.5 and docs/USER_MANUAL.md updated.

## Real-data check (laptop app data, 14 Dec 2026, from 07:00, 8 cards)
| Route | before | after |
|---|---|---|
| Fribourg → Olten | 2 verdicts, 6 "new" | 6 verdicts |
| Lausanne → Zürich HB | 1 verdict, 7 "new" | 4 verdicts, 2 direct, 2 no history |
| Bern Bümpliz Nord → Zürich HB | 8 verdicts | 8 verdicts |

Still without a verdict: direct trains (D-037) and connections whose first train starts at the
origin (IR16 2163 at Bern, RE24 4710 at Luzern): ARRIVALS hold no times at a train's first
stop, a cut of the Exact trip since UC-085.

## Not in scope
Departure times at a train's first stop (would need the departure rows of Ist-Daten in the app
data window, a data rebuild); plan B from the 2027 timetable for moved trains.
