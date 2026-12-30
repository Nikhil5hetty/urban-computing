# urban-computing

**"At risk for whom?"** An explainable Swiss public-transport assistant built on fuzzy
linguistic summaries (Computing with Words).
Seminar Urban Computing, Human-IST, University of Fribourg, AS-2026.

A commuter asks whether their connection is reliable. The assistant answers with a decision
word (*safe / at risk / risky*) and explains it with quantified sentences ("On about half of
the days the change was missed") whose truth is computed from the open Swiss Ist-Daten. The
decision and the sentences come from the same truth computation.

## Research questions and hypotheses

**Main RQ.** Can fuzzy linguistic summaries tell passengers, in the journey planner
they use, whether their connection is reliable, and explain why?

| RQ | Question | Hypotheses |
|---|---|---|
| SRQ1 | *Is the answer about my trip?* | **H1.1** masking: network-wide sentences hide local differences. **H1.2** evidence check: the share of valid sentences about a passenger's own line that hold over the confidence interval of their proportion. |
| SRQ2 | *At risk for whom?* | **H2.1** crisp vs fuzzy change rule: the official crisp rule and the fuzzy rule give a different verdict for some changes; we measure the share. **H2.2** tight changes: whether they differ more often when the planned spare is small. |

Exact definitions and measures: [eval/hypotheses.yaml](eval/hypotheses.yaml). The study reports
each hypothesis as an estimate with its interval and n, not as a supported / not supported
verdict (docs/decisions.md D-048).
Formulas and sources: [docs/methods.md](docs/methods.md). How the study took this shape:
[docs/DESIGN.md](docs/DESIGN.md).

## Reproduce

```bash
make install             # needs uv, Python >= 3.11 and Tectonic (for the PDF)
make check               # lint + tests, offline
make reproduce-sample    # synthetic fixture, in build/sample/ -> build/sample/paper/main.pdf
make reproduce           # real data: download -> tables -> evaluation -> paper (about 57 GB raw)
```

Details, hardware and expected outputs: [docs/REPRODUCE.md](docs/REPRODUCE.md). On the
UBELIX cluster: `sbatch slurm/reproduce.sbatch`.

## Repository

```
eval/hypotheses.yaml     the two research questions, four hypotheses and six invariants
config/                  study parameters (study.yaml) and fuzzy words (vocabulary.yaml)
src/urban_computing/     data pipeline, fuzzy core, assistant, evaluation
scripts/                 command-line entry points used by the Makefile
app/                     Streamlit prototype (docs/INSTALL.md, docs/USER_MANUAL.md)
paper/                   final report (ACM acmart); every number comes from results.json
tests/                   pytest; tests/fixtures holds small synthetic data only
docs/                    methods, data, design history, reproduction
```

## Data source

Ist-Daten, HRDF timetable and service-point data: opentransportdata.swiss (open use, must
provide the source). No data is stored in this repository.

## Licence

The code is released under the [MIT licence](LICENSE). It does not cover the data, which stay
under the terms of opentransportdata.swiss.
