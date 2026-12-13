---
id: UC-102
title: "Seminar talk as an HTML deck with train animations (8 min + 5 min Q&A)"
epic: paper
milestone: M4
status: in-progress
owner: nikhil
estimate_h: 6
depends_on: [UC-084]           # hard: narrative on the revised rules (D-032, D-033, D-034)
soft_depends_on: []
agent: none                    # one interactive session, slide by slide with Nikhil
touches: [slides/, tests/test_build_deck.py, tickets/UC-102-html-slide-deck.md,
          scripts/export_paper_numbers.py, tests/test_export_numbers.py]   # see Deviations
realdata: false
---

## Goal
The seminar talk is 8 minutes plus 5 minutes of questions. The Beamer deck of UC-084 has 13
text-heavy frames and cannot animate. Rebuild the talk as an HTML deck in `slides/deck/`:
one message per slide, contemporary design, SVG/CSS train animations that show the
mechanism (a feeder delay eating the transfer time), and a recorded app demo. Decided by
Nikhil on 12 Dec 2026 (format "HTML deck", storyline below, recorded demo). Look: the
Swiss railway website style (public Lyne design tokens, no logo or operator name, rule 8).
Layout of slides 1-9: 70 % words on the left, 30 % animation on the right; the title slide is
full width (decided 12 Dec 2026). Exception, slide 1 (background and motivation): three words
on the left (30 %), the looping animation on the right (70 %) and a footer of linked sources
(decided 12 Dec 2026). Team: Nikhil Shetty and Rajeshwar Rao, Swiss Joint
Master of Science in Computer Science (JMCS); course facts from mcs.unibnf.ch. Logos of JMCS and
the universities of Bern, Neuchâtel and Fribourg in `slides/deck/img/` (from mcs.unibnf.ch).

The Beamer deck (`slides/main.tex`) stays as it is; it remains the PDF of record until the
HTML deck has a PDF export.

## Storyline (about 480 s)
| # | Slide | ~s |
|---|---|---|
| 0 | Title, minimal (no animation): team, course, JMCS and BeNeFri logos | 10 |
| 1 | Background and motivation: Punctual · Everyone · Missed; "same delay, five people" animation (looping); linked sources | 45 |
| 2 | Problem statement, full width: what the railway reports (SBB 2025, cited) vs one trip (illustration: punctual train, missed change, +30 min for me) | 25 |
| 3 | Research questions, plain: RQ and SRQ1-3, the app as the assistant (registered wording in the notes) | 15 |
| 4 | Background and related work: route map, five lines of work (paper/sections/related.tex) meet at our app; "no work we found combines…" | 40 |
| 5 | Design: the fuzzy model as a two-lane flowchart from the same data, official 3-minute rule (crisp) vs my view (encoder → engine → decoder); one number gives verdict and reason | 50 |
| 6 | Method: data (arrivals, connections at three hubs, official minimum transfer times) and how each SRQ is tested; pre-registered, no data from people | 40 |
| 7 | Results: hypothesis outcomes (TODO; from the 13-week run) | 30 |
| 8 | SRQ1: is the answer about my trip? (numbers pending the 13-week run) | 45 |
| 9 | SRQ2: at risk for whom? (numbers pending) | 45 |
| 10 | SRQ3: can a chatbot retell it faithfully? (TODO, UBELIX run pending) | 40 |
| 11 | Evaluation: usability and robustness (TODO; no user survey, D-004) | 30 |
| 12 | Limitations and future work (TODO) | 20 |
| 13 | Conclusion: the contribution and how it helps people (TODO) | 20 |
| 14 | Thank you and questions, then about 15 min of discussion (TODO) | 5 |
| B | Backup for Q&A: references (all sources, linked), pre-registered → revised, study design and invariants, limitations | – |

## Acceptance criteria
- [ ] `python3 slides/build_deck.py` fills `slides/deck/template.html` from
      `paper/numbers.tex` into `slides/deck/index.html` (build output, not committed);
      an unknown `{{Macro}}` fails the build.
- [ ] I6 for the deck: `python3 slides/build_deck.py --check` finds no decimal number or
      percentage in the template's visible text (all results come from macros).
- [ ] The deck runs offline from `index.html` (fonts in `slides/deck/fonts/`, OFL);
      keyboard and clicker navigation, step-wise builds, `#n` deep links,
      `prefers-reduced-motion` respected.
- [ ] Every slide of the storyline, with speaker notes; claim-checking wording of UC-082.
- [ ] Tests in `tests/test_build_deck.py`; `make check` green.

## Deviations
- `scripts/export_paper_numbers.py` (+ test): four more example macros for slide 2, what each
  verdict rests on: `\ExampleMainPMiss` (fuzzy share missed), `\ExampleMainNOwn`
  (observations behind the own sentence) and `\ExampleMainOfficialSentenceOne/Two` (and the
  same for the flag example). Read from `results/tables/example_answers.json`; no new data.
- Renumbered from UC-090 to UC-102: UC-090..UC-101 are taken on other branches.
- PowerPoint/Keynote deck in parallel (decided 12 Dec 2026, Nikhil presents from Keynote):
  `slides/pptx/build_pptx.py` (python-pptx 1.0.2 as a one-off `uv run --with`, nothing added
  to pyproject/uv.lock) and `slides/pptx/render_gifs.py` (animations from the HTML deck to
  GIF via headless Chrome). Helvetica Neue throughout (built into macOS). python-pptx does
  not list its notes master in presentation.xml; Keynote then rejects the file as "invalid
  format", so the builder registers it (`register_notes_master`). Checked by opening the
  file in Keynote 15.2.1 and exporting a PDF.
- Cited figures that are not results of this study (SBB's published 2025 punctuality on the
  problem slide) come from `slides/deck/facts.json` through `{{fact:Name}}`; each entry keeps
  its source URL and the date read, and the I6 check still forbids typed numbers.
  TODO(verify): the definition of SBB's connection punctuality (the footnote on
  reporting.sbb.ch could not be read; one passage of SBB's release gives 98.9 %, the
  statistics page 98.6 %).
