- status: completed
- canonical_for: phase_01_definition
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Phase 01: Market Data Foundation

## Purpose

Phase 01 was the first code-bearing implementation phase for `rudedude`.

Its job is to turn the now-locked market-data contracts into one bounded, trusted executable slice that proves the system can ingest raw historical market data, materialize canonical bars, preserve truthful execution provenance, and support later reuse by the feature and label layers.

## Phase Status

Phase 01 is complete and accepted in principle for control purposes.

This file is the historical phase definition for the first implementation slice.

The controlling historical surfaces for this phase are:

- current phase control: [../../current_phase.md](../../current_phase.md)
- completed task brief: [../40_task_briefs/completed/task_phase_01_market_data.md](../40_task_briefs/completed/task_phase_01_market_data.md)
- accepted review: [../60_reviews/accepted/review_phase_01_market_data.md](../60_reviews/accepted/review_phase_01_market_data.md)

## Phase Goal

Implement the first end-to-end market-data slice that can:

- ingest one bounded supported raw market-data input shape
- register a deterministic `raw_market_data_batch`
- execute one declared `canonical_bar_spec`
- materialize a deterministic `canonical_bar_set`
- materialize a truthful `import_run`
- materialize a truthful `rejected_raw_row_log`
- support exact-key and ordered time-range retrieval over canonical bars
- preserve the semantic-entry versus execution-materialization boundary required by the v2 lineage model
- do all of the above under the locked market-data, typed-ID, lineage, and storage contracts

This phase is not about building the whole platform. It is about establishing the first trustworthy executable artifact chain.

## Why This Phase Existed

Phase 00 established the repo’s control plane and locked the first substantial contract layer.

Phase 01 existed because the project needed proof in code that:

- semantic market-data artifacts can be built without collapsing into ad hoc scripts
- execution provenance can remain truthful without contaminating artifact identity
- canonical timestamp, rejection, duplicate, and retrieval semantics are strong enough for later feature and label reuse
- the repo can move from docs-first planning into bounded implementation without widening scope

If this phase is done well, later phases for features, labels, datasets, training, prediction, and simulation inherit a proven executable pattern instead of inventing their own.

## Canonical Inputs

This phase is governed by:

- [../../endgame.md](../../endgame.md)
- [../../current_phase.md](../../current_phase.md)
- [../../repo_map.md](../../repo_map.md)
- [../../method.md](../../method.md)
- [../doc_index.md](../doc_index.md)
- [../10_architecture/system_overview.md](../10_architecture/system_overview.md)
- [../10_architecture/artifact_lineage.md](../10_architecture/artifact_lineage.md)
- [../10_architecture/data_flow.md](../10_architecture/data_flow.md)
- [../10_architecture/module_responsibilities.md](../10_architecture/module_responsibilities.md)
- [../10_architecture/storage_strategy.md](../10_architecture/storage_strategy.md)
- [../10_architecture/hot_paths_vs_orchestration.md](../10_architecture/hot_paths_vs_orchestration.md)
- [../20_contracts/raw_market_data_batch.md](../20_contracts/raw_market_data_batch.md)
- [../20_contracts/canonical_bar_spec.md](../20_contracts/canonical_bar_spec.md)
- [../20_contracts/canonical_bars.md](../20_contracts/canonical_bars.md)
- [../20_contracts/import_run.md](../20_contracts/import_run.md)
- [../20_contracts/rejected_raw_row_log.md](../20_contracts/rejected_raw_row_log.md)
- [../20_contracts/retrieval_contract.md](../20_contracts/retrieval_contract.md)
- [../20_contracts/market_data_invariants.md](../20_contracts/market_data_invariants.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)

## Question Packet Status

There is no canonical active question packet required at phase activation.

A question packet should be opened only if implementation exposes a real blocker such as:

- a contradiction between `raw_market_data_batch`, `canonical_bar_spec`, `canonical_bar_set`, `import_run`, or `rejected_raw_row_log`
- a missing registry or typed-ID boundary required for implementation
- an unresolved storage or retrieval choice that cannot be settled from the active contracts

