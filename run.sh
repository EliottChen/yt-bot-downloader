
#!/usr/bin/env bash
# One-command launcher: starts llama-server, runs the bot, then stops the server (frees RAM).
# Usage: ./run.sh songs.txt   (or ./run.sh to paste a list)
set -euo pipefail
cd "$(dirname "$0")"

MODEL="bartowski/Qwen2.5-7B-Instruct-GGUF:Q4_K_M"
PORT=8080

# Use the project venv if there is one
if [ -f .venv/bin/activate ]; then
  source .venv/bin/activate
fi

# Start the server in the background, logs go to llama-server.log
llama-server -hf "$MODEL" --jinja -c 8192 --port "$PORT" > llama-server.log 2>&1 &
SERVER_PID=$!

# Always stop the server on exit (normal end, error or Ctrl+C)
cleanup() {
  kill "$SERVER_PID" 2>/dev/null || true
  wait "$SERVER_PID" 2>/dev/null || true
  echo "llama-server stopped."
}
trap cleanup EXIT

# Wait until the model is loaded (the first run also downloads it, which can take a while)
echo "Loading model (see llama-server.log)..."
until curl -sf "http://localhost:$PORT/health" > /dev/null; do
  if ! kill -0 "$SERVER_PID" 2>/dev/null; then
    echo "llama-server exited unexpectedly, check llama-server.log"
    exit 1
  fi
  sleep 1
done

python music_bot.py "$@"