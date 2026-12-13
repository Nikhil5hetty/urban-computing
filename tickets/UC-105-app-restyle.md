---
id: UC-105
title: "App restyle: app bar with view tabs, answer cards, verdict pills in the Exact trip colours"
epic: prototype
milestone: M4
status: done
owner: nikhil
estimate_h: 2
depends_on: [UC-098]
soft_depends_on: []
agent: none                    # built in a separate interactive session (D-020)
touches: [app/chrome.py, app/main.py, app/trip_view.py, tickets/UC-105-app-restyle.md]
realdata: false
---

## Goal
One look across the prototype's views: a page chrome of our own (`app/chrome.py`: app bar,
route mark, view tabs drawn over the existing `st.radio`, page width), the answer, official
and chatbot views as white cards, and the verdict pill of the answer view in the Exact trip
colours (pale ground, dark text, contrast ≥ 4.5:1). No operator name, logo or colour
(AGENTS.md §4.8). The code comments call it part of UC-098 (the session that built it
started there); it is committed as its own ticket.

## Acceptance criteria
- [x] The view switcher is still an `st.radio` (tests read it); every view renders as before.
- [x] `make check` passes apart from the four UC-103 pins of the October question files
      (unrelated, fixed in UC-103).
- [x] No branding (§4.8).