Routine implementation uncertainty is not, by itself, a reason to open a packet.

## Scope In

- one bounded supported raw input shape suitable for fixture-driven implementation
- first-pass handling of `raw_market_data_batch` for that input shape
- first-pass execution of `canonical_bar_spec` for that input shape
- deterministic normalization into canonical OHLCV rows
- deterministic semantic registration of `canonical_bar_set`
- truthful execution-materialization of `import_run`
- truthful audit materialization of `rejected_raw_row_log`
- deterministic invalid-row rejection behavior
- deterministic identical-duplicate collapse behavior where declared
- deterministic conflicting-duplicate failure or precedence behavior where declared
- exact-key retrieval by `(symbol, timeframe, ts)`
- ordered time-range retrieval by `(symbol, timeframe, ts_start, ts_end)`
- minimal lineage-registry support required to register semantic entries and execution/materialization provenance separately for this slice
- typed-ID and manifest support required for this slice
- targeted fixtures and tests for the above

## Scope Out

- feature generation
- label generation
- dataset building
- training
- prediction generation
- simulation
- live feeds or streaming ingestion
- broker or exchange integration
- multi-source merge complexity unless explicitly required for the first bounded input shape
- generic ingestion-framework expansion beyond what is needed for this slice
- broad performance optimization beyond what is needed to prove correctness and retrieval boundaries
- storage-backend migration work beyond what is needed to keep the architecture portable
- broad lineage-platform work beyond what is required to register and validate this first slice

## Required Work Products

Phase 01 must produce all of the following:

1. a bounded ingest path for one supported raw input shape  
2. canonical normalization logic that materializes valid canonical bar rows  
3. deterministic invalid-row rejection and duplicate handling  
4. durable persistence or equivalent durable registration for `canonical_bar_set`  
5. durable persistence or equivalent durable registration for `import_run`  
6. durable persistence or equivalent durable registration for `rejected_raw_row_log`  
7. exact-key retrieval for canonical bars  
8. ordered time-range retrieval for canonical bars  
9. typed-ID, manifest, and first-pass lineage-registration support required for this slice  
10. tests proving the slice obeys the contracts  

## Implementation Surfaces Expected To Move

This phase is expected to modify or create code primarily under:

- `app/db/`
- `app/market_data/`
- `tests/market_data/`
- `tests/fixtures/market_data/` if needed

Supporting updates to docs and manifests are allowed where required to keep implementation aligned with contracts.

## Contract Focus

This phase is primarily responsible for making the following contracts executable:

- [../20_contracts/raw_market_data_batch.md](../20_contracts/raw_market_data_batch.md)
- [../20_contracts/canonical_bar_spec.md](../20_contracts/canonical_bar_spec.md)
- [../20_contracts/canonical_bars.md](../20_contracts/canonical_bars.md)
- [../20_contracts/import_run.md](../20_contracts/import_run.md)
- [../20_contracts/rejected_raw_row_log.md](../20_contracts/rejected_raw_row_log.md)
- [../20_contracts/retrieval_contract.md](../20_contracts/retrieval_contract.md)
- [../20_contracts/market_data_invariants.md](../20_contracts/market_data_invariants.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../10_architecture/artifact_lineage.md](../10_architecture/artifact_lineage.md)
- [../10_architecture/storage_strategy.md](../10_architecture/storage_strategy.md)

Do not casually weaken those contracts during implementation. If code uncovers a genuine contradiction, record it explicitly and resolve it intentionally.

## Required Architectural Boundaries

The implementation for this phase must preserve all of the following:

