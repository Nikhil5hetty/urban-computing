#!/usr/bin/env bash
#SBATCH --job-name=uc080-apertus-revised
#SBATCH --account=gratis
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:rtx4090:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=04:00:00
#SBATCH --array=0-11%2
#SBATCH --output=slurm-uc080-%A_%a.out

# Batch G (D-034, UC-080): the revised language-model run. Same model, revision, settings and
# resources as Batch C (slurm/run_llm.sbatch); prompts on the official transfer rule with
# evidence-selected sentences, questions eval/questions_llm_revised.jsonl, outputs in
# data/interim/llm_revised/ (never data/interim/llm/). Needs data/processed/{arrivals,
# connections}.parquet, transfer_times.json and hub_journeys.parquet, and the model staged in
# HF_HOME at the pinned revision (docs/llm.md); check that before submitting (REALDATA_RUNS G2).

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from the repository root}"
# Use uv from PATH and the prebuilt CUDA-enabled PyTorch from the llm extra.
# Prebuilt PyTorch provides its CUDA libraries, so no CUDA or cuDNN module is needed.
export HF_HUB_OFFLINE=1
export CUBLAS_WORKSPACE_CONFIG=:4096:8
exec uv run --locked --offline --extra llm python scripts/run_llm.py --rules revised \
    --array-index "${SLURM_ARRAY_TASK_ID:?This job must run as an array}"
