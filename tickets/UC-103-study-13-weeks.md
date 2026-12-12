---
id: UC-103
title: "The study on 13 weeks (12 Sep - 11 Dec 2026): data, questions, LLM runs, evaluation, paper"
epic: evaluation
milestone: M4
status: in-progress
owner: nikhil
estimate_h: 6
depends_on: [UC-101]
soft_depends_on: []
agent: none                    # one interactive session; paths cross every lane (D-020)
touches: [config/study.yaml, Makefile, scripts/study_period.py, slurm/realdata_K.sbatch,
          slurm/realdata_K_eval.sbatch, scripts/export_paper_numbers.py,
          src/urban_computing/assistant/planner.py, src/urban_computing/assistant/render.py,
          src/urban_computing/assistant/trip_answer.py, src/urban_computing/assistant/itinerary.py,
          app/trip_view.py, app/data.py, scripts/app_update.py, eval/questions*.jsonl,
          eval/questions*_manifest.json, docs/decisions.md, docs/data.md, docs/data-quality.md,
          docs/REALDATA_RUNS.md, paper/, tests/, tickets/UC-103-study-13-weeks.md]
realdata: true
---

## Goal
D-041: base the findings on the full data. The study period becomes 12 Sep - 11 Dec 2026
(91 days, 13 weeks, 2026 timetable); hypotheses, thresholds and rules stay as registered.
The October results stay as the pre-registered check in the paper.

## Plan (approved 12 Dec 2026)
- Config period and halves; `make data-download` reads the period from the config; ingest and
  arrivals in parallel (`WORKERS`).
- Labels name the data period ("September to December 2026") instead of October.
- `export_paper_numbers.py --october`: the October check table and macros.
- Batch K on UBELIX: K0 backup of the October outputs (the LLM runner resumes per question id,
  so old answers must move away), K2 download + verify, K3 data and question sets, K4 both
  Apertus runs as parallel GPU arrays, K5 eval, example answers, paper numbers.
- Paper: period, deviation paragraph, October table; verdict words checked against the
  new results.

## Acceptance criteria
- [ ] `make check` green; tests that check the period filter or recorded October texts pin
  October explicitly (`tests/factories.preregistered_period`)
- [ ] Batch K: I1-I6 pass; H1a-H33 on 13 weeks; October check table in the paper
- [ ] The paper compiles; every number from results.json (I6)
