---
id: UC-094
title: "Exact trip: say what the data shows (time to change vs the official minimum), real change-time card, two-column what-if"
epic: prototype
milestone: M4
status: done
owner: agent
estimate_h: 2
depends_on: [UC-093]          # hard: verdict math on the detail page
soft_depends_on: []
agent: claude
touches: [src/urban_computing/assistant/planner.py, src/urban_computing/assistant/trip_answer.py,
          app/trip_view.py, app/words_view.py, tests/test_planner.py, tests/test_trip_answer.py,
          tests/test_app_trip.py, tests/planner_samples.py, docs/methods.md,
          docs/USER_MANUAL.md, tickets/UC-094-honest-change-wording.md]
realdata: false
---

## Goal
Requested by Nikhil (11 Dec 2026) after looking at IC1 17:22 → S52 18:34 at Bern (Zürich HB
→ Bern Bümpliz Nord): "the explanation on the screen is really confusing … 2 out of 20 trains
and those 2 trains were only a minute late and still the verdict says risky?" and "let's fix
the existing explanation as they are very misleading". Proposal accepted by Nikhil
("I am happy with this").

The numbers were right, but the words were not. The data has the trains' actual times, not
the passenger's. The screen said "you missed this change" when it only knows "you had less
than the official minimum change time". The feeder card read "on time 0 / late 20" whenever
the planned change equals the official minimum. The what-if ("2 of 20 days" at 1 min late)
was read as a count of late trains. The rule, the numbers and the verdicts stay the same;
only the wording and two cards change.

## Acceptance criteria
- [x] Headline, caption, Why sentences, verdict math and day table say "less than / at least
      the official {T} minutes" (or "your {m} minutes" with `my_change_min`, "the official
      minimum change time" if T differed between days) instead of "missed / made the change";
      `trip_answer.time_needed`; cancelled days named apart in the count sentence
- [x] Verdict card note "Judged by the official minimum change time. The data shows how much
      time you had, not whether you made it." (`detail_view_model` key `verdict_note`)
- [x] Change box: "Any delay of the {feeder} cuts into these {T} minutes." (no spare) or when
      a feeder delay leaves less than the official minimum (spare > 0)
- [x] Card "How much time did you really have at {hub}?" (key `change_time`, replaces
      `feeder`): days by real change time (≥ T, then 1-min steps, then the rest), bucketed on
      slack so the top row equals the made days; note with delay ranges and the few full-time days
- [x] What-if "How late can your {feeder} be?": columns "How often it was" (real feeder
      delays; "on time" = under 1 min) and "You'd still have {T} min"; rendered as a table
- [x] Real data IC1 → S52: verdict risky unchanged; change time 3 / 4 / 7 / 4 / 2 days;
      what-if 20 / 2 / 0 / 0 next to 5 / 15 / 10 / 2 days
- [x] Faithfulness test still passes (every number shown is a field, a count or a rounding)
- [x] Tests: tests/test_planner.py, tests/test_trip_answer.py, tests/test_app_trip.py;
      `make check` green; `-m realdata tests/test_planner.py` green

## Out of scope
The passenger's own change time in the journey planner (SRQ2 view; would need a decision
reversing part of D-036). No vocabulary or threshold change.
