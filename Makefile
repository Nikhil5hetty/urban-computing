# One entry point. `make reproduce` rebuilds every number of the paper from the open data;
# `make reproduce-sample` runs the same pipeline on the synthetic fixture (CI, < 2 min).
.PHONY: install check lint test test-realdata reproduce reproduce-sample data eval eval-sample \
	paper-numbers paper data-download data-verify data-ingest data-quality data-arrivals \
	data-connections data-transfer-times data-hub-tracks mine app-config app-data clean-results

install:
	uv sync --locked --extra dev

lint:
	uv run --locked --extra dev ruff check .
	uv run --locked --extra dev ruff format --check .

test:
	uv run --locked --extra dev pytest -m "not realdata and not gpu"

# Gate for every change: lint + tests (no network, no real data).
check: lint test

# Tests that need the downloaded Ist-Daten (local / UBELIX, never in CI).
test-realdata:
	uv run pytest -m realdata

# ---- Whole pipeline ---------------------------------------------------------------------
# Real data: download (checksummed) -> tables -> evaluation -> paper numbers -> PDF.
reproduce: data eval paper-numbers paper

# Synthetic fixture: evaluation -> paper numbers -> PDF (the PDF shows a red sample banner).
# Runs in a copy under build/sample/, so it never overwrites the real results/ or
# paper/numbers.tex of this checkout. Output: build/sample/results/, build/sample/paper/main.pdf.
SAMPLE_DIR = build/sample
reproduce-sample:
	rm -rf $(SAMPLE_DIR) && mkdir -p $(SAMPLE_DIR)
	rsync -a --exclude /.git --exclude /.claude --exclude /.venv --exclude /build --exclude /data --exclude /results \
		--exclude /paper/numbers.tex --exclude '/paper/tables/*.tex' \
		--exclude '/paper/figures/report_*.pdf' --exclude /paper/main.pdf ./ $(SAMPLE_DIR)/
	cd $(SAMPLE_DIR) && VIRTUAL_ENV= $(MAKE) eval-sample paper-numbers paper
	@echo "sample PDF: $(SAMPLE_DIR)/paper/main.pdf (real results/ untouched)"

# ---- Data (study period from config/study.yaml) ------------------------------------------
STUDY_PERIOD = $$(uv run python scripts/study_period.py)
WORKERS ?= $(or $(SLURM_CPUS_PER_TASK),8)

data: data-download data-verify data-ingest data-quality data-arrivals data-connections \
	data-transfer-times

data-download:
	uv run python scripts/download_data.py --workers 4 --period $(STUDY_PERIOD)

data-verify:
	uv run python scripts/download_data.py --verify

data-ingest:
	uv run python scripts/ingest.py --workers $(WORKERS)

data-quality:
	uv run python scripts/data_quality.py

data-arrivals:
	uv run python scripts/build_arrivals.py --workers $(WORKERS)

data-connections:
	uv run python scripts/build_connections.py

# Official minimum transfer times from the HRDF timetable. HRDF_ZIP=/path.zip uses a local zip.
data-transfer-times:
	uv run python scripts/build_transfer_times.py $(if $(HRDF_ZIP),--hrdf-zip $(HRDF_ZIP),)

# ---- Evaluation and paper ----------------------------------------------------------------
# Recomputes the four hypotheses and the invariants (eval/hypotheses.yaml):
# results/results.json, results/REPORT.md, results/tables/*.csv.
eval:
	uv run python -m urban_computing.evaluation.run --config config/study.yaml

eval-sample:
	uv run python -m urban_computing.evaluation.run --config config/study.yaml --sample

# paper/numbers.tex, paper/tables/*.tex and paper/figures/report_*.pdf from results/.
paper-numbers:
	uv run python scripts/export_paper_numbers.py
	uv run python scripts/plot_report_figures.py

paper:
	cd paper && tectonic main.tex

clean-results:
	rm -rf results/*.json results/*.md results/figures results/tables

# All valid summaries of the study data, for exploration (not needed for the paper):
# data/processed/summaries.parquet.
mine:
	uv run python scripts/mine_summaries.py

# ---- Prototype app data (not needed for the paper) ---------------------------------------
# Planned tracks at the hubs, shown in the connection view.
data-hub-tracks:
	uv run python scripts/build_hub_tracks.py $(if $(HRDF_ZIP),--hrdf-zip $(HRDF_ZIP),)

# The app's own window of 13 weeks ending on the newest published day, under data/app/.
# END=YYYY-MM-DD pins the window's end.
APP_CONFIG := data/app/study.yaml
HRDF_2026 := $(wildcard data/raw/hrdf/OeV_Sammlung_CH_HRDF_5_40_41_2026_*.zip)
HRDF_FLAG = $(if $(HRDF_2026),--hrdf-zip $(firstword $(HRDF_2026)),)

app-config:
	uv run python scripts/app_config.py --end $(or $(END),latest)

app-data: app-config
	uv run python scripts/download_data.py --data-dir data/app --workers 4 \
		--period $$(uv run python scripts/app_config.py --print-period)
	uv run python scripts/download_data.py --data-dir data/app --verify
	uv run python scripts/ingest.py --config $(APP_CONFIG) --workers $(WORKERS)
	uv run python scripts/build_arrivals.py --config $(APP_CONFIG) --workers $(WORKERS)
	uv run python scripts/build_connections.py --config $(APP_CONFIG)
	uv run python scripts/build_transfer_times.py --config $(APP_CONFIG) --data-dir data/app $(HRDF_FLAG)
	uv run python scripts/build_hub_tracks.py --config $(APP_CONFIG) --data-dir data/app $(HRDF_FLAG)
