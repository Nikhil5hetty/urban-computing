# Seminar slides (UC-073)

Beamer source of the seminar talk. Every result number comes from a macro of
`../paper/numbers.tex` (`\input{../paper/numbers}`), so build the paper numbers first;
invariant I6 checks this deck as well as the paper (UC-079). Screenshots come from
`paper/figures/` (real data).

    make paper-numbers                  # results/results.json -> paper/numbers.tex
    cd slides && tectonic main.tex      # or: latexmk -pdf main.tex

The PDF is a build output and is not committed.
