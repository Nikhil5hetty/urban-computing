---
id: UC-081
title: "Revised LLM question set = the full official set plus the examples (D-034 correction)"
epic: llm
milestone: M4
status: in-progress
owner: nikhil
estimate_h: 2
depends_on: [UC-080]           # hard: revised LLM run, questions-llm, Batch G runbook
soft_depends_on: []
agent: none                    # one interactive session; paths cross agent lanes (D-020)
touches: [config/study.yaml, eval/questions_llm_revised.jsonl,
          eval/questions_llm_revised_manifest.json, scripts/make_llm_questions.py,
          src/urban_computing/evaluation/questions.py,
          src/urban_computing/evaluation/srq3_revised.py, slurm/realdata_G.sbatch,
          docs/decisions.md, docs/methods.md, docs/llm.md, docs/REALDATA_RUNS.md,
          tests/test_llm_questions.py, tests/fixtures/regression/questions_llm_batch_g_first_attempt.json,
          tickets/UC-081-llm-full-official-set.md]
realdata: true
---

## Goal
For parity with Batch C, which answered all 540 questions of eval/questions.jsonl, the
revised language-model question set is the full official question set
(eval/questions_official.jsonl, 450) plus the two example questions (eval/examples.jsonl):
452 questions, no sampling. Decided by Nikhil on 10 Dec 2026, before any H31-H33 result was
computed (job 24828401 cancelled during `make eval`, no output opened). The 122 questions
already answered by the first Batch G attempt stay valid: the runner resumes per question.

## Acceptance criteria
- [ ] `make questions-llm` writes all 450 official questions in file order plus the two
      examples (452), deterministic; committed file and manifest regenerated.
- [ ] A stored Batch G row of the 122-question set counts as completed under the 452-question
      set, and the 122 question records are byte-identical in the new file (test).
- [ ] `llm.n_questions` removed; D-034 records a dated correction (item 4 kept, marked
      superseded); methods, llm.md and REALDATA_RUNS Batch G updated; `slurm/realdata_G.sbatch`
      committed.
- [ ] `make check` and `make eval-sample` green.
