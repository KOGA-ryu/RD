#!/bin/bash
set -euo pipefail

NAS_ROOT="${NAS_ROOT:-/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading}"
REPO_ROOT="${REPO_ROOT:-$NAS_ROOT/apps/rudedude}"
TOOLS_ROOT="${TOOLS_ROOT:-$NAS_ROOT/tools}"
RUNTIME_ROOT="${RUNTIME_ROOT:-$NAS_ROOT/runtime/rudedude_data}"
SECRETS_ROOT="${SECRETS_ROOT:-$NAS_ROOT/runtime/secrets}"
ENV_FILE="${RUDEDUDE_ENV_FILE:-$SECRETS_ROOT/rudedude.env}"
MINIFORGE_ROOT="${MINIFORGE_ROOT:-$TOOLS_ROOT/miniforge3}"
CONDA_ENV_ROOT="${CONDA_ENV_ROOT:-$MINIFORGE_ROOT/envs/rudedude}"
PYTHON_BIN="${PYTHON_BIN:-$CONDA_ENV_ROOT/bin/python}"
RCLONE_BIN="${RCLONE_BIN:-$TOOLS_ROOT/rclone/bin/rclone}"
SCHEMA_PATH="${SCHEMA_PATH:-$REPO_ROOT/app/db/schema.sql}"

DEFAULT_DB_PATH="$RUNTIME_ROOT/db/overnight.sqlite3"
DEFAULT_RAW_ROOT="$RUNTIME_ROOT/raw/massive"
DEFAULT_STAGED_ROOT="$RUNTIME_ROOT/staged"
DEFAULT_LOG_ROOT="$RUNTIME_ROOT/logs"
DEFAULT_STATE_ROOT="$RUNTIME_ROOT/state"
DEFAULT_MARKET_SNAPSHOT_ROOT="$RUNTIME_ROOT/market_snapshots"
DEFAULT_REMOTE_ROOT="s3massive:flatfiles/us_stocks_sip/trades_v1"
DEFAULT_SEMANTIC_LANE="marketdate"
DEFAULT_MARKET_HOURS_ONLY="false"
DEFAULT_RETENTION_DAYS="7"
DEFAULT_BACKLOG_TRADING_DAYS="10"
DEFAULT_MIN_FREE_GB="100"

load_nas_env() {
  if [[ ! -f "$ENV_FILE" ]]; then
    echo "Missing NAS env file: $ENV_FILE" >&2
    return 1
  fi

  set -a
  # shellcheck disable=SC1090
  . "$ENV_FILE"
  set +a

  export DB_PATH="${DB_PATH:-$DEFAULT_DB_PATH}"
  export RAW_ROOT="${RAW_ROOT:-$DEFAULT_RAW_ROOT}"
  export STAGED_ROOT="${STAGED_ROOT:-$DEFAULT_STAGED_ROOT}"
  export LOG_ROOT="${LOG_ROOT:-$DEFAULT_LOG_ROOT}"
  export STATE_ROOT="${STATE_ROOT:-$DEFAULT_STATE_ROOT}"
  export MARKET_SNAPSHOT_ROOT="${MARKET_SNAPSHOT_ROOT:-$DEFAULT_MARKET_SNAPSHOT_ROOT}"
  export REMOTE_ROOT="${REMOTE_ROOT:-$DEFAULT_REMOTE_ROOT}"
  export SEMANTIC_LANE="${SEMANTIC_LANE:-$DEFAULT_SEMANTIC_LANE}"
  export MARKET_HOURS_ONLY="${MARKET_HOURS_ONLY:-$DEFAULT_MARKET_HOURS_ONLY}"
  export RETENTION_DAYS="${RETENTION_DAYS:-$DEFAULT_RETENTION_DAYS}"
  export BACKLOG_TRADING_DAYS="${BACKLOG_TRADING_DAYS:-$DEFAULT_BACKLOG_TRADING_DAYS}"
  export MIN_FREE_GB="${MIN_FREE_GB:-$DEFAULT_MIN_FREE_GB}"
  export RCLONE_CONFIG="${RCLONE_CONFIG:-$SECRETS_ROOT/rclone.conf}"
  export PATH="$CONDA_ENV_ROOT/bin:$TOOLS_ROOT/rclone/bin:$PATH"
}

require_runner_prereqs() {
  if [[ ! -d "$REPO_ROOT" ]]; then
    echo "Missing repo root: $REPO_ROOT" >&2
    return 1
  fi
  if [[ ! -x "$PYTHON_BIN" ]]; then
    echo "Missing NAS Python: $PYTHON_BIN" >&2
    return 1
  fi
  if [[ ! -x "$RCLONE_BIN" ]]; then
    echo "Missing rclone binary: $RCLONE_BIN" >&2
    return 1
  fi
  if [[ ! -f "$SCHEMA_PATH" ]]; then
    echo "Missing schema path: $SCHEMA_PATH" >&2
    return 1
  fi
}

append_optional_value() {
  local array_name="$1"
  local flag_name="$2"
  local value="$3"
  if [[ -n "$value" ]]; then
    eval "$array_name+=(\"$flag_name\" \"$value\")"
  fi
}

append_market_hours_flag() {
  local array_name="$1"
  local lowered_market_hours
  lowered_market_hours="$(printf '%s' "$MARKET_HOURS_ONLY" | tr '[:upper:]' '[:lower:]')"
  if [[ "$lowered_market_hours" == "true" ]]; then
    eval "$array_name+=(\"--market-hours-only\")"
  fi
}
