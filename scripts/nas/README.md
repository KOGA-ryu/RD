- status: active
- canonical_for: nas_runner_scripts
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-12
- owner: shared

# NAS Runner Scripts

This folder holds the QNAP/NAS-specific operational scripts for the overnight Massive lane.

Operating model:

- the NAS is the only canonical writer for the overnight ingest lane
- the Mac is only the SSH control plane
- runner commands must use explicit NAS runtime roots, not repo-local `data/`

Files:

- `bootstrap-host-tools.sh`: run on the NAS to install Miniforge, build the `rudedude` Python 3.11 env, install repo requirements, install standalone `rclone`, and create the runtime directory skeleton
- `provision-secrets-from-local.sh`: run on the Mac to push the local `rclone.conf` and a dedicated `rudedude.env` into the NAS secrets root
- `seed-runtime-from-archive.sh`: optional historical-seed helper that triggers a NAS-local decompress of `rudedude_data_2026-04-11.tar.zst`, validates `db/` and `raw/massive`, and promotes them with same-filesystem `mv` semantics without deleting the validated runtime first
- `common.sh`: shared path/env helpers used by the NAS runner entrypoints
- `nightly-massive-precheck.sh`: canonical NAS wrapper for `nightly-massive-precheck`
- `nightly-massive-status.sh`: canonical NAS wrapper for `nightly-massive-status`
- `nightly-massive.sh`: canonical NAS wrapper for `nightly-massive`
- `bootstrap-massive-backfill.sh`: canonical NAS wrapper for `bootstrap-massive-backfill`
- `market-snapshot-export.sh`: canonical NAS wrapper for `market-snapshot-export --skip-if-no-change`

Canonical paths:

- repo: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/apps/rudedude`
- tools: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/tools`
- runtime: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/runtime/rudedude_data`
- secrets: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/runtime/secrets`

Manual bootstrap order:

1. sync this `scripts/nas/` folder and the NAS runbook to the NAS repo copy
2. run `bootstrap-host-tools.sh` on the NAS
3. run `provision-secrets-from-local.sh` on the Mac
4. run the NAS wrappers over SSH in this order:
   - `nightly-massive-precheck.sh`
   - `nightly-massive-status.sh`
   - `nightly-massive.sh`
   - `market-snapshot-export.sh`
5. run `seed-runtime-from-archive.sh` only if you want the historical raw cache and archived DB lane resident on the NAS runtime

Long backfill test order:

1. set `TARGET_TRADING_DAYS=120`
2. set `PRECHECK_MODE=bootstrap`
3. run `nightly-massive-precheck.sh`
4. run `nightly-massive-status.sh`
5. run `bootstrap-massive-backfill.sh`
6. rerun `nightly-massive-status.sh`
7. run `market-snapshot-export.sh` twice, expecting `no_change` on the second run

Detach rule on QNAP:

- this NAS does not provide `nohup`
- use `setsid` for detached long runs
- capture stdout/stderr into a dated file under `runtime/rudedude_data/logs`
- record the PID beside that log file
