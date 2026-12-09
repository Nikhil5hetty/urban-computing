---
id: UC-076
title: "SRQ2 realignment: official transfer times, post-hoc hypotheses H2.1 and H2.2 (D-033)"
epic: evaluation
milestone: M4
status: done
owner: nikhil
estimate_h: 8
depends_on: [UC-051, UC-054, UC-075]   # hard: SRQ2 experiment, ablations, H11 merged
soft_depends_on: []
agent: none                    # one interactive session; paths cross both agent lanes (D-020)
touches: [Makefile, app/data.py, app/main.py, config/study.yaml, docs/REALDATA_RUNS.md,
          docs/data.md, docs/decisions.md, docs/methods.md, eval/hypotheses.yaml,
          scripts/build_transfer_times.py, scripts/export_paper_numbers.py,
          scripts/make_questions.py, src/urban_computing/assistant/contract.py,
          src/urban_computing/assistant/engine.py, src/urban_computing/assistant/render.py,
          src/urban_computing/assistant/transfer.py, src/urban_computing/data/download.py,
          src/urban_computing/data/transfer_times.py,
          src/urban_computing/evaluation/invariants.py,
          src/urban_computing/evaluation/questions.py,
          src/urban_computing/evaluation/registry.py, src/urban_computing/evaluation/srq2.py,
          src/urban_computing/evaluation/srq2_official.py,
          src/urban_computing/evaluation/srq3.py, src/urban_computing/llm/runner.py,
          tests/fixtures/regression/sample_before_d033.json, tests/make_regression_snapshot.py,
          tests/test_export_numbers.py, tests/test_interfaces.py, tests/test_pins.py,
          tests/test_questions_official.py, tests/test_regression_snapshot.py,
          tests/test_repo_contract.py, tests/test_srq2_official.py, tests/test_transfer.py,
          tests/test_transfer_times.py, tickets/UC-076-srq2-official-transfer-times.md]
realdata: true
---

## Goal
Realign SRQ2 with the official timetable. The HRDF timetable 2026 sets a minimum transfer
time per hub (Zürich HB 7, Bern 6, Olten 5 min, `UMSTEIGB`) plus more specific line,
operator and trip-pair rules; SRQ2 so far subtracts a fixed 2 min (D-009). Add the post-hoc
hypotheses H2.1 (`H21`) and H2.2 (`H22`) on the official rule. H2a, H2b, SRQ3, I4 and every
existing ablation stay on the fixed 2-minute rule, pinned explicitly (Batch C prompts were
built with it).

## Context
- docs/decisions.md D-033; docs/methods.md §5.2.
- Transfer-times check (9 Dec 2026): 28 % of reconstructed pairs have a planned gap below
  the hub minimum; margins 3 and 4 min lie below every hub's minimum.
- H21/H22 are post hoc: defined after the H2a/H2b results, before the official-rule run (Batch F).

## Outputs
- `data/processed/transfer_times.json`, `hrdf_hub_trips.parquet`, `hub_journeys.parquet`
  (`make data-transfer-times`)
- `eval/questions_official.jsonl` (`make questions-official`)
- `results.json` `hypotheses.H21`, `hypotheses.H22`; tables `srq2_official_cells`,
  `srq2_official_sensitivity`, `srq2_official_pairs`
- paper macros `\Htwoone…`, `\Htwotwo…` (no paper text changed)

## Acceptance criteria
- [x] Regression snapshot of H1a–H3c, H11, baseline and ablation rows taken before any edit
- [x] HRDF parsers follow the HAFAS Rohdatenformat 5.40.41 column layout; separators checked
- [x] Pinned download (URL + sha256); a wrong file is rejected; a manual copy is accepted
- [x] Required minimum per pair follows the norm's precedence; 999 = not offered
- [x] UMSTEIGZ, UMSTEIGV and the operator part of UMSTEIGL applied wherever the SJYID match
      is exact (PM review: no 95 % gate; the rate only sets "applied" / "partly applied")
- [x] T_cell from a line/operator rule when the question names both lines, else UMSTEIGB
- [x] Official engine rule (main path and fallback), below-minimum flag and sentence
- [x] Pairs with T_pair > margin are not used (counted); pairs with T_pair < T_cell stay in
- [x] `srq2_official_pairs` reports the share of offered pairs set by line / operator rules
- [x] App: official rule by default, minimum by the slider, rule label in every view
- [x] SRQ3, H2a, H2b, I4 and existing ablations use 2 min even with `transfer_rule: official`
- [x] `eval/questions.jsonl` byte-identical; official questions have margins T_cell + b
- [x] H21/H22 appended (post hoc); verdict rules as H2a/H2b
- [x] `make check` and `make eval-sample` green

## Tests
Fixture only: tests/test_transfer_times.py, tests/test_transfer.py, tests/test_pins.py,
tests/test_questions_official.py, tests/test_srq2_official.py,
tests/test_regression_snapshot.py; updates in tests/test_interfaces.py,
tests/test_repo_contract.py, tests/test_export_numbers.py.

## Notes / pitfalls
- `owner: nikhil`, `agent: none`: the change crosses the Claude and Codex lanes.
- Do not run `make ablations` after `make eval` (#78).
