#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
. "$SCRIPT_DIR/common.sh"

load_nas_env
require_runner_prereqs

args=(
  app/main.py
  nightly-massive-status
  --db-path "$DB_PATH"
  --raw-root "$RAW_ROOT"
  --staged-root "$STAGED_ROOT"
  --log-root "$LOG_ROOT"
  --state-root "$STATE_ROOT"
  --semantic-lane "$SEMANTIC_LANE"
  --min-free-gb "$MIN_FREE_GB"
)
append_optional_value args --import-batch-prefix "${IMPORT_BATCH_PREFIX:-}"
append_optional_value args --target-trading-days "${TARGET_TRADING_DAYS:-}"

cd "$REPO_ROOT"
exec "$PYTHON_BIN" "${args[@]}" "$@"
