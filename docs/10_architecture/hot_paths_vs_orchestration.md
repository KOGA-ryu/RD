- status: active
- canonical_for: hot_paths_vs_orchestration
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Hot Paths Vs Orchestration

## Purpose

This file defines the performance boundary inside `rudedude`.

Its job is to separate:

- repeated compute and payload-movement paths that may justify specialized optimization
- semantic control-plane and repo-operation paths that should stay explicit, readable, and easy to validate

This distinction prevents three common failures:

1. optimizing the wrong parts of the system
2. letting performance pressure weaken contracts, lineage, or timing semantics
3. confusing large payload materialization with semantic artifact identity

## Core Principle

Only optimize code that is both:

- materially repeated at runtime or build time
- materially relevant to throughput, latency, memory pressure, storage pressure, or cost

Everything else should default to clarity, explicitness, and traceability.

In this system, performance work exists to support the artifact graph. It does not replace it.

## The Boundary

A path is **hot** when it performs repeated numerical work or repeated large-scale data movement over historical payloads.

A path is **orchestration** when it:

- validates contracts
- validates typed IDs or parent links
- manages semantic manifests
- coordinates stage execution
- records materialization provenance
- manages repo-control surfaces

Hot paths are candidates for:

- vectorization
- careful memory layout choices
- lower-level implementations where justified
- partition-aware I/O tuning
- benchmark-driven refinement

Orchestration paths are candidates for:

- readability
- strong validation
- explicit logging and error handling
- maintainable interfaces
- fast iteration and low cognitive load

## Important Architectural Split

`rudedude` distinguishes between:

1. **semantic entries**
2. **materialization provenance**
3. **payload computation and payload movement**

### Semantic entries

These define the durable meaning of an artifact or definition object.

Examples:

- typed IDs
- direct parent links
- semantic manifests
- deterministic content hashes
- contract-level artifact identity

These are orchestration concerns, not hot-path concerns.

### Materialization provenance

These record how or where a payload was written or observed during a concrete execution.

Examples:

- storage references
- runtime timestamps
- materialization paths
- environment references
- execution-local audit details

These are also orchestration concerns, even when they describe large payloads.

### Payload computation and payload movement

These are the row-heavy kernels and large artifact read/write paths that dominate runtime.

Examples:

- range scans
- rolling-window feature loops
- forward-window label loops
- dataset row assembly
- fold-membership materialization
- batch scoring
- simulation event processing
- large payload encoding and decoding

These are the places where optimization effort belongs.

## Hot Path Classes

The following are hot-path classes in `rudedude`.

### 1. Canonical bar normalization and ingestion loops

Examples:

- row parsing for large raw market-data batches
- timestamp normalization over large files
- duplicate detection over large normalized streams
- canonical row emission over partitioned histories

Why hot:

- row counts can be very large
- parsing and normalization are repeated across full source histories
- poor implementations magnify I/O and CPU cost immediately

### 2. Historical retrieval and range-scan paths

Examples:

- ordered `(symbol, timeframe, ts)` range reads
- lookback-window reads for feature generation
- forward-window reads for label generation
- replay reads for simulation
- partition-pruned reads for dataset assembly

Why hot:

- these paths sit underneath multiple downstream stages
- the same inefficient access pattern taxes features, labels, datasets, predictions, and simulation

### 3. Feature generation kernels

Examples:

- rolling statistics
- windowed aggregations
- resampling and alignment work
- cross-sectional feature assembly where explicitly supported
- feature-window boundary calculation

Why hot:

- these are repeated over large time series
- they often dominate CPU cost in ML dataset preparation

### 4. Label generation kernels

Examples:

- forward-return computation
- barrier or event-resolution scans
- fixed-horizon target materialization
- label-window boundary calculation

Why hot:

- forward-window logic is repeated per observation
- naive implementations multiply lookahead and branching cost

### 5. Dataset assembly and membership materialization

Examples:

- feature/label joins on observation keys
- primary-row materialization
- fold-membership materialization
- purge and embargo filtering
- flat column materialization for model-ready rows

Why hot:

- this is where multiple large artifacts meet
- sort, join, and write costs can dominate quickly
- duplicated row payloads across folds would waste both CPU and storage

### 6. Large payload encoding, decoding, and partition writes

Examples:

- writing large canonical-bar partitions
- writing feature-set partitions
- writing label-set partitions
- writing dataset primary-row payloads
- writing fold-membership payloads
- reading or writing large simulation ledgers or timeseries

Why hot:

- these paths move large volumes of bytes
- payload layout and encoding choices can dominate end-to-end cost even when control-plane metadata is small

### 7. Training compute loops

Examples:

- model fitting
- fold-by-fold evaluation
- repeated candidate scoring during selection
- transform application over large matrices

Why hot:

- fitting and repeated fold evaluation can dominate total runtime
- large matrix operations and repeated training passes are computationally expensive by definition

