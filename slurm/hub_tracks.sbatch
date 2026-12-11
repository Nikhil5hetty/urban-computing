#!/bin/bash
# Real-data batch H1 (docs/REALDATA_RUNS.md; UC-086, D-035): planned tracks of hub journeys
# from HRDF GLEISE_LV95 -> data/processed/hub_tracks.parquet + hub_tracks_log.json.
# Needs data/processed/hub_journeys.parquet (batch F1).
#SBATCH --job-name=uc-hub-tracks
#SBATCH --partition=epyc2
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=logs/hub_tracks_%j.log
set -euo pipefail
cd "$HOME/urban-computing"
export PATH="$HOME/.local/bin:$PATH"
git log -1 --oneline
step() { echo "=== $1 $(date -Is)"; shift; /usr/bin/time -v "$@" 2>&1 | grep -vE "^\s+(Page|Socket|Signals|Swaps|File system|Average|Voluntary|Involuntary|Exit status|Minor|Major|Percent|System time|User time)"; echo "=== done $(date -Is)"; }
step H1-hub-tracks make data-hub-tracks
echo "=== ALL DONE $(date -Is)"
