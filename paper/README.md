# Paper: the final report (UC-110; earlier text by UC-070, UC-071, UC-072)

ACM `acmart`, two-column (`sigconf,nonacm`), author-year citations
(`\citestyle{acmauthoryear}`), Human-IST seminar guidelines. At most 8 pages before the
references, no appendix (D-046); structure after Pincay et al. (2021). Sections: intro,
background, method, results, discussion, conclusion, genai. The figures
`report_termsets.pdf` and `report_results.pdf` are drawn by `scripts/plot_report_figures.py`
(`make paper-numbers`); `figures/app_demo_trip.png` is the app's card for the demo trip.
Counts are typeset with `\cnt{...}` (thousands separators, "--" passed through).

## Build

```bash
make eval            # or: make eval-sample (synthetic fixture; the paper shows a red banner)
make example-answers # real data only: the app's answers to eval/examples.jsonl (UC-079)
make paper-numbers   # results/ -> paper/numbers.tex, paper/tables/*.tex and
                     # paper/figures/h21_buffer_flips.pdf, then checks I6 (paper + slides)
cd paper && latexmk -pdf main.tex          # TeX Live
cd paper && tectonic main.tex              # or Tectonic (downloads packages on first run)
```

`make paper-numbers` reads `results/results.json`, the tables in `results/tables/` and
`results/tables/example_answers.json`, and writes the generated tables (`h11_intervals`,
`h11_ablations`, `h21_flips`, `h21_buffers`, `h21c_flips`, `h21c_spare`, `srq2_pairs`, `baseline_pincay`,
`data_filters`, `slack_grace`) and the H2.1 and slack-grace figures (UC-095); all of them are gitignored, like `numbers.tex`.
**Real results must be complete:** the export refuses (exit 2) if any macro other than a
hypothesis field (Point, CI, P, Value; "--" there means "not applicable") would be "--", a
generated table would be a placeholder, or `example_answers.json` is missing, was made on
the sample, or belongs to other results (its `results_fingerprint` must equal the `meta`
git_sha, config_hash and timestamp of `results.json`). The message names what is missing
and the command that makes it. Sample results still export, with "--" and the banner.

Without any results yet: `uv run python scripts/export_paper_numbers.py --placeholder`
writes `numbers.tex` with every macro set to `--`, so the skeleton still compiles.
`numbers.tex` is generated and not committed. CI does not build the PDF (no TeX in CI);
the export and the I6 check are tested in `tests/test_export_numbers.py`.

## Numbers (invariant I6)

Every number in the paper comes from `results/results.json` through the macros in
`numbers.tex`. Macro names derive from the ids: digits are spelled out, so hypothesis `H1a`
gives `\HoneaPoint`, `\HoneaCI`, `\HoneaCILow`, `\HoneaCIHigh`, `\HoneaP`, `\HoneaValue`,
`\HoneaVerdict`; invariant `I3` gives `\IthreeStatus`. Provenance: `\ResultsGitSha`,
`\ResultsConfigHash`, `\ResultsSample`, `\ResultsBanner`; `\CILevel` ("95\%", from
`evaluation.alpha` in config/study.yaml).

`scripts/check_paper_numbers.py` (also run on `slides/` by the export) fails if a decimal number (`0.74`, `3,5`) or a percentage
(`52\%`, `52 percent`, `52 per cent`) appears in `paper/**/*.tex` outside `numbers.tex`
and `tables/` (comments ignored). Write measured values only through macros or generated
tables, and version numbers (models, libraries) through a macro or a table as well.

- **Numbers from cited literature** (e.g. the operator's published punctuality) are wrapped
  in `\citednum{...}` next to their citation; the checker skips them. Use it only for
  numbers that are not ours.
- **Plain integer counts** ("based on 38 trains", "120 questions") are *not* caught by the
  checker (integers also appear in years, section names and the "3-minute rule"). They must
  come from macros as well; reviewers flag hand-typed counts.

The export refuses to write numbers (exit 2) if any invariant in results.json failed, or
if real (non-sample) results have a verdict `blocked_by_invariant`, i.e. a required
invariant is missing or failed (docs/evaluation.md §2.2). Sample results from
`make eval-sample` still export, with the red banner.
