---
id: UC-093
title: "Fuzzy words view (membership functions of Q, S, R and the verdict words) and verdict math"
epic: prototype
milestone: M4
status: done
owner: agent
estimate_h: 2
depends_on: [UC-091]          # hard: journey-planner view
soft_depends_on: [UC-092]
agent: claude
touches: [app/words_view.py, app/main.py, app/trip_view.py,
          src/urban_computing/assistant/planner.py, tests/test_app_words.py,
          tests/test_app_trip.py, tests/test_planner.py, tests/planner_samples.py,
          docs/USER_MANUAL.md, docs/methods.md, tickets/UC-093-fuzzy-words-view.md]
realdata: false
---

## Goal
Requested by Nikhil (11 Dec 2026): "In the UI I also want to see the membership functions
for Q, S, R in the separate section", and to understand how Safe / At risk / Risky is
derived. A separate app view shows every word's membership function; the journey
planner's detail page shows how its verdict was computed and links there.

## Acceptance criteria
- [x] View "Fuzzy words" (`?view=words`): sections Q (core quantifiers; Pincay 2021 and
      extended sets in a closed expander), S (arrival delay, change slack, late for my
      transfer at a 4-min margin), R (time bands, crisp) and the verdict words; breakpoints
      read from config/vocabulary.yaml and config/study.yaml, also given in words
- [x] Charts: colour-blind-safe colours plus line styles plus labels (not hue alone); two
      per row on wide screens, stacked on phones; no horizontal scroll at 390 px
- [x] `?p_miss=` marks a share on the verdict chart with its memberships; bad values ignored
- [x] `detail_view_model` key `verdict_math` (share, membership per verdict word, chosen
      word, rule); p_late under the arrival rule; None without a verdict; numbers pass the
      faithfulness test (memberships of a field)
- [x] Detail page: expander "How is this verdict computed?" with membership bars and a
      link to the fuzzy-words view
- [x] Tests: tests/test_app_words.py, tests/test_app_trip.py, tests/test_planner.py;
      `make check` green
