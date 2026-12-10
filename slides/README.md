# Seminar slides (UC-073, UC-084)

Beamer source of the seminar talk: one system on the revised rules (D-032, D-033, D-034);
the pre-registered hypotheses appear only on "Pre-registered → revised" (where we started and
what we fixed). Every result number comes from a macro of `../paper/numbers.tex`
(`\input{../paper/numbers}`), so build the paper numbers first; invariant I6 checks this deck
as well as the paper (UC-079). Verdicts come from the verdict macros, never typed.

    make paper-numbers                  # results/results.json -> paper/numbers.tex
    cd slides && tectonic main.tex      # or: latexmk -pdf main.tex

Inputs from `paper/` (real data): `numbers.tex`, `figures/h21_buffer_flips.pdf` (SRQ2) and
the screenshots `figures/app_answer.png`, `app_official.png`, `app_chatbot.png` (Demo) of
`app/screenshots.py`. The Demo frame crops only the parts that the fixed 1400 × 900 viewport
(scale 2) keeps in place: the sidebar, the right margin, the blank header and the lower part
of the page; retaken screenshots with the same script need no change here. The example
answer (Bern IR35, evening peak) comes from the `\Example…` macros
(`results/tables/example_answers.json`, `make example-answers`).

Claim-checking wording (UC-082): claims that can be checked are checked; causal claims are
marked as not checkable. No frame says that every chatbot claim is verified.

The PDF is a build output and is not committed.
