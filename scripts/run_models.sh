#!/bin/bash
# Run every task against several models with Harbor's Terminus-2 agent.
#
#   export OPENROUTER_API_KEY=...      (or ANTHROPIC_API_KEY / OPENAI_API_KEY / GEMINI_API_KEY)
#   bash scripts/run_models.sh
#
# Edit MODELS to whatever you have access to. Names use LiteLLM's provider/model format;
# check what is current on your provider before running. K = attempts per task.
set -euo pipefail
cd "$(dirname "$0")/.."

MODELS=(
  "openrouter/anthropic/claude-sonnet-4.5"
  "openrouter/openai/gpt-5-mini"
  "openrouter/qwen/qwen3-coder"
)
K=${K:-3}
CONCURRENCY=${CONCURRENCY:-3}

for model in "${MODELS[@]}"; do
  echo "=== $model"
  harbor run --path tasks \
    --agent terminus-2 \
    --model "$model" \
    -k "$K" -n "$CONCURRENCY" \
    --jobs-dir jobs -y
done

python scripts/summarize_results.py jobs
