---
id: UC-091
title: "Exact trip as a journey planner: responsive, mobile-friendly view (D-036)"
epic: prototype
milestone: M4
status: in-progress
owner: agent
estimate_h: 4
depends_on: [UC-089]          # hard: the existing Exact trip view and app data loading
soft_depends_on: [UC-090]     # planner backend; mock it until merged
agent: claude
touches: [app/trip_view.py, app/main.py, app/data.py, tests/test_app_trip.py,
          tests/planner_samples.py, docs/USER_MANUAL.md, tickets/UC-091-trip-planner-view.md]
realdata: false
---

## Goal
Replace the Exact trip view with the journey-planner flow of the design board (D-036):
search card (From, To, travel date, depart at) in the main area, a list of connection
cards, and a "Will I make this connection?" detail page. Responsive and mobile friendly:
it must work at 390 px phone width and at desktop width. Everything shown comes from
`planner.list_view_model` / `planner.detail_view_model` (shapes in planner.py, samples in
tests/planner_samples.py); no numbers computed in the UI.

## Acceptance criteria
- [ ] Search card in the main area (not the sidebar): From / To (typed names resolved by
      the backend), a swap button, travel date (default today, min today), depart at
      (default now rounded to 5 min), Search; inputs stack on narrow screens
- [ ] Connection list: one card per `cards` entry: dep → arr, duration, changes, line chips
      (regional outlined, long-distance filled), change text, verdict chip (Safe / At risk /
      Risky; grey "No verdict" with caption); Earlier / Later buttons shift depart-at by 1 h;
      empty_note when no card; header, day_note and footer shown
- [ ] Picking a card opens the detail page; a back link returns to the list with the same
      search; the state survives reruns and is shareable by query parameters
- [ ] Detail page: verdict card (headline, plan_b_line or no_verdict_reason), journey
      timeline with change box and track note, feeder card and what-if card with bars from
      `share`, arrival card, Why entries (existing truth bar / evidence caption style), day
      table in an expander, footer
- [ ] Responsive CSS: cards and two-column areas wrap to one column below ~700 px, no
      horizontal scrolling at 390 px except the day table box; touch targets ≥ 44 px; text
      contrast ≥ 4.5:1; colours not distinguished by hue alone (labels on every chip)
- [ ] No official branding (AGENTS §4.8): "Swiss public-transport assistant", own colours
- [ ] Other app views unchanged; sample mode shows an informative note; tests with
      `planner.search / list_view_model / detail_view_model` monkeypatched to return the
      samples; `make check` green

## Notes
- Streamlit renders custom HTML through st.markdown(unsafe_allow_html=True); clickable
  cards may use st.button per card or links with query parameters.
