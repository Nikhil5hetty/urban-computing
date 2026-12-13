---
id: UC-108
title: "App: two views (strict vs fuzzy punctuality / connection), About page, theme, trip detail redesign"
epic: prototype
milestone: M4
status: done
owner: nikhil
estimate_h: 4
depends_on: [UC-107]
soft_depends_on: []
agent: none                    # built in an interactive Claude Code session (D-020)
touches: [app/main.py, app/chrome.py, app/trip_view.py, app/about_view.py, app/words_view.py,
          app/explore_view.py, app/cluster_view.py, .streamlit/config.toml,
          src/urban_computing/assistant/planner.py, tests/planner_samples.py,
          tests/test_planner.py, tests/test_app_trip.py, tests/test_app_explore.py,
          tests/test_chrome.py, docs/decisions.md, docs/methods.md,
          tickets/UC-108-two-views.md]
realdata: false
---

## Goal
The talk covers SRQ1 and SRQ2 only. The app is trimmed to the two views that answer them,
named for what they compare (D-044): **Strict vs fuzzy punctuality** (`?view=explore`, the
default; SRQ1) and **Strict vs fuzzy connection** (`?view=trip`; SRQ2), plus an **About**
page. The connection view gets three fixes the PM asked for (13 Dec 2026): verdict chips
with padding, the change placed on each card's time line in proportion to time (Bern
Bümpliz Nord → Zürich HB: Bern sits near the start), and a detail page that opens like a
journey planner, with the answer sentence at the change and every explanation, including
the Q / R / S charts, in cards closed by default. The look follows the Swiss Joint Master
site (mcs.unibnf.ch) and the slides. App only: no study parameter, hypothesis or paper
number changes.

## Acceptance criteria
- [x] The switcher shows three tabs (punctuality, connection, About), punctuality is the
      default; answer, official, chatbot and words still render by link with no tab lit
      (`tests/test_app_explore.py`).
- [x] Cards carry `change_at`, `change_arr`, `change_dep` (`planner.list_view_model`, None
      when direct); `trip_view.leg_fractions` places leg 1, the change and leg 2 in
      proportion, across midnight; the hub dot and name sit in the change
      (`tests/test_app_trip.py`, `tests/test_planner.py`).
- [x] Verdict chips have padding and clear the card's bottom edge.
- [x] The detail shows the header (times, trip, verdict) and the journey with the verdict
      headline (or the no-verdict reason) and plan B at the change; S, Q, R, verdict, change
      time, late feeder, arrival, Why and Day by day are closed expanders, in that order.
- [x] `detail_view_model` has `fuzzy_parts` (Q = best core quantifier on 1 − p_miss, its
      truth; R = counted days, period, cancelled days, half-life; p_miss); the Q and verdict
      charts are the fuzzy-words charts with markers at 1 − p_miss and p_miss.
- [x] About page: the seminar, the question, the two views with links, how it works, data
      and limits, team and contact addresses; its numbers come from the config.
- [x] Theme: `chrome.THEME` (navy, dark navy, amber, ground, charcoal ink, hairlines); text
      contrast ≥ 4.5 : 1; amber only as rules; `.streamlit/config.toml` matches; no old blue,
      no operator red (`tests/test_chrome.py`).
- [x] `docs/decisions.md` D-044.
- [x] `make check` green; no frozen interface changed.

## Out of scope
The paper's prototype section and appendix (`paper/sections/prototype.tex`,
`paper/appendix.tex`) still describe the earlier views: follow-up. `app/screenshots.py`
unchanged.
