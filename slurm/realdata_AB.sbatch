#!/bin/bash
# Real-data batches A3-A7 and B1-B2 (docs/REALDATA_RUNS.md), as run on UBELIX on 4 Dec 2026.
#SBATCH --job-name=uc-realdata-AB
#SBATCH --partition=epyc2
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --time=06:00:00
#SBATCH --output=logs/realdata_AB_%j.log
set -euo pipefail
cd "$HOME/urban-computing"
export PATH="$HOME/.local/bin:$PATH"
step() { echo "=== $1 $(date -Is)"; shift; /usr/bin/time -v "$@" 2>&1 | grep -vE "^\s+(Page|Socket|Signals|Swaps|File system|Average|Voluntary|Involuntary|Exit status|Minor|Major|Percent|System time|User time)"; echo "=== done $(date -Is)"; }
step A3-ingest make data-ingest
step A4-quality make data-quality
step A5-arrivals make data-arrivals
step A6-connections make data-connections
step A7-tests make test-realdata
step B1-mine make mine
step B2-questions make questions
echo "=== ALL DONE $(date -Is)"
