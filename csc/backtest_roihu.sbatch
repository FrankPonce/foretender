#!/bin/bash
# Full backtest incl. cascade miner (R5) on Roihu CPU. Submit from roihu-cpu:
#   cd <repo on scratch> && sbatch --account=<project> csc/backtest_roihu.sbatch
#SBATCH --job-name=viran-backtest
#SBATCH --partition=small
#SBATCH --cpus-per-task=32
#SBATCH --mem=200G
#SBATCH --time=06:00:00
#SBATCH --output=logs/%x-%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
export PYTHONIOENCODING=utf-8 OMP_NUM_THREADS=32
mkdir -p data/duck_tmp
sed -i "s/SET memory_limit='4GB'; SET threads=8;/SET memory_limit='150GB'; SET threads=32;/" src/cascade.py
~/.local/bin/uv run python src/run_backtest.py