### 8. Prediction scoring and availability materialization

Examples:

- batched inference over scored datasets
- fitted transform application at inference time
- prediction output column materialization over many rows
- `prediction_available_ts` computation and payload writeout

Why hot:

- scoring is repeated row-level work over potentially large datasets
- prediction payload generation is often more performance-sensitive than registry updates or manifest writes

### 9. Simulation event-processing and replay kernels

Examples:

- decision evaluation over many timestamps
- `first_actionable_ts` gating
- order generation under capital constraints
- fill resolution
- mark-to-market valuation over portfolio timeseries
- summary-metric generation from large ledgers or timeseries

Why hot:

- simulation is repeated event processing over historical timelines
- poor loop design compounds quickly across folds, specs, and model comparisons

## Orchestration Classes

The following are orchestration classes in `rudedude`.

### 1. Semantic manifest and registry operations

Examples:

- typed-ID validation
- parent-link validation
- semantic manifest validation
- semantic-entry registration
- reverse-lookup indexing

Why orchestration:

- correctness and explicitness matter more than micro-optimization
- volumes are small relative to row-level payload processing
- these operations define identity and lineage rather than dominant byte movement

### 2. Materialization-provenance recording

Examples:

- recording storage references
- recording runtime audit timestamps
- recording environment or execution metadata
- linking payload materializations back to semantic entries

Why orchestration:

- these paths describe payloads but do not perform the dominant repeated kernels
- they must remain explicit and easy to validate

### 3. Stage runners and workflow coordination

Examples:

- build entrypoints
- run coordination
- config loading
- stage wrappers
- batch selection logic
- retry or failure coordination

Why orchestration:

- these coordinate work rather than performing the dominant data-processing loops

### 4. Repo operating surfaces

Examples:

- phase docs
- task briefs
- question packets
- review docs
- ADRs
- doc index maintenance

Why orchestration:

- these are control-plane artifacts for humans and agents
- performance is irrelevant compared with clarity and consistency

### 5. Reporting and inspection paths

Examples:

- summary tables
- lineage inspection views
- debugging helpers
- validation summaries
- review outputs

Why orchestration:

- these are operator-facing surfaces, not repeated numerical kernels

### 6. CLI and helper utilities

Examples:

- command dispatch
- argument parsing
- convenience scripts
- migration wrappers

Why orchestration:

- they initiate work but do not usually dominate runtime cost

## Explicit Rule: Contracts And Semantic Entries Are Not Hot Paths

Contract enforcement, lineage checks, typed-ID validation, and semantic-manifest validation must not be weakened merely because downstream compute is expensive.

If a hot path needs a faster representation, optimize the hot path implementation while preserving:

- artifact identity
- direct-parent correctness
- point-in-time semantics
- deterministic content hashing
- semantic-entry versus materialization-provenance separation

Performance pressure is not a justification for semantic shortcuts.

## Explicit Rule: Payload Shape May Be Optimized, Artifact Meaning May Not

Large payload surfaces may change layout for performance reasons.

Examples:

- partition strategy changes
- columnar encoding changes
- row-group size changes
- on-disk payload decomposition changes

But those changes must not silently alter:

- semantic manifests
- typed IDs
- artifact class meaning
- dataset primary-row versus fold-membership semantics
- `prediction_available_ts` meaning
- `first_actionable_ts` enforcement boundary

## Explicit Rule: Timing Boundaries Are Semantic, Not Performance Knobs

The following timing boundaries are architectural semantics, not optional performance shortcuts:

- feature availability at or before `as_of_ts`
- label-window semantics after the anchor
- prediction availability at `prediction_available_ts`
- simulation actionability at `first_actionable_ts`

Hot-path implementations may accelerate the surrounding computation, but they must not collapse or blur these boundaries.

## Optimization Priority Order

When performance work is needed, optimize in this order.

### 1. Data access shape

Questions:

- are we scanning contiguous ranges efficiently
- are partitions aligned with dominant access patterns
- are we performing accidental full scans
- are we moving too much data across stage boundaries

This comes first because bad I/O shape can dominate all later optimizations.

### 2. Payload shape and duplication control

Questions:

- are we materializing payloads in a layout that matches downstream access
- are we duplicating primary dataset rows across folds unnecessarily
- are we forcing full-payload reads when membership-only reads would suffice
- are we paying avoidable serialization or encoding costs

This comes early because payload shape strongly affects both compute and storage pressure.

### 3. Algorithmic structure

Questions:

- are we doing redundant passes
- are windows recomputed unnecessarily
- are we materializing more state than needed
- can we replace quadratic work with linear or near-linear work

### 4. Memory behavior

Questions:

- are we loading unnecessarily large artifacts into RAM
- are we copying data repeatedly
- are we forcing expensive object-level representations where columnar or array layouts would suffice

