---
id: UC-097
title: "Exact trip: judged against the planned change time, one fuzzy headline, plan B as the next train"
epic: prototype
milestone: M4
status: done
owner: nikhil
estimate_h: 3
depends_on: [UC-096]          # hard: journey-planner view with the D-038 words
soft_depends_on: []
agent: none                    # one interactive session; paths cross both agent lanes (D-020)
touches: [config/study.yaml, src/urban_computing/assistant/trip_answer.py,
          src/urban_computing/assistant/planner.py, app/trip_view.py, app/words_view.py,
          tests/test_trip_answer.py, tests/test_planner.py, tests/planner_samples.py,
          tests/test_app_trip.py, tests/test_app_words.py, docs/decisions.md, docs/methods.md,
          docs/USER_MANUAL.md, paper/sections/results.tex,
          tickets/UC-097-planned-yardstick.md]
realdata: false
---

## Goal
Nikhil (12 Dec 2026) on S52 14:19 → IR35 14:38 at Bern (planned 12 min, track 13 → 50):
(1) answer with one short fuzzy summary about the connection, no implementation notes;
(2) plan B should read as the next train to the destination, not "wait for the IC81";
(3) judge the change against the planned 12 min, not the official 6 ("planned time only").
Also answers "everything is safe" (D-038 called connections short on most days safe).
Decision D-039.

## Plan (plan mode, approved)
See D-039 and docs/methods.md §5.5 "Planned change time as the yardstick".

## Acceptance criteria
- [x] `exact_trip.yardstick: planned`; verdict slack = actual − planned change time with
      the grace words; replay status, plan B and arrival keep the official minimum
- [x] Headline = one sentence: "On {Q} {weekdays} you get the planned {P} minutes to change
      at {hub}." (β + evidence), else the count's first sentence; no cancelled-day sentence,
      no rule note (both in "How is this verdict computed?")
- [x] Plan B "Missed the {line}? Next train to {dest}: {hh:mm} ({line}, planned track …),
      arrives {hh:mm}, {n} min earlier | (+n min)."
- [x] Change box, caption, change-time card, what-if and day table relative to the planned
      time; official minimum shown as context
- [x] Real data: S52 14:19 → IR35 safe with the planned headline and plan B "8 min earlier";
      patterns 59 / 34 / 7 % safe / at risk / risky
- [x] `make check` green; `-m realdata tests/test_planner.py` green
