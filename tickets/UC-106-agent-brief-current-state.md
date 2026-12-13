---
id: UC-106
title: "AGENTS.md: current state of the study and the app (13 weeks, two timetables, Exact trip rules)"
epic: infra
milestone: M4
status: done
owner: nikhil
estimate_h: 0.5
depends_on: [UC-103, UC-104, UC-105]
soft_depends_on: []
agent: none
touches: [AGENTS.md, config/app_data.yaml, tickets/UC-106-agent-brief-current-state.md]
realdata: false
---

## Goal
Nikhil asked (13 Dec 2026) that other coding agents (Codex, Claude Code) see at once that the
app changed: a 13-week study period, its own rolling 13-week data window with a nightly
update, the 2026 and 2027 timetables, moved-train matching, and the Exact trip rules.
AGENTS.md (imported by CLAUDE.md) gets a short "Current state" section that points to the
binding decisions (D-036 … D-042). The outdated "study keeps October" comment in
`config/app_data.yaml` is corrected (a comment only; no value changes).

## Acceptance criteria
- [x] AGENTS.md §2a names the period, the app window, the updater, both timetables, the
      matching rules, the Exact trip rules, the known limits, the views and the real-data jobs,
      each with its decision or ticket.
- [x] No configuration value changed.
