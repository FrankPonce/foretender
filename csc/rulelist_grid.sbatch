#!/bin/bash
# Rule-list tiers: strict / class target, all features vs history-only. sbatch --account=<project> csc/rulelist_grid.sbatch
#SBATCH --job-name=viran-rules
#SBATCH --partition=small
#SBATCH --cpus-per-task=32
#SBATCH --mem=200G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x-%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
export PYTHONIOENCODING=utf-8
for T in class_hit strict_hit; do
  for H in 0 1; do
    LB_=${LB_CLASS:-0.985}; [ "$T" = strict_hit ] && LB_=${LB_STRICT:-0.93} && TG=0.95 || TG=0.99
    echo "=== target=$T history_only=$H target_prec=$TG lb=$LB_"
    TARGET_COL=$T HISTORY_ONLY=$H TARGET=$TG LB=$LB_ TAG="_${T}_h$H" ~/.local/bin/uv run python src/rulelist.py
  done
done
