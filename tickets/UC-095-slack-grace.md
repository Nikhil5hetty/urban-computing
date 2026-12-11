---
id: UC-095
title: "Where does \"missed\" begin? Slack words with 1 min grace, measured on the real data (post hoc), in the paper and the Exact trip"
epic: evaluation
milestone: M4
status: done
owner: nikhil
estimate_h: 4
depends_on: [UC-094]          # hard: exact-trip wording and change-time card
soft_depends_on: []
agent: none                    # one interactive session; paths cross both agent lanes (D-020)
touches: [config/vocabulary.yaml, config/study.yaml,
          src/urban_computing/evaluation/slack_grace.py, src/urban_computing/evaluation/registry.py,
          src/urban_computing/assistant/trip_answer.py, src/urban_computing/assistant/planner.py,
          app/words_view.py, scripts/plot_slack_grace.py, scripts/export_paper_numbers.py, Makefile,
          paper/sections/results.tex, paper/sections/concept.tex, paper/sections/discussion.tex,
          paper/.gitignore, paper/README.md, tests/test_slack_grace.py, tests/factories.py,
          tests/test_trip_answer.py, tests/test_planner.py, tests/planner_samples.py,
          tests/test_app_words.py, tests/test_export_numbers.py, tests/test_checkers.py,
          tests/test_parser.py, docs/decisions.md, docs/methods.md, docs/REALDATA_RUNS.md,
          docs/USER_MANUAL.md, tickets/UC-095-slack-grace.md]
realdata: true
---

## Goal
Nikhil (11 Dec 2026): "the official transfer time already has some padding … a train late by
seconds or some minutes is also considered as missed here". He chose rule B (not missed up to
1 min short of the official minimum, fully missed from 3 min short) and wants it as research
evidence: computed on the real data, with its trapezoid shown in the report, not as an
app-only fix. Recorded as D-038 (post hoc).

## Plan (plan mode, approved)
1. New slack words `connection_slack_grace_minutes` in config/vocabulary.yaml; the
   pre-registered words stay.
2. `evaluation/slack_grace.py` (tables only, no hypothesis): shortfall, verdicts under both
   words (cancelled days missed / left out), flips, sweep over the start of "missed",
   histogram; `make slack-grace`.
3. Figure (`scripts/plot_slack_grace.py`): the trapezoids, the real slack, the sweep.
4. Paper macros and table (`export_paper_numbers.py`), paper subsection, limitation.
5. App: the Exact trip judges with the grace words (`exact_trip.slack_words`).
6. Docs: D-038, methods §1 and §5.6, REALDATA_RUNS batch I, user manual.

## Acceptance criteria
- [x] Grace words in the vocabulary (Ruspini partition, I2); pre-registered words unchanged;
      not claimable by the LLM (lexicon unchanged)
- [x] Five tables on the real data; shortfall 30 / 51 / 73 % within 0.5 / 1 / 2 min; risky
      patterns 13 % → 5.8 %, no pattern stricter
- [x] Figure deterministic, exits 2 without its tables; paper macros complete on the real
      tables; paper compiles with the subsection, figure and table
- [x] Exact trip verdict, Why sentences and faithfulness check use the grace words; counts
      shown stay crisp; verdict note names the grace; Fuzzy-words view shows both trapezoids
- [x] `make check` green; `-m realdata tests/test_planner.py` green

## Out of scope
Changing the pre-registered words or any study result; the slides (post-hoc results are on
the unmerged UC-084 slides branch).
