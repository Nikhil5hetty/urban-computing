---
id: UC-084
title: "Slides: one system on the revised rules (D-032, D-033, D-034)"
epic: paper
milestone: M4
status: done
owner: nikhil
estimate_h: 3
depends_on: [UC-073, UC-082, UC-083]   # hard: slide deck, SRQ3 macros, range format
soft_depends_on: []
agent: none                    # one interactive session (D-020)
touches: [slides/main.tex, slides/README.md, tickets/UC-084-slides-revised-narrative.md]
realdata: false
---

## Goal
Rewrite the slide narrative (not the paper text, which comes later) as one system on the
revised rules: the official minimum transfer time (D-033), sentences shown only if the data
backs them, with their range (D-032, UC-078), and the language-model audit on the same rules
(D-034). The pre-registered hypotheses appear only as "where we started and what we fixed".
Decided by Nikhil on 10 Dec 2026.

## Acceptance criteria
- [x] Same frame order and style, about the same number of frames: the citizen's question
      and the official view use the `\Example…` macros (Bern IR35, evening peak, official
      minimum + 1 min; badge, official verdict, sentences with ranges; the 4-min "not
      offered" flag); the two rules in "Why Computing with Words?" and "The assistant";
      study design with pre-registered and revised (post hoc, D-ids); SRQ1 H1.1, SRQ2
      H2.1/H2.2 with `h21_buffer_flips.pdf`, SRQ3 H3.1-H3.3 with the `\SrqthreeRevised…`
      shares; "Pre-registered → revised" table (Batch C not-checkable shares only there);
      Demo with the three screenshots; limitations; take-aways.
- [x] Every number from a macro; verdicts from the verdict macros; I6 on the slides passes.
- [x] Claim-checking wording of UC-082 in every frame (checkable claims checked, causal
      ones marked as not checkable).
- [x] The deck builds with tectonic: no undefined macros or references.
