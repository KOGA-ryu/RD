#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
. "$SCRIPT_DIR/common.sh"

load_nas_env
require_runner_prereqs

args=(
  app/main.py
  bootstrap-massive-backfill
  --db-path "$DB_PATH"
  --schema-path "$SCHEMA_PATH"
  --raw-root "$RAW_ROOT"
  --staged-root "$STAGED_ROOT"
  --log-root "$LOG_ROOT"
  --state-root "$STATE_ROOT"
  --remote-root "$REMOTE_ROOT"
  --semantic-lane "$SEMANTIC_LANE"
  --retention-days "$RETENTION_DAYS"
  --min-free-gb "$MIN_FREE_GB"
)
append_market_hours_flag args
append_optional_value args --import-batch-prefix "${IMPORT_BATCH_PREFIX:-}"
append_optional_value args --target-trading-days "${TARGET_TRADING_DAYS:-}"

cd "$REPO_ROOT"
exec "$PYTHON_BIN" "${args[@]}" "$@"
