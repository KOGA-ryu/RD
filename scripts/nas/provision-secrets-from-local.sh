#!/bin/bash
set -euo pipefail

REMOTE_HOST="${REMOTE_HOST:-koga@172.16.1.74}"
NAS_ROOT="${NAS_ROOT:-/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading}"
SECRETS_ROOT="${SECRETS_ROOT:-$NAS_ROOT/runtime/secrets}"
ENV_FILE="${ENV_FILE:-$SECRETS_ROOT/rudedude.env}"
RCLONE_REMOTE_PATH="${RCLONE_REMOTE_PATH:-$SECRETS_ROOT/rclone.conf}"
LOCAL_RCLONE_CONFIG="${LOCAL_RCLONE_CONFIG:-$HOME/.config/rclone/rclone.conf}"

if [[ ! -f "$LOCAL_RCLONE_CONFIG" ]]; then
  echo "Missing local rclone config: $LOCAL_RCLONE_CONFIG" >&2
  exit 1
fi

if ! grep -q '^\[s3massive\]$' "$LOCAL_RCLONE_CONFIG"; then
  echo "Local rclone config does not contain [s3massive]" >&2
  exit 1
fi

ssh "$REMOTE_HOST" "mkdir -p '$SECRETS_ROOT'"
scp "$LOCAL_RCLONE_CONFIG" "$REMOTE_HOST:$RCLONE_REMOTE_PATH"

tmp_env="$(mktemp)"
trap 'rm -f "$tmp_env"' EXIT

cat >"$tmp_env" <<EOF
DB_PATH=$NAS_ROOT/runtime/rudedude_data/db/overnight.sqlite3
RAW_ROOT=$NAS_ROOT/runtime/rudedude_data/raw/massive
STAGED_ROOT=$NAS_ROOT/runtime/rudedude_data/staged
LOG_ROOT=$NAS_ROOT/runtime/rudedude_data/logs
STATE_ROOT=$NAS_ROOT/runtime/rudedude_data/state
MARKET_SNAPSHOT_ROOT=$NAS_ROOT/runtime/rudedude_data/market_snapshots
REMOTE_ROOT=s3massive:flatfiles/us_stocks_sip/trades_v1
SEMANTIC_LANE=marketdate
MARKET_HOURS_ONLY=false
RETENTION_DAYS=7
BACKLOG_TRADING_DAYS=10
MIN_FREE_GB=100
RCLONE_CONFIG=$RCLONE_REMOTE_PATH
EOF

scp "$tmp_env" "$REMOTE_HOST:$ENV_FILE"
ssh "$REMOTE_HOST" "chmod 600 '$ENV_FILE' '$RCLONE_REMOTE_PATH'"
