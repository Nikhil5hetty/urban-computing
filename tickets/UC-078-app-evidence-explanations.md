---
id: UC-078
title: "App explanation sentences follow H1.1 (evidence rule); Batch F reporting (follow-up to UC-077)"
epic: evaluation
milestone: M4
status: in-progress
owner: nikhil
estimate_h: 4
depends_on: [UC-076, UC-077]   # hard: official transfer rule and the H1.1 CR1-t evidence check
soft_depends_on: []
agent: none                    # one interactive session; paths cross both agent lanes (D-020)
touches: [tickets/UC-078-app-evidence-explanations.md, tests/make_qc_answer_golden.py,
          tests/fixtures/regression/qc_answers_before_uc078.json]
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
- [ ] Golden `qc` answers taken before any edit; `qc` output unchanged
- [ ] `evidence` keeps only valid summaries passing the H1.1 check, ranked by v_low, at most 3
- [ ] `verify_answer` verifies evidence answers (truth, interval, pass status, selection)
- [ ] SRQ3, the prompt builder, I4, H2a/H2b, H21/H22 pinned to `qc`
- [ ] App answer view: evidence range per sentence and the H1.1 note
- [ ] Batch F: per-operator match rates (long format) and operator-rule share; F5 updated
- [ ] Zero-SE fallback split by p̂ ∈ {0, 1} vs other
- [ ] Regression snapshot (incl. H11) unchanged; `make check` and `make eval-sample` green

## Tests
Fixture only; see the PR.

## Notes / pitfalls
- `owner: nikhil`, `agent: none`: the change crosses the Claude and Codex lanes.
- Do not run `make ablations` after `make eval` (#78).