### 5. Inner-loop implementation

Questions:

- should this loop be vectorized
- should this path move to NumPy, Polars, PyArrow, Rust, or C++
- is the Python object model the real bottleneck here

### 6. Parallelism

Questions:

- can the work be partitioned safely by symbol, timeframe, fold, or artifact partition
- will parallelism preserve determinism and resource control
- are we hiding an algorithm or I/O problem behind more workers

Parallelism should not be the first answer to poor data shape or poor algorithms.

## Preferred Language And Runtime Posture

### Keep orchestration in a high-clarity layer

Default orchestration language should remain the easiest layer for:

- explicit semantic manifests
- validation
- doc-aligned workflow control
- operational debugging
- materialization-provenance recording

For this repo, that generally means keeping orchestration in Python-level code unless a very specific reason exists otherwise.

### Move only justified kernels downward

Lower-level implementation candidates include only the truly repeated, measurement-backed kernels such as:

- parsing and normalization kernels
- range-scan transforms
- rolling-window feature kernels
- forward-window label kernels
- heavy dataset assembly joins
- large payload encoding and decoding paths
- batched scoring kernels
- simulation event kernels

A move to Rust, C++, or another lower-level layer must be justified by measurement, not by aesthetics.

## Measurement Policy

No path should be called “hot” in a way that changes architecture or implementation policy without evidence.

Evidence may include:

- benchmark results on representative fixtures
- wall-clock stage timings
- memory profiles
- I/O statistics
- payload-size statistics
- repeated operator pain on realistic artifact sizes

Microbenchmarks are allowed, but they do not override whole-stage behavior. A faster inner loop on a toy fixture does not justify semantic or architectural changes by itself.

## Anti-Patterns

The repo should avoid all of the following.

### Premature low-level rewrites

Do not rewrite orchestration code in a lower-level language just because the project is performance-sensitive overall.

### Semantic shortcuts for speed

Do not remove:

- direct parent links
- semantic manifests
- fold-membership data
- point-in-time checks
- timing-boundary enforcement
- reproducibility metadata

just to shorten runtime.

### Conflating semantic entries with materialization provenance

Do not let runtime storage details become part of semantic identity just because they are nearby in the implementation.

### Hiding expensive work inside orchestration code

Do not let runners, registry helpers, or provenance writers quietly absorb large row-level processing loops. If they do, they are no longer orchestration and should be treated accordingly.

### Treating all data work as equally hot

Not every loop over rows deserves low-level optimization. Optimize the loops that dominate end-to-end cost on representative workloads.

### Duplicating dataset payloads for fold convenience

Do not duplicate full primary dataset rows across folds just to make downstream consumption simpler. The dataset primary-row versus fold-membership split is a semantic and performance win, and should be preserved.

### Collapsing prediction availability into simulation actionability

Do not treat `prediction_available_ts` and `first_actionable_ts` as interchangeable merely to simplify implementation. Their separation is architectural.

## Architecture Consequences

This boundary implies all of the following.

### Storage strategy must favor hot payload paths

Storage must be organized for:

- ordered range reads
- partition-friendly retrieval
- bounded-memory streaming
- efficient payload decomposition

not for convenience-only object graphs.

### Semantic entries must stay small, explicit, and backend-independent

Semantic entries and manifest validation should stay easy to inspect and easy to move across storage backends.

### Stage APIs should isolate kernels from control flow

A stage should make it possible to swap a slow kernel for a faster one without rewriting:

- semantic manifest rules
- lineage registration
- typed-ID validation
- materialization-provenance recording
- doc-facing phase logic

### Performance work should accumulate where reuse is highest

Optimizing canonical retrieval, feature generation, dataset assembly, scoring, or simulation usually yields more platform-wide leverage than optimizing isolated helper scripts.

## What Counts As Success

This architecture is succeeding when:

- hot paths are identifiable and measurable
- orchestration code remains readable and explicit
- performance work improves repeated kernels without weakening semantics
- semantic entries stay stable while payload layouts evolve
- lower-level kernels can be introduced surgically
- phase and contract docs remain stable while inner implementations change

## Related Docs

- [../../endgame.md](../../endgame.md)
- [system_overview.md](system_overview.md)
- [data_flow.md](data_flow.md)
- [storage_strategy.md](storage_strategy.md)
- [artifact_lineage.md](artifact_lineage.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)
- [../20_contracts/canonical_bars.md](../20_contracts/canonical_bars.md)
- [../20_contracts/feature_store.md](../20_contracts/feature_store.md)
- [../20_contracts/label_store.md](../20_contracts/label_store.md)
- [../20_contracts/dataset_builder.md](../20_contracts/dataset_builder.md)
- [../20_contracts/prediction_artifacts.md](../20_contracts/prediction_artifacts.md)
- [../20_contracts/simulation_runs.md](../20_contracts/simulation_runs.md)
