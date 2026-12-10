---
id: UC-083
title: "Evidence ranges: one decimal below 1 % (app answer view and example macros)"
epic: prototype
milestone: M4
status: done
owner: nikhil
estimate_h: 1
depends_on: [UC-078, UC-079]   # hard: evidence captions in the app, example-answer macros
soft_depends_on: []
agent: none                    # one interactive session; paths cross agent lanes (D-020)
touches: [src/urban_computing/assistant/render.py, src/urban_computing/llm/prompts.py,
          scripts/export_paper_numbers.py, docs/methods.md, tests/test_render.py,
          tests/test_app_smoke.py, tests/test_export_numbers.py,
          tickets/UC-083-evidence-range-format.md]
realdata: false
---

## Goal
Evidence ranges round both bounds to integer percent, so 0.66–0.86 % is shown as
"range 1–1 %" (Batch G, example sentence "few of the arrivals at Bern are very late"). Rule
(Nikhil, 10 Dec 2026): each bound with one decimal if it is below 1 %, otherwise as an integer
("0.7–0.9 %", "3–9 %", "0.4–2 %"); an exact 0 as "0" ("0–14 %", Nikhil, 10 Dec 2026), with one function wherever a range is shown: the app's
answer view (`render.answer_view_model`) and the paper's `\Example…Range` macros. Needed
before the G8 screenshots.

## Acceptance criteria
- [x] `render.percent_range` formats the three examples above and an exact 0 as "0"; `answer_view_model`
      (evidence_text, evidence_caption) and `export_paper_numbers` (`\Example…Range`, "--" as
      the dash) use it (tests; I6 passes).
- [x] The app smoke test accepts only the new format and sees a one-decimal bound on the
      fixture.
- [x] The language-model prompts keep the integer format that Batch G was answered with
      (frozen formatter in `llm/prompts.py`, test), so the revised prompts stay byte-identical.
- [x] `make check` green.
