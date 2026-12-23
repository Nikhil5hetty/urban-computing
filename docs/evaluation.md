# Evaluation

How a result becomes a claim in the paper. Definitions: `eval/hypotheses.yaml`; formulas:
`docs/methods.md`; how the rules took their shape: `docs/DESIGN.md`.

## 1. Hypotheses and findings

The runner (`make eval`, `src/urban_computing/evaluation/run.py`) computes each hypothesis
and reports its estimate: point, 95 % interval or p, and the counts behind it. There are no
decision thresholds and no supported / not supported labels (D-048); the paper states what
the data show and how certain the estimate is. Each hypothesis has `status`: `reported`,
`blocked_by_invariant` or `not_run`.

| Id | Paper | Measure | Statistic |
|---|---|---|---|
| H11 | H1.1 masking | stable masking cases, with the number of compared pairs | count |
| H12 | H1.2 evidence check | share of valid line summaries that hold | proportion, 95 % percentile cluster bootstrap over lines (each sentence: CR1 Student-t over train runs) |
| H21 | H2.1 crisp vs fuzzy change rule | share of change patterns whose verdict flips | proportion, Wilson 95 % CI |
| H22 | H2.2 tight changes | flip rate (spare ≤ 1 min) − flip rate (spare ≥ 3 min) | Fisher exact test |

The four tests are reported as exploratory; there is no multiplicity correction.
Descriptive checks (not hypotheses) are reported next to them: the Wilson-hull interval for
H1.2, the soft-edge widths ½ and 2 min and other cut points for H2.1, cancelled days counted
as missed, and the train view (crisp share of late feeder arrivals).

## 2. Invariants (correctness gates)

All must pass before a hypothesis result is reported. If one fails, `results/REPORT.md` says
so at the top, the hypotheses have status `blocked_by_invariant`, and real numbers are not
exported.

| Id | Gate |
|---|---|
| I1 | truth engine = analytical values on synthetic data (< 1e-9) |
| I2 | NumPy engine = Simpful membership (< 1e-6) |
| I3 | raw checksums = data/MANIFEST.json |
| I4 | every SRQ2 change pattern, answered by the app's code, states the study's p_miss and verdict, and the verifier recomputes it |
| I5 | crisp punctual share of REAL train arrivals ∈ [0.80, 0.99] (sanity; fails on the synthetic fixture by design) |
| I6 | every number in paper/ comes from results.json via numbers.tex |

## 3. What the paper may claim

- Only estimates from results.json, with their intervals and n; no verdict labels.
- "Faithful explanations" only if I4 passes.
- No claims about user understanding beyond the small user survey reported in the paper.
- The Pincay et al. (2021) configuration is a methodological baseline, not a reproduction of
  their numbers.

## 4. Reproducibility and tests

- `make check`: lint and tests, offline. `tests/test_regression_snapshot.py` compares the
  sample run with a committed snapshot.
- `make reproduce-sample` runs the whole pipeline on the synthetic fixture in `build/sample/`
  (CI runs `make eval-sample paper-numbers`).
- `make reproduce` on the same data, config and seed gives the same results.json except
  `meta.timestamp` and `meta.git_sha` (docs/REPRODUCE.md).
