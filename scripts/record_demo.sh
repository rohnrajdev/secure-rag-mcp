#!/usr/bin/env bash
# Record the screen while every evaluation question is asked.
# macOS will prompt for Screen Recording permission the first time.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

OUT_DIR="$ROOT/recordings"
mkdir -p "$OUT_DIR"
OUT="$OUT_DIR/demo-$(date +%Y%m%d-%H%M%S).mov"
PAUSE="${DEMO_PAUSE:-20}"

echo "Put this terminal window in front."
echo "Recording starts in 5 seconds."
echo "Output: $OUT"
sleep 5

screencapture -v -x "$OUT" &
RECORDER=$!

cleanup() {
  if kill -0 "$RECORDER" 2>/dev/null; then
    kill -INT "$RECORDER" 2>/dev/null || true
    wait "$RECORDER" 2>/dev/null || true
  fi
}
trap cleanup EXIT

sleep 1
echo "Asking all evaluation questions. Pause between answers: ${PAUSE}s"
DEMO_PAUSE="$PAUSE" PYTHONUNBUFFERED=1 uv run python eval/run_eval.py

echo "Stopping the recording."
cleanup
trap - EXIT
echo "Saved $OUT"
