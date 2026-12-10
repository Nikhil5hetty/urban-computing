#!/bin/bash
# Real-data batch G3-G5 (docs/REALDATA_RUNS.md; UC-080, UC-079; D-034): evaluation on the
# revised rules (H31-H33, I4's new scope), then the example answers that must match these
# results, then the paper numbers. Submit only after the G2 array (run_llm_revised) finished.
# Do NOT add `make ablations`: it empties ablations.csv and overwrites results.json (#78);
# `make eval` already writes the ablations.
#SBATCH --job-name=uc-realdata-G
#SBATCH --partition=epyc2
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --time=06:00:00
#SBATCH --output=logs/realdata_G_%j.log
set -euo pipefail
cd "$HOME/urban-computing"
export PATH="$HOME/.local/bin:$PATH"
git log -1 --oneline
step() { echo "=== $1 $(date -Is)"; shift; /usr/bin/time -v "$@" 2>&1 | grep -vE "^\s+(Page|Socket|Signals|Swaps|File system|Average|Voluntary|Involuntary|Exit status|Minor|Major|Percent|System time|User time)"; echo "=== done $(date -Is)"; }
step G3-eval make eval
step G4-example-answers make example-answers
step G5-paper-numbers make paper-numbers
echo "=== ALL DONE $(date -Is)"
