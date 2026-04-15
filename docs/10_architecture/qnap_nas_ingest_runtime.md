- status: active
- canonical_for: qnap_nas_ingest_runtime
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-12
- owner: shared

# QNAP NAS Ingest Runtime

## Purpose

This doc defines the QNAP/NAS-specific overnight ingest runtime.

It answers:

- where the NAS runtime lives
- which tooling the NAS uses
- how the runtime is seeded
- how the Mac controls the NAS runner without becoming a writer

## Canonical Shape

The NAS at `koga@172.16.1.74` on `Picard` becomes canonical for the overnight Massive market-data lane.

The Mac remains the SSH control plane only.

Do not run the overnight lane from the Mac once the NAS validation passes.

## Canonical NAS Layout

Use this explicit NAS layout:

- repo root: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/apps/rudedude`
- tools root: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/tools`
- runtime root: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/runtime/rudedude_data`
- secrets root: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/runtime/secrets`

Runtime subpaths:

- DB path: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/runtime/rudedude_data/db/overnight.sqlite3`
- raw root: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/runtime/rudedude_data/raw/massive`
- staged root: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/runtime/rudedude_data/staged`
- log root: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/runtime/rudedude_data/logs`
- state root: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/runtime/rudedude_data/state`
- snapshot root: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/runtime/rudedude_data/market_snapshots`

Do not run against the repo-local `apps/rudedude/data/` tree.

## Tooling Rule

Do not use the QNAP system interpreters:

- `/usr/local/bin/python` is Python `2.7.18`
- `/usr/local/Python3/bin/python3` is Python `3.7.5`

The repo now assumes modern Python syntax, so the NAS must use a project-local Python install.

Chosen tooling:

- Miniforge root: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/tools/miniforge3`
- conda env: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/tools/miniforge3/envs/rudedude`
- target Python: `3.11`
- standalone `rclone`: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/tools/rclone/bin/rclone`

The bootstrap entrypoint is:

- [`scripts/nas/bootstrap-host-tools.sh`](../../scripts/nas/bootstrap-host-tools.sh)

## Seed Rule

Seed from the existing NAS archive:

- `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/data/rudedude_data_2026-04-11.tar.zst`

Because the NAS does not ship a native `zstd` CLI, the seed extraction uses the Miniforge Python runtime on the NAS:

1. the Mac triggers the seed script over SSH
2. Miniforge Python on the NAS opens the `.tar.zst` archive with `zstandard`
3. the NAS streams the decompressed tar payload directly into local `tar`
4. the extracted seed lands in a temporary seed directory on the NAS itself

Promote only stable state:

- promote `db/`
- promote `raw/massive/`

Do not promote:

- `staged/`
- `logs/`
- `state/`

Those paths must be recreated fresh on the NAS.

The seed entrypoint is:

- [`scripts/nas/seed-runtime-from-archive.sh`](../../scripts/nas/seed-runtime-from-archive.sh)

This is an optional historical-seed lane.

It is not part of runner acceptance once the NAS DB/artifact runtime is already validated.

Promotion rule:

- extract into a temp root
- validate `db/` and `raw/massive`
- move the extracted trees into incoming paths on the same filesystem
- swap them into place with same-filesystem `mv`
- only then reset `staged`, `logs`, `state`, and `market_snapshots`

Do not delete a validated runtime tree before the extracted replacement is ready.

## Secrets Rule

Do not rely on a repo-local `.env` on the NAS.

Use one dedicated secrets root:

- env file: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/runtime/secrets/rudedude.env`
- rclone config: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/runtime/secrets/rclone.conf`

The NAS env file should define the explicit runtime roots and point `RCLONE_CONFIG` at the dedicated NAS `rclone.conf`.

The provisioning entrypoint is:

- [`scripts/nas/provision-secrets-from-local.sh`](../../scripts/nas/provision-secrets-from-local.sh)

## Canonical Manual Runner

The canonical NAS wrappers are:

- [`scripts/nas/nightly-massive-precheck.sh`](../../scripts/nas/nightly-massive-precheck.sh)
- [`scripts/nas/nightly-massive-status.sh`](../../scripts/nas/nightly-massive-status.sh)
- [`scripts/nas/nightly-massive.sh`](../../scripts/nas/nightly-massive.sh)
- [`scripts/nas/bootstrap-massive-backfill.sh`](../../scripts/nas/bootstrap-massive-backfill.sh)
- [`scripts/nas/market-snapshot-export.sh`](../../scripts/nas/market-snapshot-export.sh)

The Mac runs them over SSH, for example:

```bash
ssh koga@172.16.1.74 '/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/apps/rudedude/scripts/nas/nightly-massive-precheck.sh'
```

Do not add scheduling until the manual runner is proven stable.

## Validation Order

Run the runner acceptance sequence in this order:

1. `bootstrap-host-tools.sh`
2. `provision-secrets-from-local.sh`
3. `nightly-massive-precheck.sh`
4. `nightly-massive-status.sh`
5. one `nightly-massive.sh`
6. one `market-snapshot-export.sh`
7. one immediate rerun of `market-snapshot-export.sh` expecting `no_change`

Acceptance criteria:

- NAS Python reports `3.11.x`
- `rclone version` works in the NAS runner shell
- `rclone` can access `s3massive:flatfiles/us_stocks_sip/trades_v1`
- `runtime/rudedude_data/db/overnight.sqlite3` exists in the NAS runtime
- the first live ingest returns `completed` or `no_work`
- an immediate rerun does not create duplicate imports
- snapshot export returns `no_change` on an immediate rerun

Run `seed-runtime-from-archive.sh` only after the runner acceptance sequence passes and only if historical raw cache residency is still desired.

## Long Backfill Test

Use the same queue stack as nightly, but widen the window with `bootstrap-massive-backfill`.

Default long-run shape:

- `TARGET_TRADING_DAYS=120`
- `PRECHECK_MODE=bootstrap`
- launch from the Mac over SSH
- execute entirely on the NAS
- capture stdout/stderr into a dated file under `runtime/rudedude_data/logs`
- record the PID beside that log file
- use `setsid` on the NAS; this QNAP shell does not provide `nohup`

Recommended sequence:

1. `nightly-massive-precheck.sh` with bootstrap mode and `TARGET_TRADING_DAYS=120`
2. `nightly-massive-status.sh` with `TARGET_TRADING_DAYS=120`
3. `bootstrap-massive-backfill.sh` with `TARGET_TRADING_DAYS=120`
4. rerun `nightly-massive-status.sh`
5. `market-snapshot-export.sh`
6. immediate rerun of `market-snapshot-export.sh`, expecting `no_change`

Recommended launch shape on the NAS:

```bash
LOG_ROOT="/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/runtime/rudedude_data/logs"
RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)"
LOG_PATH="$LOG_ROOT/bootstrap_massive_backfill_${RUN_ID}.log"
PID_PATH="$LOG_ROOT/bootstrap_massive_backfill_${RUN_ID}.pid"

cd /share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/apps/rudedude
setsid /bin/sh -c 'env TARGET_TRADING_DAYS=120 /share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/apps/rudedude/scripts/nas/bootstrap-massive-backfill.sh >"$1" 2>&1' sh "$LOG_PATH" &
echo $! >"$PID_PATH"
```

This long test must continue using:

- the existing market calendar
- the existing missing-date queue logic
- `REMOTE_ROOT/{year}/{month}/{trade_date}.csv.gz`
- the canonical `overnight.sqlite3`
