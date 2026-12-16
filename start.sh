#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source .venv/bin/activate
python -m flask --app app db upgrade
ai_pid=""
cleanup(){ if [[ -n "$ai_pid" ]]; then kill "$ai_pid" 2>/dev/null || true; fi; }
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
if ! curl -fsS http://127.0.0.1:8080/v1/models >/dev/null 2>&1; then
  mlx_lm.server --model Qwen/Qwen3-4B-MLX-4bit --host 127.0.0.1 --port 8080 &
  ai_pid=$!
fi
python -m flask --app app run --port "${PORT:-8001}"
