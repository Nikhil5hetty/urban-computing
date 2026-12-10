#!/bin/bash
# Real-data batch F1-F4 (docs/REALDATA_RUNS.md; UC-076, UC-077, UC-078; D-033, D-032 R2):
# official transfer times, post-hoc H21/H22, H11 on CR1 with t.
# Do NOT add `make ablations`: it empties ablations.csv and overwrites results.json (#78);
# `make eval` already writes the ablations.
#SBATCH --job-name=uc-realdata-F
#SBATCH --partition=epyc2
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --time=04:00:00
#SBATCH --output=logs/realdata_F_%j.log
set -euo pipefail
cd "$HOME/urban-computing"
export PATH="$HOME/.local/bin:$PATH"
git log -1 --oneline
step() { echo "=== $1 $(date -Is)"; shift; /usr/bin/time -v "$@" 2>&1 | grep -vE "^\s+(Page|Socket|Signals|Swaps|File system|Average|Voluntary|Involuntary|Exit status|Minor|Major|Percent|System time|User time)"; echo "=== done $(date -Is)"; }
step F1-transfer-times make data-transfer-times
step F2-questions-official make questions-official
step F3-eval make eval
step F4-paper-numbers make paper-numbers
echo "=== ALL DONE $(date -Is)"
