#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"

: "${EMBEDDING_MODEL_PATH:=/storage/gguf/nomic-embed-text-v2-moe.Q8_0.gguf}"
: "${EMBEDDING_MODEL_NAME:=nomic_embed_text_v2_moe_q8_0}"
: "${GENERATION_MODEL_PATH:=/storage/gguf/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf}"
: "${GENERATION_MODEL_NAME:=Qwen3.6-35B-A3B}"

export EMBEDDING_MODEL_PATH
export EMBEDDING_MODEL_NAME
export GENERATION_MODEL_PATH
export GENERATION_MODEL_NAME

pids=()

cleanup() {
  if [ "${#pids[@]}" -gt 0 ]; then
    kill "${pids[@]}" 2>/dev/null || true
    wait "${pids[@]}" 2>/dev/null || true
  fi
}

trap cleanup EXIT INT TERM

echo "Starting API on http://127.0.0.1:5000"
echo "Embedding model: $EMBEDDING_MODEL_PATH"
echo "Generation model: $GENERATION_MODEL_PATH"
(
  cd "$ROOT_DIR/app"
  "$PYTHON_BIN" server.py
) &
pids+=("$!")

echo "Starting Vite on http://127.0.0.1:5174"
(
  cd "$ROOT_DIR/app/frontend"
  npm run dev
) &
pids+=("$!")

wait -n "${pids[@]}"
exit_code="$?"

cleanup
exit "$exit_code"
