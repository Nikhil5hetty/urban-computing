---
id: UC-080
title: "Everything on the revised rules (D-034): defaults, I4, revised LLM run (Batch G), H3.1-H3.3, app chatbot"
epic: llm
milestone: M4
status: done
owner: nikhil
estimate_h: 8
depends_on: [UC-076, UC-077, UC-078, UC-079]   # hard: official rule, CR1-t, evidence rule, examples
soft_depends_on: []
agent: none                    # one interactive session; paths cross every agent lane (D-020)
touches: [config/study.yaml, eval/hypotheses.yaml, eval/questions_llm_revised.jsonl,
          eval/questions_llm_revised_manifest.json, docs/decisions.md, docs/methods.md,
          docs/llm.md, docs/REALDATA_RUNS.md, Makefile, slurm/run_llm_revised.sbatch,
          scripts/run_llm.py, scripts/make_llm_questions.py,
          scripts/export_paper_numbers.py, app/main.py, app/data.py,
          src/urban_computing/assistant/engine.py, src/urban_computing/llm/runner.py,
          src/urban_computing/llm/prompts.py, src/urban_computing/evaluation/registry.py,
          src/urban_computing/evaluation/invariants.py, src/urban_computing/evaluation/srq2.py,
          src/urban_computing/evaluation/srq2_official.py,
          src/urban_computing/evaluation/srq3.py, src/urban_computing/evaluation/srq3_revised.py,
          src/urban_computing/evaluation/questions.py,
          src/urban_computing/evaluation/ablations.py,
          tests/make_regression_snapshot.py, tests/fixtures/regression/sample_before_d033.json,
          tests/make_prompt_golden.py, tests/fixtures/regression/prompts_preregistered.json,
          tests/make_qc_answer_golden.py, tests/test_engine.py, tests/test_explanation_evidence.py,
          tests/test_transfer.py, tests/test_questions.py, tests/test_ablations.py,
          tests/test_prompts.py, tests/test_srq1_h11.py, tests/test_srq3.py,
          tests/test_regression_snapshot.py, tests/test_interfaces.py,
          tests/test_repo_contract.py, tests/test_revised_rules.py, tests/test_srq3_revised.py,
          tests/test_llm_questions.py, tests/test_app_smoke.py, tests/test_pins.py,
          tests/test_export_numbers.py, tickets/UC-080-revised-rules-llm.md]
realdata: true
---

## Goal
D-034 (Nikhil, 10 Dec 2026): one system on the revised rules. Official transfer times
(D-033), evidence-selected explanation sentences and CR1-t intervals (D-032 R2) become the
defaults for the app, the question sets, the language-model prompts, the chatbot answers,
SRQ3 (new post-hoc H3.1-H3.3) and invariant I4. H1a-H3c stay reproducible on their own
rules, pinned explicitly, and nothing operational builds on them.

## Scope
1. Config defaults flip; every pre-registered experiment pins the old rules
   (`engine.pin_preregistered`); fixture regression snapshot unchanged (now incl. H21/H22).
2. I4 verifies the prototype's answers (official question set + `eval/examples.jsonl`) with
   the app's settings.
3. `llm.rules: preregistered | revised`; revised prompts (official minimum, buffer,
   evidence ranges), `eval/questions_llm_revised.jsonl` (`make questions-llm`),
   `slurm/run_llm_revised.sbatch`, outputs in `data/interim/llm_revised/`.
4. `evaluation/srq3_revised.py`: H31, H32, H33 (paper H3.1-H3.3), ablation rows, export macros.
5. App chatbot view: only the revised (Batch G) answers.
6. D-034, methods, llm.md, REALDATA_RUNS Batch G.

## Acceptance criteria
- [x] Defaults are the revised rules; the regression snapshot (H1a-H3c, H11, H21, H22, their
      ablation rows) is identical on the fixture.
- [x] Preregistered prompts are byte-identical to the golden taken before the change; revised
      prompts contain the official minimum and the evidence ranges.
- [x] `eval/questions_llm_revised.jsonl` has 120 + 2 questions, stratified by hub and buffer,
      deterministic, with both examples exactly as in `eval/examples.jsonl`.
- [x] H31-H33 verdict rules at constructed points; checkers use the revised values; questions
      without a prompt are excluded from both conditions and counted.
- [x] The app chatbot view never reads `data/interim/llm/`.
- [x] I4 passes on the fixture with the new scope; the example rule is tested.
- [x] `make check` and `make eval-sample` green.
