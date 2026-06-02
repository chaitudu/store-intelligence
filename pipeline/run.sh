#!/usr/bin/env bash
# Process CCTV clips and emit events — ingest optional
# Usage: ./pipeline/run.sh [video_dir] [output.jsonl]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
VIDEO_DIR="${1:-data/videos}"
OUTPUT="${2:-data/events/events.jsonl}"
INGEST_URL="${API_INGEST_URL:-}"
EXTRA=()
if [[ -n "$INGEST_URL" ]]; then
  EXTRA+=(--ingest-url "$INGEST_URL")
fi
python -m pipeline.detect --video-dir "$VIDEO_DIR" --output "$OUTPUT" "${EXTRA[@]}"
