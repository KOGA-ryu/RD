#!/usr/bin/env bash

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RAW_ROOT="${RAW_ROOT:-/Users/kogaryu/dev/rudedude_data/raw/massive}"
STAGED_ROOT="${STAGED_ROOT:-/Users/kogaryu/dev/rudedude_data/staged}"
LOG_ROOT="${LOG_ROOT:-/Users/kogaryu/dev/rudedude_data/logs}"
REMOTE_ROOT="${REMOTE_ROOT:-s3massive:flatfiles/us_stocks_sip/trades_v1}"
DB_PATH="${DB_PATH:-$REPO_ROOT/data/db/stock_data.sqlite3}"
SCHEMA_PATH="${SCHEMA_PATH:-$REPO_ROOT/app/db/schema.sql}"
SEMANTIC_LANE="${SEMANTIC_LANE:-marketdate}"
MARKET_HOURS_ONLY="${MARKET_HOURS_ONLY:-false}"
IMPORT_BATCH_PREFIX="${IMPORT_BATCH_PREFIX:-massive-flatfile-${SEMANTIC_LANE}}"
PYTHON_BIN="${PYTHON_BIN:-$REPO_ROOT/.venv/bin/python}"

log() {
  printf '[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*"
}

import_batch_completed() {
  "$PYTHON_BIN" - "$DB_PATH" "$1" <<'PY'
import sqlite3
import sys

db_path, import_batch_id = sys.argv[1], sys.argv[2]
try:
    conn = sqlite3.connect(db_path)
except sqlite3.Error:
    print("0")
    raise SystemExit(0)
row = conn.execute(
    "SELECT status FROM import_runs WHERE import_batch_id = ? ORDER BY started_at DESC LIMIT 1",
    (import_batch_id,),
).fetchone()
print("1" if row is not None and row[0] == "completed" else "0")
PY
}

stage_dir_is_complete() {
  [[ -f "$1/manifest.json" && -f "$1/_COMPLETE" ]]
}

stage_dir_has_any_entries() {
  [[ -n "$(find "$1" -mindepth 1 -maxdepth 1 -print -quit)" ]]
}

if [[ $# -lt 1 ]]; then
  echo "usage: $0 <YYYY-MM-DD> [YYYY-MM-DD ...]" >&2
  exit 1
fi

if ! command -v rclone >/dev/null 2>&1; then
  echo "rclone is required but not installed" >&2
  exit 1
fi

if [[ ! -x "$PYTHON_BIN" ]]; then
  echo "python runtime not found at $PYTHON_BIN" >&2
  exit 1
fi

mkdir -p "$RAW_ROOT" "$STAGED_ROOT" "$LOG_ROOT"

for trade_date in "$@"; do
  year="${trade_date:0:4}"
  month="${trade_date:5:2}"
  raw_path="$RAW_ROOT/$trade_date.csv.gz"
  staged_dir="$STAGED_ROOT/$SEMANTIC_LANE/$trade_date"
  import_batch_id="$IMPORT_BATCH_PREFIX-$trade_date"
  remote_path="$REMOTE_ROOT/$year/$month/$trade_date.csv.gz"

  log "start $trade_date"

  if [[ ! -f "$raw_path" ]]; then
    log "download $trade_date from $remote_path"
    rclone copyto "$remote_path" "$raw_path"
  else
    log "download skip $trade_date raw exists"
  fi

  mkdir -p "$staged_dir"
  if stage_dir_is_complete "$staged_dir"; then
    log "stage skip $trade_date staged files exist"
  elif stage_dir_has_any_entries "$staged_dir"; then
    echo "staged directory exists without manifest.json and _COMPLETE: $staged_dir" >&2
    echo "refusing to mutate an incomplete or legacy staged path" >&2
    exit 1
  else
    log "stage $trade_date"
    stage_args=("$PYTHON_BIN" "$REPO_ROOT/app/main.py" stage-ticks "$raw_path" "$staged_dir" --semantic-lane "$SEMANTIC_LANE")
    if [[ "$MARKET_HOURS_ONLY" == "true" ]]; then
      stage_args+=("--market-hours-only")
    fi
    "${stage_args[@]}"
  fi

  if [[ "$(import_batch_completed "$import_batch_id")" == "1" ]]; then
    log "import skip $trade_date batch completed"
  else
    log "import $trade_date"
    "$PYTHON_BIN" "$REPO_ROOT/app/main.py" import "$staged_dir" \
      --db-path "$DB_PATH" \
      --schema-path "$SCHEMA_PATH" \
      --import-batch-id "$import_batch_id" \
      --source massive_tick_bars
  fi

  log "done $trade_date"
done
