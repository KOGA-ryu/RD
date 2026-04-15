#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
. "$SCRIPT_DIR/common.sh"

load_nas_env
require_runner_prereqs

args=(
  app/main.py
  market-snapshot-export
  --db-path "$DB_PATH"
  --snapshot-root "$MARKET_SNAPSHOT_ROOT"
  --log-root "$LOG_ROOT"
  --skip-if-no-change
)
append_optional_value args --source-report-path "${SOURCE_REPORT_PATH:-}"

cd "$REPO_ROOT"
exec "$PYTHON_BIN" "${args[@]}" "$@"
