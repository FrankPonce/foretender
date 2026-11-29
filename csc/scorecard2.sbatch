#!/bin/bash
# Scorecard v2 (history vs full vs rare cards). Submit: sbatch --account=<project> csc/scorecard2.sbatch
#SBATCH --job-name=viran-score2
#SBATCH --partition=small
#SBATCH --cpus-per-task=16
#SBATCH --mem=128G
#SBATCH --time=01:00:00
#SBATCH --output=logs/%x-%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
export PYTHONIOENCODING=utf-8 DUCK_MEM=100GB
~/.local/bin/uv run python src/scorecard2.py
