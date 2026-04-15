#!/bin/bash
set -euo pipefail

NAS_ROOT="${NAS_ROOT:-/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading}"
REPO_ROOT="${REPO_ROOT:-$NAS_ROOT/apps/rudedude}"
TOOLS_ROOT="${TOOLS_ROOT:-$NAS_ROOT/tools}"
RUNTIME_ROOT="${RUNTIME_ROOT:-$NAS_ROOT/runtime/rudedude_data}"
SECRETS_ROOT="${SECRETS_ROOT:-$NAS_ROOT/runtime/secrets}"
MINIFORGE_ROOT="${MINIFORGE_ROOT:-$TOOLS_ROOT/miniforge3}"
CONDA_ENV_ROOT="${CONDA_ENV_ROOT:-$MINIFORGE_ROOT/envs/rudedude}"
RCLONE_ROOT="${RCLONE_ROOT:-$TOOLS_ROOT/rclone}"
MINIFORGE_URL="${MINIFORGE_URL:-https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh}"
RCLONE_URL="${RCLONE_URL:-https://downloads.rclone.org/rclone-current-linux-amd64.zip}"

mkdir -p \
  "$TOOLS_ROOT" \
  "$TOOLS_ROOT/tmp" \
  "$RUNTIME_ROOT/db" \
  "$RUNTIME_ROOT/raw/massive" \
  "$RUNTIME_ROOT/staged" \
  "$RUNTIME_ROOT/logs" \
  "$RUNTIME_ROOT/state" \
  "$RUNTIME_ROOT/market_snapshots" \
  "$SECRETS_ROOT"

if [[ ! -d "$REPO_ROOT" ]]; then
  echo "Missing repo root: $REPO_ROOT" >&2
  exit 1
fi

curl_bin="$(command -v curl || true)"
if [[ -z "$curl_bin" && -x /sbin/curl ]]; then
  curl_bin=/sbin/curl
fi
if [[ -z "$curl_bin" ]]; then
  echo "curl is required" >&2
  exit 1
fi

if ! command -v unzip >/dev/null 2>&1; then
  echo "unzip is required" >&2
  exit 1
fi

tmpdir="$(mktemp -d "$TOOLS_ROOT/bootstrap.XXXXXX")"
trap 'rm -rf "$tmpdir"' EXIT
export TMPDIR="${TMPDIR:-$TOOLS_ROOT/tmp}"

if [[ ! -x "$MINIFORGE_ROOT/bin/conda" ]]; then
  "$curl_bin" -fsSL "$MINIFORGE_URL" -o "$tmpdir/miniforge.sh"
  bash "$tmpdir/miniforge.sh" -b -p "$MINIFORGE_ROOT"
fi

requirement_specs=()
while IFS= read -r raw_line || [[ -n "$raw_line" ]]; do
  line="${raw_line%%#*}"
  line="$(printf '%s' "$line" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
  if [[ -n "$line" ]]; then
    requirement_specs+=("${line/==/=}")
  fi
done < "$REPO_ROOT/requirements.txt"

create_runtime_env() {
  rm -rf "$CONDA_ENV_ROOT"
  local env_specs=("python=3.11" "pip" "tzdata=2025c")
  if ((${#requirement_specs[@]})); then
    env_specs+=("${requirement_specs[@]}")
  fi
  "$MINIFORGE_ROOT/bin/conda" create -y -p "$CONDA_ENV_ROOT" -c conda-forge "${env_specs[@]}"
}

env_is_ready() {
  if [[ ! -x "$CONDA_ENV_ROOT/bin/python" ]]; then
    return 1
  fi
  "$CONDA_ENV_ROOT/bin/python" - <<'PY'
import duckdb
import numpy
import pytest
import scipy
PY
}

if ! env_is_ready; then
  create_runtime_env
fi

mkdir -p "$RCLONE_ROOT/bin"
if [[ ! -x "$RCLONE_ROOT/bin/rclone" ]]; then
  "$curl_bin" -fsSL "$RCLONE_URL" -o "$tmpdir/rclone.zip"
  unzip -q "$tmpdir/rclone.zip" -d "$tmpdir"
  rclone_dir="$(find "$tmpdir" -maxdepth 1 -type d -name 'rclone-*-linux-amd64' | head -n 1)"
  if [[ -z "$rclone_dir" ]]; then
    echo "Failed to unpack rclone archive" >&2
    exit 1
  fi
  install -m 755 "$rclone_dir/rclone" "$RCLONE_ROOT/bin/rclone"
fi

"$CONDA_ENV_ROOT/bin/python" --version
"$RCLONE_ROOT/bin/rclone" version
