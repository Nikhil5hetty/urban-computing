#!/bin/bash
# Real-data batch K3 (docs/REALDATA_RUNS.md; UC-103, D-041): the study's data on 13 weeks
# (12 Sep - 11 Dec 2026) and the question sets drawn from it. Run K0-K2 first (backup of the
# October outputs, download on the login node); the job verifies the raw files first. Ingest
# and arrivals run one day per process (WORKERS = SLURM_CPUS_PER_TASK); connections in DuckDB
# on all cores.
# Sized to the free QoS (job_gratis): at most 11,520 running CPU-minutes per user.
#SBATCH --job-name=uc-realdata-K
#SBATCH --partition=epyc2
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=32
#SBATCH --mem=192G
#SBATCH --time=05:00:00
#SBATCH --output=logs/realdata_K_%j.log
set -euo pipefail
cd "$HOME/urban-computing"
export PATH="$HOME/.local/bin:$PATH"
git log -1 --oneline
step() { echo "=== $1 $(date -Is)"; shift; /usr/bin/time -v "$@" 2>&1 | grep -vE "^\s+(Page|Socket|Signals|Swaps|File system|Average|Voluntary|Involuntary|Exit status|Minor|Major|Percent|System time|User time)"; echo "=== done $(date -Is)"; }
step K2-verify make data-verify
step K3a-ingest make data-ingest
step K3b-quality make data-quality
step K3c-arrivals make data-arrivals
step K3d-connections make data-connections
step K3e-transfer-times make data-transfer-times
step K3f-hub-tracks make data-hub-tracks
step K3g-mine make mine
step K3h-questions make questions
step K3i-questions-official make questions-official
step K3j-questions-llm make questions-llm
echo "=== ALL DONE $(date -Is)"