- `raw_market_data_batch` is a bounded raw parent artifact or equivalent semantic batch boundary, not just an input folder convention
- `canonical_bar_spec` governs normalization behavior explicitly
- `canonical_bar_set` is a deterministic semantic artifact, not a proxy for one particular execution attempt
- `import_run` is an execution-scoped materialization/provenance record, not a substitute for semantic artifact identity
- `rejected_raw_row_log` is an audit artifact emitted by the run, not a replacement for row-level validation logic
- canonical bars are finalized bars only
- `ts` is the canonical bar end timestamp
- emitted canonical rows are point-in-time known at `ts`
- missing bars are represented by absence, not synthetic filler rows
- invalid rows are rejected, not silently coerced into canonical storage
- conflicting duplicates do not silently overwrite prior canonical rows
- duplicate handling remains explicit in logic and tests rather than being buried in persistence side effects
- runtime provenance fields do not affect deterministic semantic identity
- retrieval is range-scan oriented, not full-universe in-memory by default
- typed parent links and manifests are explicit enough to support later lineage traversal
- no feature, label, dataset, training, prediction, or simulation logic leaks into this phase

## Test Targets

At minimum, phase 01 must prove:

- raw-batch boundary handling on the supported input shape
- timestamp normalization correctness
- symbol and timeframe normalization determinism
- invalid-row rejection correctness
- identical-duplicate collapse behavior
- conflicting-duplicate failure or declared precedence behavior
- truthful `import_run` count behavior
- persistence or durable registration of `rejected_raw_row_log`
- exact-key retrieval correctness
- ordered time-range retrieval correctness
- deterministic ordering of retrieved bars
- deterministic typed-ID and content-hash behavior where implemented for this slice
- runtime provenance staying out of deterministic semantic identity
- partition or fixture-boundary behavior does not change canonical results

## Risks

The main risks in this phase are:

- letting the first code slice widen into a generic ingestion framework
- silently weakening timestamp, rejection, or duplicate semantics for convenience
- implementing storage details that leak into semantic identity
- collapsing semantic artifact identity into execution provenance
- skipping audit artifacts such as truthful run records or rejected-row logs
- proving only parsing, but not retrieval, persistence, and registry boundaries
- making registry support so ambitious that the bounded market-data slice stalls

## Exit Criteria

Phase 01 is complete only when all of the following are true:

- one bounded raw input shape can be ingested end to end into a `canonical_bar_set`
- the same execution also produces a truthful `import_run`
- invalid rows, if present, are materialized via `rejected_raw_row_log`
- duplicate handling matches the declared contract behavior
- exact-key retrieval works
- ordered time-range retrieval works
- the implementation is covered by targeted tests, not only manual inspection
- semantic artifact identity remains distinct from execution/materialization provenance
- the slice preserves typed lineage, semantic manifests, and first-pass registry discipline sufficient for later phases
- no feature, label, dataset, training, prediction, or simulation logic was introduced into this phase

## Completion Evidence

To close phase 01, the repo should be able to show:

- a bounded fixture batch flowing from raw input to persisted or durably registered canonical bars
- the resulting `import_run` metadata
- the resulting rejected-row behavior on invalid fixtures
- exact-key retrieval on a known row
- ordered time-range retrieval on a known symbol/timeframe range
- registry or manifest evidence that semantic artifact identity and execution provenance remain distinct
- tests that lock the above behavior

## Follow-On Phase Dependencies

Successful completion of phase 01 enables:

- phase 02 feature-store implementation
- phase 03 label-store implementation
- later dataset builds that depend on a trustworthy canonical market-data base

## Suggested Next Active Task

This phase should stay paired with a dedicated active task brief for the first market-data implementation slice.

That task should remain narrowly focused on:

- one supported input shape
- one semantic artifact path
- one truthful execution/materialization path
- one retrieval path
- one set of fixture-driven tests

## Control Rule

If a proposed change:

- broadens the phase into generic data-platform work
- weakens canonical timestamp, rejection, duplicate, or retrieval semantics
- blurs semantic artifact identity with execution provenance
- bypasses truthful audit artifacts and manifests
- or starts feature, label, dataset, training, prediction, or simulation work before the market-data base is trustworthy

then it is out of scope for phase 01.
