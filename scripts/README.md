- status: active
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-05
- owner: shared

# Scripts

This folder is reserved for helper scripts that support build phases, verification, or artifact inspection.

Rules:

- scripts do not own production business logic
- scripts must name the phase or subsystem they support
- scripts that change persistent state must be documented in the relevant task brief
- if a script becomes part of the product workflow, its implementation belongs under `app/` and the script should become a thin wrapper

Current helper scripts:

- `validate_docs.py`: validates markdown metadata headers, portable links, canonical-doc links to superseded docs, and `active/` folder status rules
- `stream_ticks_to_daily_bars.py`: thin wrapper over `app.market_data.tick_staging` that streams a gzipped tick-trades CSV into per-ticker daily OHLCV CSV files compatible with the current market-data importer; Python remains the default engine, with opt-in `--engine duckdb` for semantic parity staging experiments
- `sync_massive_flatfiles.sh`: thin operational helper around `rclone` for syncing a bounded slice of Massive flat files into a local staging directory using the Massive S3-compatible endpoint
- `run_massive_day_batch.sh`: resumable operational helper that downloads, stages, and imports one or more Massive daily trade files in sequence using the configured `s3massive` rclone remote
- `profile_cpp_candidates.py`: profiling and bake-off helper for C++ optimization candidate seams; it records Python baseline timings for tick staging, daily import core, exact-key index strategies, tick-staging native-reader/JIT alternatives, and real raw-tick closeout blockers before any native integration is authorized
- `nas/`: NAS/QNAP operational bundle for the manual overnight lane, including host bootstrap, secret provisioning, seed promotion, and canonical NAS runner wrappers
- `launchd/com.rudedude.nightly_massive.plist.template`: launchd template for running the new `nightly-massive` app entrypoint at `01:00`
- `systemd/rudedude-nightly-massive.service.template`: Linux systemd service template for the ingest server nightly run, chained to snapshot export on success
- `systemd/rudedude-nightly-massive.timer.template`: Linux systemd timer template for the ingest server nightly run at `01:00`
- `systemd/rudedude-market-snapshot.service.template`: Linux systemd service template for exporting a canonical market snapshot

Massive sync environment:

- the sync helper will auto-load a repo-local `.env` file if present
- `.env` is ignored by git in this repo
- `.env.example` documents the expected variable names

Staging policy:

- staged outputs are immutable by semantic lane and date, for example `staged/marketdate/2025-11-05`
- a staged date directory is considered complete only when both `manifest.json` and `_COMPLETE` exist
- the batch runner refuses to mutate a staged path that has files but no completion marker
- if staging semantics change, corrected data must go to a fresh DB lane or a deliberate replace workflow
- naive re-import into an old DB lane is not a correction mechanism

Staged manifest contract:

- `artifact_type`: always `staged_daily_bars`
- `manifest_version`: currently `v1`
- `semantic_lane`: stage semantics such as `marketdate`
- `input_path`: raw source file used for staging
- `output_dir`: staged directory written by the run
- `rows_read`, `rows_skipped`, `skip_reason_counts`, `symbols_written`, `daily_bar_rows_written`
- `bucket_timezone`: currently `America/New_York`
- `filters`: applied stage filters, including ticker allowlist presence and `market_hours_only`
- `skip_reason_counts`: structured skip accounting for `ticker_allowlist`, `market_session`, and malformed rows
- `completion_state`: `complete`
- `completed_at`: UTC completion timestamp

Selective staging:

- `stage-ticks` supports ticker filtering via `--ticker-file`
- `stage-ticks` supports `--market-hours-only` to exclude trades outside `09:30` to `16:00` America/New_York
- `stage-ticks` supports opt-in `--engine duckdb`; do not treat DuckDB speed as evidence unless parity is reported beside it
- the batch runner honors `MARKET_HOURS_ONLY=true`
- `nightly-massive` computes a bounded recent trading-day backlog automatically and writes one JSON run report per execution under the configured log root
- `nightly-massive` uses one lock file and one minimum-free-space guard before new downloads begin
- the Linux nightly systemd service is intended to run `market-snapshot-export --skip-if-no-change` immediately after a successful ingest run
- `market-snapshot-export` publishes an immutable market snapshot containing only the market-data SQLite DB plus `market_data_artifacts`
- `market-snapshot-sync` pulls a verified snapshot into an ML-box cache from a local path or `rsync`/SSH source
- `ml-workspace-refresh` creates or reuses a versioned local ML workspace cloned from one verified snapshot

Three-machine runtime:

- the ingest server is canonical for market data only
- the ML box is canonical for downstream feature/label/dataset/training/prediction/simulation artifacts
- the dev Mac should keep only code plus tiny sample data
- do not open a live SQLite DB over a network mount; use snapshot export and pull instead
