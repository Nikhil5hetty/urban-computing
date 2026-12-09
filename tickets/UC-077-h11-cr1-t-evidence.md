---
id: UC-077
title: "H1.1 evidence check: CR1 with t instead of the Wilson hull (D-032 revision R2)"
epic: evaluation
milestone: M4
status: done
owner: nikhil
estimate_h: 3
depends_on: [UC-075]           # hard: H11, evidence module and ablations are merged
soft_depends_on: []
agent: none                    # one interactive session; paths cross both agent lanes (D-020)
touches: [config/study.yaml, eval/hypotheses.yaml, docs/decisions.md, docs/methods.md,
          src/urban_computing/fuzzy/evidence.py,
          src/urban_computing/evaluation/srq1_h11.py,
          src/urban_computing/evaluation/ablations.py, scripts/export_paper_numbers.py,
          tests/test_evidence.py, tests/test_srq1_h11.py, tests/test_export_numbers.py,
          tests/fixtures/regression/sample_before_d033.json, tests/make_regression_snapshot.py,
          tickets/UC-077-h11-cr1-t-evidence.md]
realdata: true
---

## Goal
Replace H1.1's evidence interval (hull of CR1 with z and Wilson with G trials) by a
cluster-robust interval: CR1 with Student t (G − 1 degrees of freedom), with a
Clopper–Pearson guard (n rows) when the CR1 standard error is zero. Decided by Nikhil on
9 Dec 2026 **after** the Batch E real-data run (post hoc, D-032 revision R2). The decision
thresholds do not change. The registered Wilson-hull result is still computed in the same
run and reported next to the new one.

## Context
- Batch E (PR #87): H11 0.742 [0.717, 0.767], supported (wilson_hull, train-run clusters);
  the `evidence_cluster` = operating_day ablation gave 0.013 (not supported).
- Read-only diagnosis (UBELIX job 24762825): the hull gave the same holding counts as Wilson
  alone for both clusterings; with day clusters (G ≤ 14) Wilson's upper bound is ≥ 0.215
  even at p̂ = 0, so no "few" summary can pass. CR1 with t: 0.899 (train runs), 0.802 (days),
  computed without the guard.
- docs/decisions.md D-032 (revision R2); docs/methods.md §4.1.

## Outputs
- `mining.evidence_interval: cr1_t` (new key; `wilson_hull` = the registered rule)
- `results.json` `hypotheses.H11` from `cr1_t`; `details.registered_wilson_hull` (point,
  bootstrap CI, verdict, n_valid, n_hold under the registered rule)
- `results/tables/srq1_h11_interval_diagnostic.csv` (descriptive, no verdict)
- `srq1_h11_summaries.csv` gains `zero_variation` and `holds_wilson_hull`
- ablation row `evidence_interval` / `wilson_hull` for H11
- paper macros `\HoneoneWilsonHull…` (no paper text changed)

## Acceptance criteria
- [x] `cr1_t` matches a hand-computed example (SE, t quantile, interval)
- [x] Zero-variation guard = Clopper–Pearson with n rows: few rows fail, many rows pass
- [x] 14 similar day clusters: `cr1_t` passes a "few" summary that `wilson_hull` fails
- [x] `wilson_hull` reproduces the UC-075 H11 value on the fixture
- [x] Diagnostic (a) equals `details.registered_wilson_hull.point`
- [x] H1a–H3c, the baseline and every non-H11 ablation row unchanged on the fixture
- [x] Thresholds in eval/hypotheses.yaml unchanged (comment only)
- [x] `make check` and `make eval-sample` green

## Tests
tests/test_evidence.py, tests/test_srq1_h11.py, tests/test_export_numbers.py (fixture only).

## Notes / pitfalls
- UC-076 (PR #88) merged first, so this ticket updated only the H11 entries of its
  regression snapshot (hypotheses.H11, srq1_h11_summaries, H11 ablation rows).
- Real numbers come from Batch F (after UC-076 and this ticket are merged). Do not run
  `make ablations` after `make eval` (#78).
