# Reproducing the results

Every number in the paper comes from `results/results.json`, which one command rebuilds from
the open data. There are two ways to run the pipeline.

| Command | Input | Output | Time |
|---|---|---|---|
| `make reproduce-sample` | synthetic fixture in `tests/fixtures/ist_sample/` | `build/sample/paper/main.pdf` with a red "sample" banner; your `results/` and `paper/numbers.tex` are not touched | about 1 min |
| `make reproduce` | Ist-Daten 12 Sep – 11 Dec 2026, downloaded and checksummed | `paper/main.pdf` with the study's numbers | about 25 min after the download (see below) |

## 1. Install

```bash
git clone https://github.com/Nikhil5hetty/urban-computing && cd urban-computing
make install      # uv sync --locked --extra dev (Python >= 3.11)
make check        # lint + tests, offline, about 1 min
```

Prerequisites: [uv](https://docs.astral.sh/uv/), Python ≥ 3.11 and, for the PDF,
[Tectonic](https://tectonic-typesetting.github.io/) (`brew install tectonic`; `make install`
does not install it). Any TeX distribution with `acmart` works too (`cd paper && latexmk -pdf main.tex`).

## 2. Sample run (no data needed)

```bash
make reproduce-sample   # copy to build/sample/, then eval-sample -> paper-numbers -> paper
```

This runs the same code as the real run on a small synthetic fixture and is what CI runs.
Invariant I5 (the punctuality share of real arrivals lies in [0.80, 0.99]) fails on the
fixture by design, so the hypothesis results are withheld (status `blocked_by_invariant`
in `build/sample/results/results.json`); this is expected, not an error. The PDF carries a red
banner. `tests/test_regression_snapshot.py` checks that the sample results equal the
committed snapshot `tests/fixtures/regression/sample_results.json`. The app's `--sample` mode
uses other synthetic data (`app/sample.py`), which enter no result.

## 3. Real run

```bash
make reproduce          # data -> eval -> paper-numbers -> paper
```

or step by step:

| Step | Command | Writes |
|---|---|---|
| Download | `make data-download` | `data/raw/` (about 57 GB) and `data/MANIFEST.json` |
| I3 checksums | `make data-verify` | – |
| Tables | `make data-ingest data-quality data-arrivals data-connections data-transfer-times` | `data/interim/`, `data/processed/`, `docs/data-quality.md` |
| Real-data tests | `make test-realdata` | – |
| Evaluation | `make eval` | `results/results.json`, `results/REPORT.md`, `results/tables/*.csv` |
| Paper numbers | `make paper-numbers` | `paper/numbers.tex`, `paper/tables/*.tex`, `paper/figures/report_*.pdf`; checks I6 |
| PDF | `make paper` | `paper/main.pdf` |

The study period comes from `config/study.yaml` (`data.period`). Files under `data/raw/` are
never changed by the code. The export refuses to write real numbers if an invariant fails
or a number the paper needs is missing.

### On UBELIX (University of Bern)

Compute nodes may not reach the data portal, so download on the login node first:

```bash
make data-download                    # login node
sbatch slurm/reproduce.sbatch         # 32 cores, 192 GB; verify -> tables -> eval -> numbers
# then copy results/ and paper/ back and run `make paper`
```

### Hardware and time

Measured on UBELIX `epyc2` (AMD EPYC 7742, 32 cores, job 26045316, 23 Dec 2026, commit
ff16b91), with the raw data already downloaded:

| Step | Wall time |
|---|---|
| verify (I3) | 1 min 50 s |
| ingest | 1 min 21 s |
| quality | 1 min 49 s |
| arrivals | 3 min 21 s |
| connections | 10 s |
| transfer times | 1 min 26 s |
| real-data tests | 2 min 27 s |
| evaluation | 12 min 2 s |
| paper numbers | 7 s |
| **total** | **24 min 38 s** |

## 4. What should match

- `results/results.json`: identical across runs on the same data, config and seed, except
  `meta.timestamp` and `meta.git_sha`.
- Invariants I1–I6 pass (`results/REPORT.md` lists them at the top).
- The service-point export is republished daily by the portal, so its checksum can differ
  from an earlier download; the pipeline reads only names, cantons and countries from it.

## 5. The prototype

The app has its own rolling 13-week data window (`make app-data`, `slurm/app_data.sbatch`);
it is not needed for the paper. See docs/INSTALL.md and docs/USER_MANUAL.md.
