#!/bin/zsh -l
if [[ $1 != bg ]]; then
  nc -z localhost 8000 && { echo "already running"; exit; }
  nohup zsh -l "$0" bg >/dev/null 2>&1 &!
  exit
fi
cd "$(dirname "$0")"
pids=()
trap 'kill $pids 2>/dev/null' EXIT
trap 'exit' INT TERM
wait_for() { until nc -z localhost $1; do kill -0 $pids[-1] 2>/dev/null || { echo "failed, see data/*.log"; exit 1; }; sleep 1; done }

uv run python -m mlx_vlm.server --model mlx-community/gemma-4-12B-it-4bit --port 8080 > data/model.log 2>&1 &
pids+=$!; wait_for 8080
uv run uvicorn agent.server:app --port 8000 > data/server.log 2>&1 &
pids+=$!; wait_for 8000
cd companion && npm start
