---
id: UC-100
title: "Exact trip: recency weights (half-life 28 days), weighted evidence check, 'recently better / worse'"
epic: prototype
milestone: M4
status: done
owner: nikhil
estimate_h: 3
depends_on: [UC-098]          # hard: cluster graph and fuzzy headline
soft_depends_on: [UC-099]     # the 13-week window gives the weights their effect
agent: none                    # one interactive session; paths cross both agent lanes (D-020)
touches: [config/study.yaml, src/urban_computing/assistant/trip_answer.py,
          src/urban_computing/assistant/planner.py, app/cluster_view.py,
          tests/test_trip_answer.py, tests/test_planner.py, tests/planner_samples.py,
          docs/decisions.md, docs/methods.md, docs/USER_MANUAL.md,
          tickets/UC-100-recency-weighting.md, tickets/UC-099-app-data-window.md,
          tickets/UC-101-timetable-2027.md]
realdata: false
---

## Goal
D-040 (2): recent days count more, so a problem fixed since September does not dominate,
while weekends keep enough days. Plan: approved in plan mode on 12 Dec 2026 (D-040).

## Acceptance criteria
- [x] `exact_trip.half_life_days: 28`, `recent_days: 28`; reference day = window end, else
      `data.period.end`
- [x] p_miss / p_late = Σwμ / Σw; equal weights give today's numbers (rule tests pinned to
      `half_life_days: None` still pass)
- [x] Weighted evidence check via `interval_from_sums` with n_eff = (Σw)² / Σw² clusters;
      equals `evidence_interval` at equal weights (test)
- [x] "Recently better / worse: … in the last 4 weeks." when the last 28 days alone give
      another verdict (≥ 5 days inside and before)
- [x] Cluster graph: points carry their weight, older days fainter, caption names the
      weighting; the weighted mean of the plotted memberships equals p_miss (test)
- [x] Verdict math names the half-life and the effective number of days
- [x] `make check` green; `-m realdata tests/test_planner.py` green
