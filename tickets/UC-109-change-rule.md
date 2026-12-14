---
id: UC-109
title: "One rule for a change: H2.1 / H2.2 on the change rule (post hoc) and the Exact trip on the same rule"
epic: evaluation
milestone: M4
status: done
owner: nikhil
estimate_h: 6
depends_on: [UC-076, UC-095, UC-097, UC-108]
soft_depends_on: []
agent: none                    # one interactive session; paths cross both agent lanes (D-020)
touches: [src/urban_computing/fuzzy/change.py, src/urban_computing/fuzzy/vocabulary.py,
          config/vocabulary.yaml, config/study.yaml, eval/hypotheses.yaml,
          src/urban_computing/evaluation/srq2_change.py, src/urban_computing/evaluation/registry.py,
          src/urban_computing/assistant/trip_answer.py, src/urban_computing/assistant/planner.py,
          app/trip_view.py, app/words_view.py, app/cluster_view.py, app/about_view.py, scripts/export_paper_numbers.py,
          Makefile, paper/sections/results.tex, paper/.gitignore, paper/README.md,
          tests/test_change_missed.py, tests/test_srq2_change.py,
          tests/test_repo_contract.py, tests/test_export_numbers.py, tests/test_trip_answer.py,
          tests/test_planner.py, tests/test_app_trip.py, tests/planner_samples.py,
          tests/test_planned_trips.py,
          docs/decisions.md, docs/methods.md, docs/REALDATA_RUNS.md, slurm/realdata_L.sbatch,
          tickets/UC-109-change-rule.md]
realdata: true
---

## Goal
Nikhil (14 Dec 2026): H2.1 / H2.2 still judge an assumed passenger margin against the
official minimum, the crisp side is the 3-minute arrival rule, and the app judges a change
against its planned time with the grace word. The three views differ in object, reference
and judgement at once, so a flip is not attributable to fuzzification, and the study does
not describe the app. "Answer the same hypothesis 2.1 and 2.2 with this new rule and also
fix this logic on the app side." Recorded as D-045 (post hoc).

## Rule (D-045, revised 14 Dec 2026)
Per change day: c = actual change time (actual departure − actual arrival), T = official
minimum of the pair (T_pair).
- Crisp official view: missed iff c < T.
- Fuzzy view `change_missed`: 1 for c ≤ T − w, 0 for c ≥ T + w, linear in between, w = 1 min
  (0.5 at c = T; the crisp rule is the cut μ > 0.5). The planned time P is not part of the
  rule; b = P − T groups H22c.
- Cancelled days left out of both views (D-037), reported as a sensitivity.
- The first version (F = 3, g = 1, knee = 0.5, between T and P) ran once (batch L1–L4) and
  was replaced before merge (D-045 (9)).

## Acceptance criteria
- [x] `fuzzy/change.py` (pure NumPy): `ChangeMissed`, `crisp_missed`; parameters from
      `config/vocabulary.yaml change_missed`; crisp rule = the μ > 0.5 cut, symmetric,
      monotone, P plays no part, Olten example values (`tests/test_change_missed.py`)
- [x] `eval/hypotheses.yaml`: post-hoc `H21c`, `H22c` with H21's / H22's metric, test and
      decision rules; H21 / H22 and all thresholds unchanged (`tests/test_srq2_change.py`,
      `tests/test_repo_contract.py`)
- [x] `evaluation/srq2_change.py`: H21c (Wilson), H22c (Fisher), tables
      `srq2_change_patterns`, `srq2_change_sensitivity`, `srq2_change_sweep` (w), `srq2_change_cutpoints`, train-view decomposition; patterns with
      ≥ `exact_trip.min_days` counted days; deterministic (`tests/test_srq2_change.py`)
- [x] Exact trip: `exact_trip.yardstick: change` default; verdict, sentences, charts and
      faithfulness check on `change_missed`; strict side = crisp official-minimum rule
      (`tests/test_trip_answer.py`, `tests/test_planner.py`, `tests/test_app_trip.py`)
- [x] Paper macros and tables for H21c / H22c (`scripts/export_paper_numbers.py`,
      `tests/test_export_numbers.py`); paper subsection "Post hoc: one rule for a change"
- [x] `make srq2-change` (tables + `results/srq2_change.json`, results.json untouched)
- [x] Real-data command (batch L) in `docs/REALDATA_RUNS.md`
- [x] `docs/decisions.md` D-045 (proposed; merging accepts it), `docs/methods.md` §5.8
- [x] `make check` green; no frozen interface changed

## Out of scope
Rewriting the paper's SRQ2 discussion and the talk slides around the new results (follow-up
once batch L is in); the paper's H2.1 / H2.2 (D-033) stay as reported.
