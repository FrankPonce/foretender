#!/bin/bash
# Run any repo script on a CPU node: sbatch --account=<project> csc/run.sbatch src/proof_cases.py
#SBATCH --job-name=viran-run
#SBATCH --partition=small
#SBATCH --cpus-per-task=32
#SBATCH --mem=200G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x-%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
export PYTHONIOENCODING=utf-8
~/.local/bin/uv run python "$@"
