#!/bin/bash
set -euo pipefail

REMOTE_HOST="${REMOTE_HOST:-koga@172.16.1.74}"
NAS_ROOT="${NAS_ROOT:-/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading}"
ARCHIVE_PATH="${ARCHIVE_PATH:-$NAS_ROOT/data/rudedude_data_2026-04-11.tar.zst}"
RUNTIME_ROOT="${RUNTIME_ROOT:-$NAS_ROOT/runtime/rudedude_data}"
TEMP_SEED_ROOT="${TEMP_SEED_ROOT:-$RUNTIME_ROOT/_seed_extract_$(date -u +%Y%m%dT%H%M%SZ)}"
MINIFORGE_BASE_PYTHON="${MINIFORGE_BASE_PYTHON:-$NAS_ROOT/tools/miniforge3/bin/python}"

ssh "$REMOTE_HOST" bash -s -- "$ARCHIVE_PATH" "$TEMP_SEED_ROOT" "$RUNTIME_ROOT" "$MINIFORGE_BASE_PYTHON" <<'REMOTE'
set -euo pipefail

archive_path="$1"
temp_seed_root="$2"
runtime_root="$3"
base_python="$4"
remote_seeded_root="$temp_seed_root/rudedude_data"
seed_token="$(basename "$temp_seed_root" | tr -c 'A-Za-z0-9_-' '_')"
incoming_db="$runtime_root/.incoming_db_$seed_token"
incoming_raw="$runtime_root/raw/.incoming_massive_$seed_token"
backup_db="$runtime_root/.previous_db_$seed_token"
backup_raw="$runtime_root/raw/.previous_massive_$seed_token"
promotion_committed=0

mkdir -p "$temp_seed_root"
mkdir -p "$runtime_root/raw"

"$base_python" - "$archive_path" <<'PY' | tar -xf - -C "$temp_seed_root" 'rudedude_data/db' 'rudedude_data/raw/massive'
import sys
import zstandard
from pathlib import Path

archive = Path(sys.argv[1])
dctx = zstandard.ZstdDecompressor()
with archive.open("rb") as source, dctx.stream_reader(source) as reader:
    while True:
        chunk = reader.read(1024 * 1024)
        if not chunk:
            break
        sys.stdout.buffer.write(chunk)
PY

test -d "$remote_seeded_root/db"
test -d "$remote_seeded_root/raw/massive"

rm -rf "$incoming_db" "$incoming_raw" "$backup_db" "$backup_raw"
mv "$remote_seeded_root/db" "$incoming_db"
mv "$remote_seeded_root/raw/massive" "$incoming_raw"

rollback() {
  if [[ "$promotion_committed" -eq 1 ]]; then
    return
  fi
  rm -rf "$runtime_root/db" "$runtime_root/raw/massive"
  if [[ -e "$backup_db" ]]; then
    mv "$backup_db" "$runtime_root/db"
  fi
  if [[ -e "$backup_raw" ]]; then
    mv "$backup_raw" "$runtime_root/raw/massive"
  fi
  rm -rf "$incoming_db" "$incoming_raw"
}

trap rollback EXIT

if [[ -e "$runtime_root/db" ]]; then
  mv "$runtime_root/db" "$backup_db"
fi
if [[ -e "$runtime_root/raw/massive" ]]; then
  mv "$runtime_root/raw/massive" "$backup_raw"
fi

mv "$incoming_db" "$runtime_root/db"
mv "$incoming_raw" "$runtime_root/raw/massive"

rm -rf "$runtime_root/staged" "$runtime_root/logs" "$runtime_root/state" "$runtime_root/market_snapshots"
mkdir -p "$runtime_root/staged" "$runtime_root/logs" "$runtime_root/state" "$runtime_root/market_snapshots"
rm -rf "$backup_db" "$backup_raw"
promotion_committed=1
trap - EXIT
rm -rf "$temp_seed_root"
REMOTE
