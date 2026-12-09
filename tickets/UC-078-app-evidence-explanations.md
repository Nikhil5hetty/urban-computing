---
id: UC-078
title: "App explanation sentences follow H1.1 (evidence rule); Batch F reporting (follow-up to UC-077)"
epic: evaluation
milestone: M4
status: done
owner: nikhil
estimate_h: 4
depends_on: [UC-076, UC-077]   # hard: official transfer rule and the H1.1 CR1-t evidence check
soft_depends_on: []
agent: none                    # one interactive session; paths cross both agent lanes (D-020)
touches: [app/main.py, config/study.yaml, docs/REALDATA_RUNS.md, docs/decisions.md,
          docs/methods.md, src/urban_computing/assistant/contract.py,
          src/urban_computing/assistant/engine.py, src/urban_computing/assistant/render.py,
          src/urban_computing/evaluation/invariants.py,
          src/urban_computing/evaluation/srq1_h11.py, src/urban_computing/evaluation/srq2.py,
          src/urban_computing/evaluation/srq2_official.py,
          src/urban_computing/evaluation/srq3.py, src/urban_computing/llm/runner.py,
          tests/fixtures/regression/qc_answers_before_uc078.json,
          tests/make_qc_answer_golden.py, tests/test_app_smoke.py,
          tests/test_explanation_evidence.py,
          tests/test_interfaces.py, tests/test_pins.py, tests/test_srq1_h11.py,
          tests/test_srq2_official.py, tickets/UC-078-app-evidence-explanations.md]
realdata: true
---

## Goal
The app's extra explanation sentences follow H1.1: `assistant.explanation_rule: evidence`
keeps a mined summary only if it is valid and passes the H1.1 evidence check (same function
and settings as H11) and ranks by v_low. The default stays `qc`; SRQ3, the language-model
prompt builder, I4 and every experiment are pinned to `qc` (D-032 R2). Batch F reports the
SJYID match rate per operator and the operator-rule share; the H1.1 interval diagnostic
splits the zero-SE fallback by p̂.

## Context
- docs/decisions.md D-029, D-032 (R2), D-033; docs/methods.md §4.1, §5.
- Follow-up to UC-077 (PR #89).

## Outputs
- app answer view on the evidence rule (sentences with their evidence range)
- `srq2_official_pairs` rows `match_rate` and `operator_rule_share`
- `srq1_h11_interval_diagnostic` zero-variation split

## Acceptance criteria
- [x] Golden `qc` answers taken before any edit; `qc` output unchanged
- [x] `evidence` keeps only valid summaries passing the H1.1 check, ranked by v_low, at most 3
- [x] `verify_answer` verifies evidence answers (truth, interval, pass status, selection)
- [x] SRQ3, the prompt builder, I4, H2a/H2b, H21/H22 pinned to `qc`
- [x] App answer view: evidence range per sentence and the H1.1 note
- [x] Batch F: per-operator match rates (long format) and operator-rule share; F5 updated
- [x] Zero-SE fallback split by p̂ ∈ {0, 1} vs other
- [x] Regression snapshot (incl. H11) unchanged; `make check` and `make eval-sample` green

## Tests
Fixture only: tests/test_explanation_evidence.py (evidence rule, qc golden, verify,
view model), tests/test_pins.py (qc / fixed pins with `evidence` and `official` set),
tests/test_srq1_h11.py (zero-SE split), tests/test_srq2_official.py (long-format rows),
tests/test_interfaces.py (contract), tests/test_app_smoke.py (Streamlit AppTest on the
fixture), tests/test_regression_snapshot.py (unchanged, green).

## Notes / pitfalls
- `owner: nikhil`, `agent: none`: the change crosses the Claude and Codex lanes.
- Do not run `make ablations` after `make eval` (#78).
