# Running on CSC Roihu

Roihu has an x86 CPU partition (`small`, `medium`, `hugemem`, ...) and ARM Grace-Hopper GPU nodes
(`gputest`, `gpumedium`, GH200 96 GB). Log in via `roihu-cpu.csc.fi` to submit CPU jobs and
`roihu-gpu.csc.fi` to submit GPU jobs. Roihu requires a 24 h SSH certificate on top of your key
(MyCSC → Profile → SSH public keys → *Sign and download SSH certificate*, or CSC's `csc_cert.py` helper).

## 1. Copy code and data to scratch

```bash
REPO=/scratch/<project>/<user>/tender-foresight
scp -r src csc pyproject.toml uv.lock roihu-cpu:$REPO/
scp data/ted/notices.parquet data/ted/text.parquet roihu-cpu:$REPO/data/ted/
scp -r data/hf/data roihu-cpu:$REPO/data/hf/            # documents for R6
scp -r data/out/cache roihu-cpu:$REPO/data/out/          # optional: reuse cached rule predictions
ssh roihu-cpu "cd $REPO && curl -LsSf https://astral.sh/uv/install.sh | sh && ~/.local/bin/uv sync && mkdir -p logs"
```

## 2. Full backtest including the cascade miner (CPU)

```bash
cd $REPO && sbatch --account=<project> csc/backtest_roihu.sbatch
```

The job lifts the DuckDB memory limit in `cascade.py` to 150 GB and runs `src/run_backtest.py`.
Cached rule predictions in `data/out/cache/` are reused.

## 3. LLM document reader R6 (GPU)

Download the model on the GPU login node first (compute nodes may not reach the Hub):

```bash
module load python-vllm/0.29.0
HF_HOME=/scratch/<project>/<user>/hf-cache hf download Qwen/Qwen2.5-72B-Instruct-AWQ
cd $REPO && sbatch --account=<project> csc/extract_roihu.sbatch
```

The LLM only *reads*: `src/llm_extract.py` keeps a quote only if it is an exact substring of the document.
After the keyword prefilter the workload is about 29k passages, about 7M input tokens. The run is
resumable; re-submitting skips documents already in `data/out/doc_signals.jsonl`.

## 4. Copy results back

```bash
scp roihu-cpu:$REPO/data/out/{summary_*,scorecard_*,cases_test.md,doc_signals.jsonl} data/out/
uv run python src/doc_rules.py      # R6 quotes -> dated predictions, then rerun the backtest
```
