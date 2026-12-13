#!/bin/bash
# Real-data batch J1 (docs/REALDATA_RUNS.md; UC-099, D-040): the Exact trip's 13-week data
# window under data/app/ (download, ingest, arrivals, connections, HRDF hub trips and tracks).
# One fat node: days are ingested and turned into arrivals in parallel processes
# (WORKERS = SLURM_CPUS_PER_TASK); connections run in DuckDB on all cores; the download
# fetches the monthly archives in parallel and the current month day by day.
# Compute nodes need internet for the download. If they have none, run on the login node
# first:  make app-config && the download line of `make app-data`  (raw files are reused).
#SBATCH --job-name=uc-app-data
#SBATCH --partition=epyc2
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=64
#SBATCH --mem=240G
#SBATCH --time=03:00:00
#SBATCH --output=logs/app_data_%j.log
set -euo pipefail
cd "$HOME/urban-computing"
export PATH="$HOME/.local/bin:$PATH"
git log -1 --oneline
step() { echo "=== $1 $(date -Is)"; shift; /usr/bin/time -v "$@" 2>&1 | grep -vE "^\s+(Page|Socket|Signals|Swaps|File system|Average|Voluntary|Involuntary|Exit status|Minor|Major|Percent|System time|User time)"; echo "=== done $(date -Is)"; }
step J1-app-data make app-data END="${END:-latest}"
step J2-smoke uv run python scripts/app_smoke.py
echo "=== ALL DONE $(date -Is)"
