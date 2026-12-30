# Installation (prototype)

Swiss public-transport assistant: Streamlit prototype. These steps go from a clean
machine to the running app on **synthetic sample data**, in five commands. Both views work on
the sample. Real data needs the data pipeline first (see below).

Requirements: macOS, Linux or Windows (WSL) with `git` and an internet connection. Nothing
else: `uv` installs a suitable Python (≥ 3.11) and all packages.

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh          # 1. install uv (or: brew install uv)
git clone https://github.com/Nikhil5hetty/urban-computing.git   # 2. get the code
cd urban-computing                                         # 3.
uv sync                                                    # 4. Python + packages (pinned by uv.lock)
uv run streamlit run app/main.py -- --sample               # 5. start the app on the sample data
```

Step 5 prints a local URL (default http://localhost:8501); open it in a browser. The yellow
banner "Synthetic sample data, not real measurements." confirms the sample mode. Stop the app
with `Ctrl+C`.

What to try on the sample (`app/sample.py`, built in memory at start-up; invented stations and
trains, nothing to download):

- **Strict vs fuzzy connection:** the example search Musterdorf → Beispielstadt from 07:00 is
  filled in; press **Search**. Any travel date from today on works. The list shows a safe change
  (07:05), one that is at risk but safe under the strict rule (08:05), a risky one with a
  cancelled day and a plan B (09:05), a direct train and, on weekdays, a train with too little
  history. Open a card to see the reason and the calculation.
- **Strict vs fuzzy punctuality:** choose *Line, station, time, days* and the line R5: about
  half of its arrivals are on time, which the network-wide sentence hides.

This sample is not used for any result of the paper; `make reproduce-sample` runs on the test
fixture `tests/fixtures/ist_sample/` instead.

## Real data

Build the app's own data window with `make app-data END=2026-12-11` (tens of gigabytes; without
`END` it ends on the newest published day), or use the study's tables from `make data`
(`docs/REPRODUCE.md`). `uv run python scripts/app_update.py --skip-days` adds the newest
timetable, for travel dates from 13 December 2026. Then start the app without `--sample`:

```bash
uv run streamlit run app/main.py
```

## Screenshots

Both sets need Google Chrome. The figures of the paper come from the app's real data window
(see "Real data" above; refresh its settings with `make app-config END=2026-12-11`):

```bash
uv run streamlit run app/main.py --server.headless true --server.port 8599 \
    --theme.base light --client.toolbarMode minimal &
uv run python app/screenshots.py --url http://localhost:8599 \
    --to "Basel SBB" --date 2027-01-13
```

writes `paper/figures/app_explore.png` and `paper/figures/app_demo_trip.png`. The travel date
must be today or later. The first search on the real data can take several minutes.

The full-page views for docs/USER_MANUAL.md come from the sample data (stop the first app, or
use another port):

```bash
uv run streamlit run app/main.py --server.headless true --server.port 8599 \
    --theme.base light --client.toolbarMode minimal -- --sample &
uv run python app/screenshots.py --url http://localhost:8599 --set manual
```

writes `paper/figures/app_trip.png` and `paper/figures/app_about.png`.

## Troubleshooting

- `command not found: uv` after step 1: open a new terminal (the installer adds uv to the
  PATH of new shells).
- Port 8501 in use: add `--server.port 8502` before `--` in step 5.
- The app never calls a language model; every text comes from the fuzzy engine.
