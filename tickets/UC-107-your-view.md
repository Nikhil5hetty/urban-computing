---
id: UC-107
title: "App: \"Your view\", the passenger builds the restriction R (line, station, time, days)"
epic: prototype
milestone: M4
status: done
owner: nikhil
estimate_h: 5
depends_on: [UC-078, UC-099]
soft_depends_on: []
agent: none                    # built in an interactive Claude Code session (D-020)
touches: [src/urban_computing/assistant/explore.py, app/explore_view.py, app/main.py,
          tests/test_explore.py, tests/test_app_explore.py, docs/decisions.md, docs/methods.md,
          tickets/UC-107-your-view.md]
realdata: false
---

## Goal
Official punctuality figures cover the whole network, four regions and long-distance vs
regional traffic, per month or year (reporting.sbb.ch: 94.1 % of passenger trains punctual
in 2025, 3-minute rule, train-weighted). A passenger cannot ask how reliable *their* line is,
at *their* station, time and days. SRQ1 (H1.1, H1b) shows that this matters: a network-wide
sentence can hide a line ("Most arrivals are on time" vs "About half of the R36 arrivals are
on time").

A separate app view, **Your view** (`?view=explore`), lets the passenger build the
restriction R from any of line (operator/product/line, the H1.1 line key), station, time band
and days, alone or combined (16 patterns), and shows a map of the stations coloured by the
*on time* word that holds there (Hudec et al. 2022 put quantified sentences on maps). For every step of the narrowing trail (network → line → station → time →
days) it shows the official-style crisp share (arrivals under 3 min late) next to the fuzzy
sentence for *on time*, shown only if it passes the H1.1 evidence check; for the full R all
four arrival-delay words. App only (D-043): same words, β, evidence rule and settings as
H1.1 (D-032 R2); no study parameter, hypothesis or paper number changes. No claim about
passengers' preferences (no user study, D-004).

## Acceptance criteria
- [x] `assistant/explore.py` (pure, no Streamlit): restriction, options, narrowing trail,
      crisp share, sentences with the H1.1 evidence check, network-vs-mine contrast; tested
      with factory data (`tests/test_explore.py`).
- [x] A sentence appears only if valid (v ≥ β) and the evidence check passes (G ≥ 2,
      v_low ≥ β), computed by `fuzzy.evidence.evidence_interval` with the config's
      `mining.evidence_interval`, `evidence_ci_level` and `evidence_cluster`; otherwise the
      measured share is shown instead.
- [x] Any part alone or combined is a valid R; line and station lists narrow each other.
- [x] Map: every station coloured by the holding *on time* word for R without its station
      (batched, equal to the per-station summary; tested); clicking a station sets it.
- [x] Official rule vs our words: crisp and fuzzy donuts (fuzzy shares add up to 1) and a
      delay histogram under the membership curves with the threshold line (tested).
- [x] Two modes: between two stations (from, to, operator, time, days; per line the crisp
      share and summaries at the destination and the median delay change on the way, map of
      the route) and line / station / time / days; one at a time.
- [x] Named "Strict vs fuzzy punctuality statistics" (Nikhil, 13 Dec 2026); each line between two stations
      and a chosen line are drawn as routes through their stops (`explore.od_paths`,
      `explore.line_path`, pydeck PathLayer; tested).
- [x] Station labels carry accent-free words for the dropdown search; a Reset button; a note
      when a list is narrowed.
- [x] `app/explore_view.py` renders pickers, map, charts, trail and detail; `?view=explore&line=…`
      deep links work; the view switcher stays an `st.radio` (`tests/test_app_explore.py`).
- [x] The official figure on the page carries its source (reporting.sbb.ch, read date).
- [x] `docs/decisions.md` D-043 and `docs/methods.md` §5.7 describe the view.
- [x] `make check` green; no frozen interface changed.

## Out of scope
The paper's user manual (`paper/appendix.tex`, follow-up); a user study (D-004).
