#!/bin/zsh -l
cd "$(dirname "$0")"
pids=()
trap 'kill $pids 2>/dev/null' EXIT
trap 'exit' INT TERM HUP
wait_for() { until nc -z localhost $1; do kill -0 $pids[-1] 2>/dev/null || { echo "failed, see data/*.log"; exit 1; }; sleep 1; done }

uv run python -m mlx_vlm.server --model mlx-community/gemma-4-12B-it-4bit --port 8080 > data/model.log 2>&1 &
pids+=$!; wait_for 8080
uv run uvicorn agent.server:app --port 8000 > data/server.log 2>&1 &
pids+=$!; wait_for 8000
cd companion && npm start
