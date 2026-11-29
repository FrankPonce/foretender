#!/bin/bash
# R5 cascade threshold sweep with an early mining cutoff. Submit: sbatch --account=<project> csc/cascade_sweep.sbatch
#SBATCH --job-name=viran-cascade
#SBATCH --partition=small
#SBATCH --cpus-per-task=32
#SBATCH --mem=200G
#SBATCH --time=03:00:00
#SBATCH --output=logs/%x-%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
export PYTHONIOENCODING=utf-8 OMP_NUM_THREADS=32
sed -i "s/SET memory_limit='4GB'; SET threads=8;/SET memory_limit='150GB'; SET threads=32;/" src/cascade.py
~/.local/bin/uv run python src/cascade_sweep.py 2023-06-30
