#!/bin/bash
# 90% tier for the exact purchase. sbatch --account=<project> csc/rulelist90.sbatch
#SBATCH --job-name=viran-r90
#SBATCH --partition=small
#SBATCH --cpus-per-task=32
#SBATCH --mem=200G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x-%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
export PYTHONIOENCODING=utf-8
TARGET_COL=strict_hit TARGET=0.90 LB=0.88 MIN_SUP=60 TAG=_strict90 ~/.local/bin/uv run python src/rulelist.py
TARGET_COL=strict_hit TARGET=0.90 LB=0.88 MIN_SUP=60 HISTORY_ONLY=1 TAG=_strict90_h1 ~/.local/bin/uv run python src/rulelist.py
