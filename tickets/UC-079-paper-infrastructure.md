---
id: UC-079
title: "Paper infrastructure for the final results: macros, generated tables, example answers, H2.1 figure, I6 on the slides"
epic: paper
milestone: M4
status: in-progress
owner: nikhil
estimate_h: 5
depends_on: [UC-076, UC-077, UC-078]   # hard: H2.1/H2.2, H1.1 CR1-t and the app's evidence rule
soft_depends_on: []
agent: none                    # one interactive session; paths cross both agent lanes (D-020)
touches: [scripts/export_paper_numbers.py, scripts/check_paper_numbers.py,
          scripts/example_answers.py, scripts/plot_h21_buffers.py, eval/examples.jsonl,
          app/data.py, app/main.py, Makefile, paper/.gitignore, paper/README.md,
          slides/main.tex, slides/README.md, tests/test_export_numbers.py,
          tests/test_example_answers.py, tickets/UC-079-paper-infrastructure.md]
realdata: false
---

## Goal
Build the machinery the paper and slide narrative needs once Batch G (D-034, the chatbot and
SRQ3 on the new rules) has run, without changing the narrative. The narrative follows after
Batch G: new hypotheses as the main results, the pre-registered ones in one short subsection
plus an appendix table.

## Scope
1. `scripts/export_paper_numbers.py`: macros and generated tables (`paper/tables/`) from
   `results/results.json` and `results/tables/*.csv` for H1.1 (by quantifier under CR1-t
   and the Wilson hull, the interval diagnostic, day clustering, zero-SE split, ablations,
   vocabulary gap by word), H2.1/H2.2 (flip matrix, flip rate per hub × buffer, T_cell per
   hub, pairs per hub, Bern match rates, RBS→RBS share, percentage-point differences), the
   config macro for Hudec's structural coverage bound, the Pincay baseline table and the
   example answers. A real (non-sample) build fails (exit 2) if any of these is missing
   ("--") or a generated table would be a placeholder; hypothesis fields where "--" means
   "not applicable" are exempt.
2. `eval/examples.jsonl` (the two example questions, defined once; UC-080 reads the same file)
   and `scripts/example_answers.py` (`make example-answers`, read-only): the app's answer for
   each, through the same `app_config` as the app, with a sample flag and a fingerprint of
   the results it belongs to; the export refuses a sample or mismatched example file in a
   real build.
3. `scripts/plot_h21_buffers.py`: flip rate against buffer per hub, fixed 2-min rule dashed,
   from `srq2_official_cells.csv`, run by `make paper-numbers`.
4. Invariant I6 also on `slides/` (numbers via `\input{../paper/numbers}` macros).
5. Read-only report on why SZU matches 0 % of its hub journeys at Zürich HB (PR only).

Out of scope: the paper and slide narrative, D-034, any experiment or result.

## Acceptance criteria
- [ ] Every new macro and table is tested on synthetic results in `tests/test_export_numbers.py`.
- [ ] A real build with a missing table source or a sample / mismatched example file exits 2.
- [ ] `make paper-numbers` on sample results still exports with the banner; `make check` green.
- [ ] `i6.check(ROOT / "slides") == []`; the paper and slides compile with no undefined macro.
