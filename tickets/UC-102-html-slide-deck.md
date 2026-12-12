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
full width (decided 12 Dec 2026).

The Beamer deck (`slides/main.tex`) stays as it is; it remains the PDF of record until the
HTML deck has a PDF export.

## Storyline (about 480 s)
| # | Slide | ~s |
|---|---|---|
| 0 | Title, train animation | 10 |
| 1 | The problem: the commuter's question, officially punctual vs my change, chatbots; "same delay, different journeys" animation | 45 |
| 2 | Two answers disagree: official view vs my trip | 45 |
| 3 | Why Computing with Words: quantifier curves, one truth gives verdict and "why" | 60 |
| 4 | The system: data → connections → official minimum → fuzzy truth → answer; LLM audit | 40 |
| 5 | SRQ1: is the answer about my trip? | 50 |
| 6 | SRQ2: at risk for whom? (flip chart by buffer) | 60 |
| 7 | SRQ3: can I trust the chatbot? | 60 |
| 8 | Demo (recorded clip, screenshots as fallback) | 60 |
| 9 | Take-aways, limitations in one line, questions | 40 |
| B | Backup for Q&A: pre-registered → revised, study design and invariants, limitations | – |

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
