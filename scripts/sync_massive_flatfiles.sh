#!/usr/bin/env bash

set -euo pipefail

if [[ -f ".env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source ".env"
  set +a
fi

if ! command -v rclone >/dev/null 2>&1; then
  echo "rclone is required but not installed" >&2
  exit 1
fi

if [[ $# -lt 2 ]]; then
  echo "usage: $0 <dest_dir> <include_pattern> [rclone extra args...]" >&2
  echo "example: $0 /Users/kogaryu/dev/pipbar '2025-11-*.csv.gz'" >&2
  exit 1
fi

if [[ -z "${MASSIVE_S3_ACCESS_KEY_ID:-}" ]]; then
  echo "MASSIVE_S3_ACCESS_KEY_ID is required" >&2
  exit 1
fi

if [[ -z "${MASSIVE_S3_SECRET_ACCESS_KEY:-}" ]]; then
  echo "MASSIVE_S3_SECRET_ACCESS_KEY is required" >&2
  exit 1
fi

DEST_DIR="$1"
INCLUDE_PATTERN="$2"
shift 2

mkdir -p "$DEST_DIR"

rclone copy \
  ":s3,provider=Other,env_auth=false,access_key_id=${MASSIVE_S3_ACCESS_KEY_ID},secret_access_key=${MASSIVE_S3_SECRET_ACCESS_KEY},endpoint=https://files.massive.com:flatfiles" \
  "$DEST_DIR" \
  --include "$INCLUDE_PATTERN" \
  --progress \
  --check-first \
  --transfers 8 \
  --checkers 16 \
  "$@"
