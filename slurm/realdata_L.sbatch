#!/bin/bash
# Real-data batch L (docs/REALDATA_RUNS.md; UC-109, D-045): H2.1 / H2.2 on the change rule
# (H21c, H22c) on the 13-week study data of batch K, then the full evaluation so results.json
# carries every hypothesis, the example answers and the paper numbers with the October check.
# Needs batch K's data/processed, data/interim/llm*, eval/questions* and results_october/.
# Sized to the free QoS (job_gratis): at most 11,520 running CPU-minutes per user.
#SBATCH --job-name=uc-realdata-L
#SBATCH --partition=epyc2
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=128G
#SBATCH --time=10:00:00
#SBATCH --output=logs/realdata_L_%j.log
set -euo pipefail
cd "$HOME/urban-computing"
export PATH="$HOME/.local/bin:$PATH"
git log -1 --oneline
step() { echo "=== $1 $(date -Is)"; shift; /usr/bin/time -v "$@" 2>&1 | grep -vE "^\s+(Page|Socket|Signals|Swaps|File system|Average|Voluntary|Involuntary|Exit status|Minor|Major|Percent|System time|User time)"; echo "=== done $(date -Is)"; }
step L1-srq2-change make srq2-change
step L2-eval make eval
step L3-example-answers make example-answers
step L4-paper-numbers make paper-numbers
echo "=== ALL DONE $(date -Is)"
