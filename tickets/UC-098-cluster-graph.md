---
id: UC-098
title: "Exact trip: cluster graph of the days behind the verdict"
epic: prototype
milestone: M4
status: done
owner: agent
estimate_h: 2
depends_on: [UC-097]          # hard: planned yardstick and fuzzy headline
soft_depends_on: []
agent: claude
touches: [src/urban_computing/assistant/planner.py, app/cluster_view.py, app/trip_view.py,
          tests/test_app_cluster.py, tests/test_planner.py, tests/planner_samples.py,
          docs/methods.md, docs/USER_MANUAL.md, tickets/UC-098-cluster-graph.md]
realdata: false
---

## Goal
Nikhil (12 Dec 2026): show the supporting data to an audience that knows fuzzy sets; "I think
clustering graph is easy to show". The "How is this verdict computed?" expander opens with a
cluster graph of the days behind the verdict.

## Acceptance criteria
- [x] `verdict_math.cluster` (planned yardstick): per counted day the real change time, the
      membership in "missed" of change - planned and the zone; the curve; the mean of the
      memberships (unmeasured days = 1) equals p_miss; None under the official yardstick
- [x] Graph: one dot per day, stacked in 0.25-min bins, zones kept / partly lost / lost with
      colour + marker shape; the "missed" curve above with the same days; planned and official
      lines (one label when equal); days off the axis named at its edge; caption with p_miss
      and the verdict
- [x] Rendered in the expander before the membership bars; the view computes no number
- [x] Tests: tests/test_app_cluster.py, tests/test_planner.py; `make check` green
