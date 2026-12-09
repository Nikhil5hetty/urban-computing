---
id: UC-075
title: "SRQ1 revision: citizen-relative quality, new post-hoc hypothesis H1.1 (D-032)"
epic: evaluation
milestone: M4
status: in-progress
owner: nikhil
estimate_h: 4
depends_on: [UC-050, UC-054]   # hard: SRQ1 experiment and ablations are merged
soft_depends_on: []
agent: none                    # one interactive session; paths cross both agent lanes (D-020)
touches: [eval/hypotheses.yaml, config/study.yaml, docs/decisions.md, docs/methods.md,
          docs/REALDATA_RUNS.md, src/urban_computing/fuzzy/evidence.py,
          src/urban_computing/evaluation/srq1_h11.py,
          src/urban_computing/evaluation/registry.py,
          src/urban_computing/evaluation/ablations.py, scripts/export_paper_numbers.py,
          tests/test_evidence.py, tests/test_srq1_h11.py, tests/test_repo_contract.py,
          tests/test_export_numbers.py, tickets/UC-075-srq1-h11-citizen-relative-quality.md]
realdata: true
---

## Goal
Ask SRQ1's question ("is the answer about my trip?") with a measure that can fail or
pass on the data. H1a (pre-registered) is uninformative: coverage is computed against
the whole network, so i_C ≤ |R| / n_network, and every restriction below
(r1 + r2)/2 = 8.5 % of all network arrivals fails C ≥ 0.5 whatever the data. H1.1
(id `H11`) measures relevance within the passenger's own line (Option A) and requires
each summary to stay valid over the 95 % CI of its fuzzy proportion (Option B).
Decision D-032. H1a–H1c stay unchanged.

## Context
- docs/decisions.md D-032; docs/methods.md §4.1.
- H1a result on real data (5 Dec 2026): 2,114 of 2,154 valid restricted summaries fail
  coverage (98 %), lines 1,583 of 1,583.
- H11 is post hoc: defined after the H1a result, before the rerun (Batch E).

## Outputs
- `results.json` `hypotheses.H11` (point, bootstrap CI, verdict, details)
- `results/tables/srq1_h11_summaries.csv` (one row per valid summary)
- `results/tables/srq1_h11_runtime.csv` (runtime kept out of results.json, AGENTS §4.6)
- ablation rows for H11 in `ablations.csv` (beta, coverage_r2, delay_breakpoints,
  evidence_ci_level 0.90 / 0.99)
- paper macros `\Honeone…` (no paper text changed)

## Acceptance criteria
- [ ] H11 entry appended to eval/hypotheses.yaml; every existing entry byte-identical
- [ ] `mining.evidence_ci_level: 0.95` added; nothing else in config changed
- [ ] Coverage is segment-relative (line key = operator, product, line)
- [ ] Evidence = hull of CR1 cluster-robust and Wilson intervals, clusters = train runs
- [ ] v_low equals the grid minimum of μ_Q over [lo, hi] (< 1e-9)
- [ ] Structural cases (|R| / n_segment < (r1 + r2)/2) counted and never hold
- [ ] Verdict rules give supported / not_supported / inconclusive at constructed points
- [ ] H1a, H1b, H1c, baseline_pincay and existing ablation rows unchanged on the fixture
- [ ] Cluster bootstrap CI over line keys, deterministic for a fixed seed
- [ ] `make check` and `make eval-sample` green

## Tests
tests/test_evidence.py, tests/test_srq1_h11.py (fixture only).

## Notes / pitfalls
- `owner: nikhil`, `agent: none`: the change crosses the Claude and Codex lanes, which
  tests/test_lanes.py enforces only for agent tickets.
- Do not run `make ablations` after `make eval` (#78).
