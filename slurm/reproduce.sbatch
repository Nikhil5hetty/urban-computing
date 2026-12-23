#!/bin/bash
# The whole study on real data (docs/REPRODUCE.md): verify the raw files, build the tables,
# run the evaluation and export the paper numbers. Download first on the login node, because
# compute nodes may not reach the portal:   make data-download
# Ingest and arrivals run one day per process (WORKERS = SLURM_CPUS_PER_TASK).
# Sized to the free QoS (job_gratis): at most 11,520 running CPU-minutes per user.
#SBATCH --job-name=uc-reproduce
#SBATCH --partition=epyc2
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=32
#SBATCH --mem=192G
#SBATCH --time=06:00:00
#SBATCH --output=logs/reproduce_%j.log
set -euo pipefail
cd "${REPO_DIR:-$HOME/urban-computing}"
export PATH="$HOME/.local/bin:$PATH"
git log -1 --oneline
step() { echo "=== $1 $(date -Is)"; shift; "$@"; echo "=== done $(date -Is)"; }
step verify make data-verify
step ingest make data-ingest
step quality make data-quality
step arrivals make data-arrivals
step connections make data-connections
step transfer-times make data-transfer-times
step test-realdata make test-realdata
step eval make eval
step paper-numbers make paper-numbers
echo "=== ALL DONE $(date -Is)"
