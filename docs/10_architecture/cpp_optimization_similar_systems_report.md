- status: active
- canonical_for: cpp_optimization_similar_systems_report
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# Similar Systems and Existing Builds for `rudedude` C++ Candidate Audit

## Goal

This note packages the research on systems and libraries that already solve problems similar to the seams identified in `cpp_optimization_candidate_audit.md`.

The objective is not to justify immediate native integration.
It is to answer a narrower question:

**What already-built systems, libraries, or architecture patterns should be tested before writing custom C++ for `rudedude`?**

---

## Executive Takeaway

The current audit ranking is directionally correct.
The strongest already-built alternatives to custom native code are:

1. **DuckDB** for CSV ingestion and bulk staging
2. **Apache Arrow / PyArrow CSV** for multithreaded batched parsing
3. **Polars** for eager or lazy CSV scanning
4. **Numba** for hot-loop acceleration while preserving Python orchestration
5. **NautilusTrader / LEAN** as architecture references for native-core + Python-control-plane systems
6. **SQLite transaction / WAL / prepared-statement tuning** before any native work on the import path
7. **KX / kdb+ tick architecture** as a reference for staged ingestion, publishing, and bar-generation pipelines

The practical meaning for `rudedude` is simple:

- benchmark existing native readers and JIT options first
- fix storage/write-path behavior before writing custom native code
- keep native work behind one narrow seam only if profiling proves a dominant hot path remains

---

## 1. Closest Existing Systems By Seam

### A. Tick staging

**Closest existing patterns**

- **PyArrow CSV**: multithreaded CSV reading, automatic `.gz` decompression, batch/incremental reading
- **DuckDB CSV import**: direct CSV scanning, schema inference, `COPY`, persistent-table creation
- **Polars**: eager `read_csv`, batched reads, lazy `scan_csv`
- **KX tick / bar-generation pipelines**: staged feed handling, tickerplant logging, downstream consumers, separate bar-generation pipelines

**What this means for `rudedude`**

Before writing C++ for `app.market_data.tick_staging.stream_ticks_to_daily_bars`, test:

- current Python baseline
- Numba-compiled hot loop
- PyArrow batched CSV path with explicit schema
- DuckDB staging path
- optional Polars scan path

If one of those closes most of the gap, custom native code is not yet justified.

### B. Daily import parse / normalize / validate

**Closest existing patterns**

- **DuckDB** bulk CSV loading + table creation
- **PyArrow** typed parsing + record-batch flow
- **SQLite** prepared statements, batched transactions, WAL tuning

**What this means for `rudedude`**

If `app.market_data.import_runner.run_import` is slow, the first suspects should be:

- CSV parse overhead
- row-object allocation
- transaction shape
- prepared-statement reuse
- write/index timing

Do not jump to C++ until the write path is known not to be the bottleneck.

### C. Exact-key index lab

**Closest existing patterns**

- low-level in-memory lookup benchmarks
- sorted-key vs dict-hash tradeoff labs
- Arrow / Polars / DuckDB are less directly relevant here than direct backend comparison

**What this means for `rudedude`**

Keep this as a learning seam until one backend wins on:

- real lookup distribution
- memory footprint
- predictable parity

It should not become a production replacement just because synthetic microbenchmarks look flattering.

### D. Math engine

**Closest existing patterns**

- NumPy / SciPy already dispatch large numerical kernels to native implementations
- Numba can JIT custom loops that do not fit vectorized NumPy well

**What this means for `rudedude`**

Do not prioritize C++ for `app.math_engine.*` until profiling proves NumPy/SciPy-backed paths are still the dominant bottleneck.

### E. Execution

**Closest existing patterns**

- NautilusTrader and LEAN both keep execution/control-plane orchestration out of custom per-strategy native glue

**What this means for `rudedude`**

Execution is still the wrong C++ target.
Keep order orchestration, state transitions, journaling, and broker control in Python.

---

## 2. Architecture Patterns Worth Copying

### Pattern 1: Native core, Python control plane

**Examples:** NautilusTrader, LEAN

Shared lessons:

- native language is used for the mission-critical or performance-sensitive core
- Python remains the strategy/orchestration layer
- boundaries are explicit and narrow
- adapters and runtime modes are modular

**For `rudedude`**

If native code ever enters production, the right pattern is:

- one narrow seam
- Python orchestration remains source of truth
- parity fixtures stay mandatory
- no broad package-level native spread

### Pattern 2: Existing native engine first, custom native second

**Examples:** DuckDB, Arrow, Polars

Shared lessons:

- let a mature ingestion engine take the first swing at CSV/gzip parsing
- use typed/batched readers before custom code
- exploit lazy scanning and batch streaming where possible

**For `rudedude`**

