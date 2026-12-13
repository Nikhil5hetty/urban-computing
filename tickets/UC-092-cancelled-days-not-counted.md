---
id: UC-092
title: "Exact trip: cancelled days are not counted in the change verdict (D-037)"
epic: assistant
milestone: M4
status: done
owner: agent
estimate_h: 1
depends_on: [UC-090]          # hard: planner backend
soft_depends_on: []
agent: claude
touches: [src/urban_computing/assistant/planner.py, tests/test_planner.py, docs/methods.md,
          docs/decisions.md, tickets/UC-092-cancelled-days-not-counted.md]
realdata: true
---

## Goal
Apply D-037 (requested by Nikhil on 11 Dec 2026): a day on which a train of the connection
was cancelled is not counted in the change verdict or in the numbers shown with it, and is
listed separately. A direct trip has no change and gets no verdict.

## Acceptance criteria
- [x] `ConnectionCheck.cancelled_days` holds the counted-status days with a cancelled leg;
      they are not in `answer.days`, change_days, p_miss, feeder, what-if or arrival
- [x] Caption / headline / day table name them ("IC81 cancelled on 1 more weekday (not
      counted)"; "The IC81 was cancelled on 1 more weekday (13 Oct); cancelled days are not
      counted."; row "IC81 cancelled (not counted)")
- [x] More cancelled days leave p_miss and the verdict unchanged (test)
- [x] Direct trip: verdict None, reason "direct train, no change to check", answer kept
- [x] `min_days` counts the days left; faithfulness test still green
- [x] Real data: S5→IC81 at Bern safe, "made the change on 11 of 11 weekdays; IC81 cancelled
      on 1 more weekday (not counted)" (`uv run pytest -m realdata tests/test_planner.py`)
- [x] D-037 in docs/decisions.md; methods §5.5 updated; `make check` green
