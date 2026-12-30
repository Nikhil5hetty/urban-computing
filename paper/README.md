# Paper: the final report

ACM `acmart`, two-column (`sigconf,nonacm`), author-year citations, Human-IST seminar
guidelines (16-30 pages, everything included): 19-20 pages with references and appendices
(D-049). Sections: introduction, background, method, prototype, results, discussion,
conclusion, GenAI declaration, and appendices for installation, user manual and
reproduction (`sections/`).

## Build

```bash
make reproduce-sample   # synthetic fixture -> main.pdf with a red "sample" banner
make reproduce          # real data (docs/REPRODUCE.md)
# or, once results/ exists:
make paper-numbers      # results/ -> numbers.tex, tables/*.tex, figures/report_*.pdf; checks I6
make paper              # cd paper && tectonic main.tex   (or: latexmk -pdf main.tex)
```

`numbers.tex`, `tables/*.tex` and `figures/report_*.pdf` are generated and not committed.
`figures/app_*.png` are screenshots of the prototype (`app/screenshots.py`). Without any results,
`uv run python scripts/export_paper_numbers.py --placeholder` sets every macro to `--` so
the text still compiles.

The export refuses to write real numbers (exit 2) if an invariant failed or a number the
paper needs is missing; the message names what is missing. Sample results always export,
with the banner.

## Numbers (invariant I6)

Every number comes from `results/results.json` through macros in `numbers.tex`. Macro names
derive from the ids with digits spelled out: hypothesis `H21` gives `\HtwoonePoint`,
`\HtwooneCI`, `\HtwooneCIPct`, `\HtwooneVerdict`, ...; invariant `I4` gives `\IfourStatus`.
Provenance: `\ResultsGitSha`, `\ResultsConfigHash`, `\ResultsSample`, `\ResultsBanner`;
`\CILevel` from `evaluation.alpha`.

`scripts/check_paper_numbers.py` fails if a decimal number (`0.74`, `3,5`) or a percentage
(`52\%`, `52 percent`) appears in `paper/**/*.tex` outside `numbers.tex` and `tables/`
(comments ignored).

- **Software and model versions** are wrapped in `\toolversion{...}` (e.g. the GenAI declaration).
- **Numbers from cited literature** are wrapped in `\citednum{...}` next to their citation;
  the checker skips them.
- **Plain integer counts** ("based on 38 trains") are not caught by the checker (integers
  also appear in years and the "3-minute rule"). They must come from macros as well.
