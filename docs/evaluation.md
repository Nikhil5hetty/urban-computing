# Evaluation

How a result becomes a claim in the paper. Definitions: `eval/hypotheses.yaml`; formulas:
`docs/methods.md`; how the rules took their shape: `docs/DESIGN.md`.

## 1. Hypotheses and verdicts

The runner (`make eval`, `src/urban_computing/evaluation/run.py`) computes each hypothesis
and applies its two rules from `eval/hypotheses.yaml`: `supported_if` → *supported*,
`not_supported_if` → *not supported*, neither → *inconclusive*.

| Id | Paper | Measure | Statistic |
|---|---|---|---|
| H11 | H1.1 masking | stable masking cases, with the number of compared pairs | count |
| H12 | H1.2 evidence check | share of valid line summaries that hold | proportion, 95 % cluster bootstrap over lines |
| H21 | H2.1 crisp vs fuzzy change rule | share of change patterns whose verdict flips | proportion, Wilson 95 % CI |
| H22 | H2.2 tight changes | flip rate (spare ≤ 1 min) − flip rate (spare ≥ 3 min) | Fisher exact test |

The four tests are reported as exploratory; there is no multiplicity correction.
Descriptive checks (not hypotheses) are reported next to them: the Wilson-hull interval for
H1.2, the soft-edge widths ½ and 2 min and other cut points for H2.1, cancelled days counted
as missed, and the train view (crisp share of late feeder arrivals).

## 2. Invariants (correctness gates)

All must pass before a verdict is reported. If one fails, `results/REPORT.md` says so at
the top, the hypotheses show *blocked by invariant*, and real numbers are not exported.

| Id | Gate |
|---|---|
| I1 | truth engine = analytical values on synthetic data (< 1e-9) |
| I2 | NumPy engine = Simpful membership (< 1e-6) |
| I3 | raw checksums = data/MANIFEST.json |
| I4 | every SRQ2 change pattern, answered by the app's code, states the study's p_miss and verdict, and the verifier recomputes it |
| I5 | crisp punctual share of REAL train arrivals ∈ [0.80, 0.99] (sanity; fails on the synthetic fixture by design) |
| I6 | every number in paper/ comes from results.json via numbers.tex |

## 3. What the paper may claim

- Only verdicts and estimates from results.json, with their intervals.
- "Faithful explanations" only if I4 passes.
- No claims about user understanding beyond the small user survey reported in the paper.
- The Pincay et al. (2021) configuration is a methodological baseline, not a reproduction of
  their numbers.

## 4. Reproducibility and tests

- `make check`: lint and tests, offline. `tests/test_regression_snapshot.py` compares the
  sample run with a committed snapshot.
- `make reproduce-sample` runs the whole pipeline on the synthetic fixture (also in CI).
- `make reproduce` on the same data, config and seed gives the same results.json except
  `meta.timestamp` and `meta.git_sha` (docs/REPRODUCE.md).