This is the first production-worthy experiment set for tick staging and daily import.

### Pattern 3: JIT before extension module

**Examples:** Numba, VectorBT

Shared lessons:

- profile real workloads first
- keep Python interfaces stable
- move only hot loops into JITed code
- retain easy debugging and packaging

**For `rudedude`**

Numba is probably the cheapest serious experiment for tick bucketing/aggregation before any pybind-style move.

### Pattern 4: Storage and transaction shape first

**Examples:** SQLite docs / WAL / prepared statements

Shared lessons:

- batching and transactions often matter more than parser cleverness
- prepared statements are table stakes
- WAL is a behavior change that must be chosen deliberately

**For `rudedude`**

Do not confuse write-path inefficiency with proof that a parse loop needs C++.

### Pattern 5: Staged ingestion and downstream derivation

**Examples:** KX / kdb+ tick architecture and bar-generation pipelines

Shared lessons:

- ingest, publish, and persist responsibilities are separated
- downstream bar generation can be scheduled or pipelined
- not every derived aggregation belongs in the first ingest pass

**For `rudedude`**

Generate the minimum canonical outputs first.
Derive secondary bars or analytics later when possible.

---

## 3. Recommendation Matrix For `rudedude`

| Seam | First experiment | Second experiment | Native C++ only if... |
|---|---|---|---|
| Tick staging | Numba loop | PyArrow / DuckDB / Polars bake-off | one seam still dominates after JIT + reader bake-off |
| Daily import | transaction + prepared-statement audit | DuckDB / Arrow parse comparison | parse/normalize loop still dominates after write-path fixes |
| Exact-key index lab | backend bake-off on real lookup patterns | memory-profile comparison | one backend wins clearly and contract is stable |
| Math engine | profile NumPy/SciPy path | Numba custom kernel where needed | dense kernels still dominate and are not already native-backed |
| Execution | none | none | reject as native target |

---

## 4. Best Concrete Next Step

Run one controlled bake-off document, not another philosophy debate.

### Proposed benchmark pack

For `tick_staging`:

- current Python implementation
- `@njit` Numba version
- PyArrow CSV batched path
- DuckDB CSV staging path
- optional Polars scan path

Capture for each:

- input contract
- fixture size
- row count
- wall-clock runtime
- rows/sec
- peak memory if available
- parity result vs Python source of truth
- operational complexity notes

For `daily import`:

- current Python path with current transaction behavior
- same path with explicit batched transaction and prepared-statement emphasis
- parse-only comparison with DuckDB / Arrow if needed

Do not authorize native integration until one candidate wins clearly on real fixtures and still preserves contract stability.

---

## 5. Bottom Line

The audit stance is correct.

The smartest path is:

1. **profile current seams**
2. **test already-built native readers / JIT options**
3. **fix SQLite/write-path behavior**
4. **only then consider custom native code in the study repo**
5. **promote one narrow seam only if it still wins after parity-checked profiling**

That keeps `rudedude` from becoming a native-optimization hobby project before it has earned the right.

---

## Source List

Official docs reviewed for this note:

- DuckDB CSV Import: https://duckdb.org/docs/stable/data/csv/overview
- Apache Arrow Python CSV: https://arrow.apache.org/docs/python/csv.html
- Apache Arrow C++ CSV: https://arrow.apache.org/docs/cpp/csv.html
- Polars CSV user guide: https://docs.pola.rs/user-guide/io/csv/
- Polars read_csv / scan_csv reference: https://docs.pola.rs/api/python/stable/reference/api/polars.read_csv.html
- Numba performance tips: https://numba.pydata.org/numba-doc/dev/user/performance-tips.html
- VectorBT getting started: https://vectorbt.dev/
- NautilusTrader architecture: https://nautilustrader.io/docs/nightly/concepts/architecture
- NautilusTrader Rust / Python bindings guide: https://nautilustrader.io/docs/latest/developer_guide/rust/
- LEAN engine docs: https://www.lean.io/docs/v2/lean-engine/getting-started
- LEAN Python architecture docs: https://www.quantconnect.com/docs/v2/writing-algorithms/key-concepts/python-and-lean
- SQLite WAL docs: https://sqlite.org/wal.html
- SQLite PRAGMA docs: https://sqlite.org/pragma.html
- SQLite prepared statement docs: https://sqlite.org/c3ref/prepare.html
- SQLite prepared statement object docs: https://sqlite.org/c3ref/stmt.html
- KX tick.q / tickerplant docs: https://code.kx.com/kdb-x/reference/tickq.html
- KX architecture docs: https://code.kx.com/q/architecture/
- KX bar-generation docs: https://code.kx.com/insights/accelerators/fsi/ice-fi-daily-bargeneration.html
