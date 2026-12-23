# One entry point for humans and coding agents. Every ticket's tests run under `make check`.
.PHONY: install check lint test test-realdata eval eval-sample board-dry-run clean-results \
	realdata-status data-download data-verify data-ingest data-quality data-arrivals \
	data-connections data-transfer-times data-hub-tracks mine questions questions-official questions-llm llm-collect ablations \
	paper-numbers slack-grace srq2-change app-config app-data example-answers dispatch-plan codex-next codex-loop

install:
	uv sync --locked --extra dev

lint:
	uv run --locked --extra dev ruff check .
	uv run --locked --extra dev ruff format --check .

test:
	uv run --locked --extra dev pytest -m "not realdata and not gpu"

# Task-level gate: must be green before any PR is opened.
check: lint test

# Tests that need the downloaded Ist-Daten (run locally / on UBELIX, never in CI).
test-realdata:
	uv run pytest -m realdata

# Project-level evaluation (UC-053): recomputes every number and checks it against
# eval/hypotheses.yaml. Writes results/results.json and results/REPORT.md.
eval:
	uv run python -m urban_computing.evaluation.run --config config/study.yaml

# Same pipeline on the synthetic fixture in tests/fixtures (fast, CI-safe).
eval-sample:
	uv run python -m urban_computing.evaluation.run --config config/study.yaml --sample

board-dry-run:
	python3 scripts/bootstrap_github.py --dry-run

clean-results:
	rm -rf results/*.json results/*.md results/figures results/tables

dispatch-plan:
	python3 scripts/dispatch.py plan --dry-run

# ---- Real-data steps (docs/REALDATA_RUNS.md). Each needs the script its ticket creates.
need = @test -f $(1) || { echo "$(1) missing: ticket $(2) not merged yet"; exit 1; }

realdata-status:
	@for pair in download_data.py:UC-010 ingest.py:UC-011 data_quality.py:UC-012 \
	  build_arrivals.py:UC-013 build_connections.py:UC-014 mine_summaries.py:UC-023 \
	  make_questions.py:UC-033 build_transfer_times.py:UC-076 build_hub_tracks.py:UC-086 run_llm.py:UC-040 collect_llm.sh:UC-040 \
	  export_paper_numbers.py:UC-070; do \
	  f=$${pair%%:*}; t=$${pair##*:}; \
	  if [ -f scripts/$$f ]; then echo "ready    $$f ($$t)"; else echo "waiting  $$f ($$t)"; fi; \
	done

# D-041: the study period from config/study.yaml (start:end). Ingest and arrivals run one
# day per process (same output as one worker); WORKERS = SLURM_CPUS_PER_TASK or 8.
STUDY_PERIOD = $$(uv run python scripts/study_period.py)
WORKERS ?= $(or $(SLURM_CPUS_PER_TASK),8)

data-download:
	$(call need,scripts/download_data.py,UC-010)
	uv run python scripts/download_data.py --workers 4 --period $(STUDY_PERIOD)

data-verify:
	$(call need,scripts/download_data.py,UC-010)
	uv run python scripts/download_data.py --verify

data-ingest:
	$(call need,scripts/ingest.py,UC-011)
	uv run python scripts/ingest.py --workers $(WORKERS)

data-quality:
	$(call need,scripts/data_quality.py,UC-012)
	uv run python scripts/data_quality.py

data-arrivals:
	$(call need,scripts/build_arrivals.py,UC-013)
	uv run python scripts/build_arrivals.py --workers $(WORKERS)

data-connections:
	$(call need,scripts/build_connections.py,UC-014)
	uv run python scripts/build_connections.py

# Official transfer times (UC-076, D-033). HRDF_ZIP=/path.zip uses a manually copied zip.
data-transfer-times:
	$(call need,scripts/build_transfer_times.py,UC-076)
	uv run python scripts/build_transfer_times.py $(if $(HRDF_ZIP),--hrdf-zip $(HRDF_ZIP),)

# Planned tracks of hub journeys (UC-086, D-035). Needs hub_journeys.parquet (data-transfer-times).
data-hub-tracks:
	$(call need,scripts/build_hub_tracks.py,UC-086)
	uv run python scripts/build_hub_tracks.py $(if $(HRDF_ZIP),--hrdf-zip $(HRDF_ZIP),)

# UC-099 (D-040): the Exact trip's own data window (13 weeks ending on the newest published
# day) under data/app/, built with the study's own steps in parallel. END=YYYY-MM-DD pins the
# window's end (default: newest published day). WORKERS defaults to SLURM_CPUS_PER_TASK or 8.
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

mine:
	$(call need,scripts/mine_summaries.py,UC-023)
	uv run python scripts/mine_summaries.py

questions:
	$(call need,scripts/make_questions.py,UC-033)
	uv run python scripts/make_questions.py

# H2.1 question set on the official rule (UC-076); eval/questions.jsonl stays unchanged.
questions-official:
	$(call need,scripts/make_questions.py,UC-033)
	uv run python scripts/make_questions.py --official --output eval/questions_official.jsonl

# D-034 (UC-080): the revised language-model question set, from committed files only.
questions-llm:
	uv run python scripts/make_llm_questions.py

llm-collect:
	$(call need,scripts/collect_llm.sh,UC-040)
	bash scripts/collect_llm.sh

ablations:
	uv run python -m urban_computing.evaluation.run --config config/study.yaml --only ablations

# UC-095 (D-038, post hoc): "missed" with 1 min grace on the real data. Writes only
# results/tables/slack_grace_*.csv (results.json is not touched); `make eval` writes them too.
slack-grace:
	uv run python -m urban_computing.evaluation.slack_grace

# H2.1 / H2.2 on the change rule (UC-109, D-045) on the real data; results.json is not touched.
srq2-change:
	uv run python -m urban_computing.evaluation.srq2_change

paper-numbers:
	$(call need,scripts/export_paper_numbers.py,UC-070)
	uv run python scripts/export_paper_numbers.py
	uv run python scripts/plot_h21_buffers.py
	uv run python scripts/plot_slack_grace.py
	uv run python scripts/plot_report_figures.py

# The app's answers to the paper's example questions (eval/examples.jsonl), read-only;
# run on real data after `make eval` and before `make paper-numbers` (UC-079).
example-answers:
	uv run python scripts/example_answers.py

# Local Codex runner (scripts/codex_local.py): one ready Codex ticket -> worktree -> PR.
CODEX_RUN = uv run --no-project --with pyyaml python scripts/codex_local.py
codex-next:
	$(CODEX_RUN)

codex-loop:
	$(CODEX_RUN) --loop
