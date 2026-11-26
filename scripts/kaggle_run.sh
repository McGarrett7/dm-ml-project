#!/usr/bin/env bash
# Experiments for the course project on Kaggle (GPU T4 x2).
#
# Setup (one notebook cell):
#   !git clone <your-repo-url> Project && cd Project
#   !pip install -q vllm bm25s pdfplumber
#   !python scripts/prepare_local_data.py --n 200 --seed 42     # only if data/corpus is missing
#
# Usage (run from the repo root):
#   bash scripts/kaggle_run.sh <hotpotqa|2wiki> smoke   # 5 questions, Search-o1 + NLI, checks the setup
#   bash scripts/kaggle_run.sh <hotpotqa|2wiki> main    # A1 + B2: direct / raw docs / Reason-in-Docs / + NLI filter
#   bash scripts/kaggle_run.sh hotpotqa sweep           # A2: top_k in {1,3,5}
#   bash scripts/kaggle_run.sh <hotpotqa|2wiki> analyze # A2 + A3 + B2 tables -> analysis/<dataset>
#
# Env overrides: MODEL (default Qwen/Qwen3-4B), N (default 200), GPU_UTIL (default 0.80),
#                EXTRA_ARGS (extra vLLM flags, e.g. "--enforce_eager").
set -euo pipefail

D=${1:?dataset}
PHASE=${2:?phase}
MODEL=${MODEL:-Qwen/Qwen3-4B}
N=${N:-200}
GPU_UTIL=${GPU_UTIL:-0.80}   # leaves room on cuda:0 for the NLI model
SHORT=$(basename "$MODEL" | tr '[:upper:]' '[:lower:]' | sed 's/-instruct//')

# T4 has no bfloat16 -> half. Context capped to fit the KV cache in 2x16 GB.
MAX_LEN=${MAX_LEN:-16384}
VLLM_ARGS="--dtype half --max_model_len $MAX_LEN --gpu_memory_utilization $GPU_UTIL ${EXTRA_ARGS:-}"
S_O1="python scripts/run_search_o1.py --dataset_name $D --split test --model_path $MODEL $VLLM_ARGS \
      --max_tokens 8192 --refine_max_tokens 4096 --retriever local"

case "$PHASE" in
  smoke)
    $S_O1 --subset_num 5 --verify filter --run_tag smoke
    ;;
  main)
    python scripts/run_direct_gen.py --dataset_name "$D" --split test --subset_num "$N" --model_path "$MODEL" \
        $VLLM_ARGS --max_tokens 8192 --run_tag local
    $S_O1 --subset_num "$N" --refine_mode raw    --run_tag local.raw      # w/o Reason-in-Documents
    $S_O1 --subset_num "$N" --verify log         --run_tag local.rid      # Search-o1 (+ faithfulness log)
    $S_O1 --subset_num "$N" --verify filter      --run_tag local.rid.nli  # Search-o1 + NLI filter (B2)
    ;;
  sweep)
    for K in 1 3 5; do
      $S_O1 --subset_num "$N" --top_k "$K" --verify log --run_tag "local.rid.k$K"
    done
    ;;
  analyze)
    R=outputs/runs.baselines
    python scripts/analyze_runs.py \
        --runs $R/$D.$SHORT.direct.local $R/$D.$SHORT.search_o1.local.* \
        --errors_for $R/$D.$SHORT.search_o1.local.raw $R/$D.$SHORT.search_o1.local.rid $R/$D.$SHORT.search_o1.local.rid.nli \
        --corpus data/corpus/$D.jsonl --out analysis/$D \
        --compare $R/$D.$SHORT.search_o1.local.rid $R/$D.$SHORT.search_o1.local.rid.nli
    ;;
  *) echo "unknown phase $PHASE"; exit 1 ;;
esac
