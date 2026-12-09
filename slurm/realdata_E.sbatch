#!/bin/bash
# Real-data batch E1-E2 (docs/REALDATA_RUNS.md; UC-075, D-032): post-hoc hypothesis H11.
# Do NOT add `make ablations`: it empties ablations.csv and overwrites results.json (#78);
# `make eval` already writes the ablations.
#SBATCH --job-name=uc-realdata-E
#SBATCH --partition=epyc2
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --time=03:00:00
#SBATCH --output=logs/realdata_E_%j.log
set -euo pipefail
cd "$HOME/urban-computing"
export PATH="$HOME/.local/bin:$PATH"
git log -1 --oneline
step() { echo "=== $1 $(date -Is)"; shift; /usr/bin/time -v "$@" 2>&1 | grep -vE "^\s+(Page|Socket|Signals|Swaps|File system|Average|Voluntary|Involuntary|Exit status|Minor|Major|Percent|System time|User time)"; echo "=== done $(date -Is)"; }
step E1-eval make eval
step E2-paper-numbers make paper-numbers
echo "=== ALL DONE $(date -Is)"
