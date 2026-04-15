#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
. "$SCRIPT_DIR/common.sh"

load_nas_env
require_runner_prereqs

args=(
  app/main.py
  nightly-massive-precheck
  --db-path "$DB_PATH"
  --raw-root "$RAW_ROOT"
  --staged-root "$STAGED_ROOT"
  --log-root "$LOG_ROOT"
  --semantic-lane "$SEMANTIC_LANE"
  --backlog-trading-days "$BACKLOG_TRADING_DAYS"
)
append_optional_value args --import-batch-prefix "${IMPORT_BATCH_PREFIX:-}"
append_optional_value args --target-trading-days "${TARGET_TRADING_DAYS:-}"
append_optional_value args --mode "${PRECHECK_MODE:-}"

cd "$REPO_ROOT"
exec "$PYTHON_BIN" "${args[@]}" "$@"
