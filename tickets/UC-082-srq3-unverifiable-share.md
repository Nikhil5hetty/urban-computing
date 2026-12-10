---
id: UC-082
title: "SRQ3 slide: unverifiable-claim share per condition (macros) and what the checker checks"
epic: paper
milestone: M4
status: done
owner: nikhil
estimate_h: 1
depends_on: [UC-079, UC-080]   # hard: paper-number export, srq3(_revised)_breakdown tables
soft_depends_on: []
agent: none                    # one interactive session; paths cross agent lanes (D-020)
touches: [scripts/export_paper_numbers.py, tests/test_export_numbers.py, slides/main.tex,
          tickets/UC-082-srq3-unverifiable-share.md]
realdata: false
---

## Goal
The SRQ3 slide reports false shares "of checkable claims" but not how many claims could not
be checked, which reads as if every chatbot claim were verified. Decided by Nikhil
(10 Dec 2026): the SRQ3 frame states the unverifiable-claim share per prompt condition and
the sentence "claims that can be checked are checked; causal claims are marked as not
checkable", and does not claim that every chatbot claim is verified.

## Acceptance criteria
- [x] `make paper-numbers` exports the unverifiable-claim share and counts per condition
      (stats_only, fuzzy_grounded), pooled over temperatures and seeds, from
      `results/tables/srq3_breakdown.csv` (Batch C, the H3a-H3c runs) and
      `results/tables/srq3_revised_breakdown.csv` (Batch G, H3.1-H3.3); a real build refuses
      when either table is missing (test).
- [x] The slides' SRQ3 frame states both shares (Batch C macros, the frame reports H3a-H3c)
      and the sentence above; no wording that every chatbot claim is verified.
- [x] Slides use only defined macros and pass I6; `make check` green.
