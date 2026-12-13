#!/bin/bash
# Real-data batch K5 (docs/REALDATA_RUNS.md; UC-103, D-041): evaluation on 13 weeks, the
# example answers that must match it, then the paper numbers with the October check
# (results_october/results.json, K0). Submit with --dependency=afterok on both K4 arrays.
# Do NOT add `make ablations`: it empties ablations.csv and overwrites results.json (#78).
# Sized to the free QoS (job_gratis): at most 11,520 running CPU-minutes per user.
#SBATCH --job-name=uc-realdata-K-eval
#SBATCH --partition=epyc2
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=128G
#SBATCH --time=10:00:00
#SBATCH --output=logs/realdata_K_eval_%j.log
set -euo pipefail
cd "$HOME/urban-computing"
export PATH="$HOME/.local/bin:$PATH"
git log -1 --oneline
step() { echo "=== $1 $(date -Is)"; shift; /usr/bin/time -v "$@" 2>&1 | grep -vE "^\s+(Page|Socket|Signals|Swaps|File system|Average|Voluntary|Involuntary|Exit status|Minor|Major|Percent|System time|User time)"; echo "=== done $(date -Is)"; }
step K5a-eval make eval
step K5b-example-answers make example-answers
step K5c-paper-numbers make paper-numbers
echo "=== ALL DONE $(date -Is)"
