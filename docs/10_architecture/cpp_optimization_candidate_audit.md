- status: active
- canonical_for: cpp_optimization_candidate_audit
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# C++ Optimization Candidate Audit

## Purpose

This audit controls when lower-level C++ work is justified for `rudedude`.

The rule is simple:

- profile first
- preserve Python orchestration
- keep native code behind narrow, stable seams
- test existing native readers and JIT options before custom C++
- do not add pybind, cffi, or package-level native integration until a measured candidate wins

The sibling `rudedude_cpp_study` repo remains the learning and parity workspace.

## Current Ranking

| Rank | Candidate seam | Current Python entrypoint | Expected bottleneck | Recommendation |
|---:|---|---|---|---|
| 1 | tick staging | `app.market_data.tick_staging.stream_ticks_to_daily_bars` | gzip CSV scan, timestamp bucketing, per-ticker aggregation | Best first production candidate if profiling confirms NAS tick files dominate runtime |
| 2 | daily import parse/normalize/validate | `app.market_data.import_runner.run_import` and `app.market_data.ingest.*` | CSV parsing, row object allocation, validation loops | Good second candidate; check SQLite and artifact writes before native work |
| 3 | exact-key index lab | archived low-level lab index backend | lookup strategy and memory tradeoffs | Best learning candidate; not a production replacement yet |
| 4 | storage prep | DB parameter tuple shaping | allocation and serialization overhead | Only after profiling proves tuple prep matters |
| 5 | math engine | `app.math_engine.*` | dense numerical kernels | Defer; NumPy/SciPy already dispatch to native kernels |
| 6 | execution | `app.execution.*` | broker I/O and state orchestration | Reject as C++ target; keep control plane in Python |

## Profiling Harness

Use the profile helper before any native implementation claim:

```bash
./.venv/bin/python scripts/profile_cpp_candidates.py tick-staging \
  --input-path /path/to/ticks.csv.gz \
  --output-dir /tmp/rudedude_tick_profile

./.venv/bin/python scripts/profile_cpp_candidates.py daily-import-core \
  --input-dir /path/to/daily_csvs \
  --db-path /tmp/rudedude_import_profile.sqlite3

./.venv/bin/python scripts/profile_cpp_candidates.py index-lab \
  --row-count 100000 \
  --lookup-count 100000
```

Use the tick-staging bake-off before treating custom C++ as a serious production candidate:

```bash
./.venv/bin/python scripts/profile_cpp_candidates.py tick-staging-bakeoff \
  --input-path /path/to/ticks.csv.gz \
  --output-root /tmp/rudedude_tick_bakeoff
```

Use the real raw-tick closeout before drawing production conclusions:

```bash
./.venv/bin/python scripts/profile_cpp_candidates.py real-raw-tick-closeout \
  --input-path /path/to/raw/ticks.csv.gz \
  --output-root /tmp/rudedude_raw_tick_closeout \
  --cache-label coldish
```

The harness emits JSON with:

- `candidate`
- input/output contract
- timing
- row or lookup throughput
- environment metadata
- `native_integration_decision = not_authorized_by_profile_harness`

The harness may read NAS paths, but CI must use generated fixtures only.

Tick-staging bake-off reports compare normalized typed bar rows and counters, not raw CSV text. Python remains the oracle. DuckDB is allowed to become a semantic candidate only when it preserves source-order open/close semantics, market-date bucketing, ticker allowlist semantics, market-hours filtering, and skip counters. PyArrow and Polars remain native-reader candidates only if they can preserve the same contract. Numba is `compute_kernel_only`; it is not a full gzip CSV, string parsing, ticker filtering, and timestamp-bucketing replacement.

DuckDB staging must keep Python as the default production engine until fixture parity and explicit real-sample validation both pass. DuckDB source-order handling is part of the contract: open and close are based on source file row order, not timestamp sort. Speed numbers without a parity label are not decision evidence.

A real raw Massive tick `.csv.gz` sample is mandatory for production-relevant conclusions. Staged daily CSVs, sidecar DBs, canonical bars, and imported daily bars are invalid substitutes. If no raw tick sample is available, the closeout status must be `blocked_no_raw_tick_sample`; the next task is data-access plumbing, not optimization.

## Native Integration Gate

C++ integration is authorized only after all of the following are true:

- profiling identifies one dominant hot path
- the input/output contract is stable and tested
- a Python baseline remains the source of truth
- parity tests prove identical output on fixtures
- batching/prepared-statement improvements have been considered first where storage is involved
- existing native readers or JIT options have failed to close the measured gap without semantic drift

Until then, C++ work belongs in the study repo or in isolated benchmark code, not the production package.
