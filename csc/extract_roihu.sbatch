#!/bin/bash
# R6 forward-looking-statement extraction on Roihu GPU (1x GH200 96GB, CSC vLLM 0.29 module).
# Submit from roihu-gpu: cd <repo on scratch> && sbatch --account=<project> csc/extract_roihu.sbatch
#SBATCH --job-name=viran-extract
#SBATCH --partition=gpumedium
#SBATCH --gres=gpu:gh200:1
#SBATCH --cpus-per-task=16
#SBATCH --time=04:00:00
#SBATCH --output=logs/%x-%j.out
set -eo pipefail
export CSC_ENV_INIT_NON_INTERACTIVE=yes; source /etc/profile >/dev/null 2>&1 || true
module purge; module load python-vllm/0.29.0
cd "$SLURM_SUBMIT_DIR"
export HF_HOME=${HF_HOME:-$SLURM_SUBMIT_DIR/../hf-cache} PYTHONIOENCODING=utf-8 HF_HUB_OFFLINE=1
MODEL=${MODEL:-Qwen/Qwen2.5-72B-Instruct-AWQ}
vllm serve "$MODEL" --max-model-len 4096 --gpu-memory-utilization 0.90 --port 8000 > logs/vllm-$SLURM_JOB_ID.log 2>&1 &
until curl -s localhost:8000/v1/models >/dev/null; do sleep 10; done
echo "vllm ready $(date)"
LLM_BASE_URL=http://localhost:8000/v1 LLM_MODEL="$MODEL" LLM_WORKERS=64 \
  SHARD=${SHARD:-} python src/llm_extract.py data/hf/data/documents.parquet data/out/doc_signals.jsonl
