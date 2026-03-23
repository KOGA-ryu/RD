- status: completed
- canonical_for: phase_01_market_data_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Task: Phase 01 Market Data

## Objective

Implement the first bounded code-bearing slice of `rudedude` by turning one supported raw historical market-data input family into a trustworthy market-data artifact chain with an explicit semantic-entry versus materialization-provenance split.

In concrete terms, this slice must prove that the repo can take one bounded raw input shape and materialize:

- `raw_market_data_batch`
- `import_run`
- `rejected_raw_row_log`
- `canonical_bar_set`

with truthful manifests, typed IDs, deterministic normalization, and retrieval behavior that later feature and label stages can trust.

This task is not a generic ingestion project. It is the first real test of whether the docs-locked architecture survives contact with implementation.

## Phase Alignment

- phase doc: [../../30_build_phases/phase_01_market_data.md](../../30_build_phases/phase_01_market_data.md)
- current phase control: [../../../current_phase.md](../../../current_phase.md)
- accepted review: [../../60_reviews/accepted/review_phase_01_market_data.md](../../60_reviews/accepted/review_phase_01_market_data.md)
- endgame: [../../../endgame.md](../../../endgame.md)

## Completion Read

This task is complete.

Delivered outcomes:

- durable `raw_market_data_batch`, `import_run`, `rejected_raw_row_log`, and `canonical_bar_set`
- canonical ownership under `app/market_data/`
- shim-only legacy bridges
- typed IDs, manifests, and first-pass registry coverage
- canonical retrieval and artifact retrieval
- completed-run verification and lineage traversal support

## Handoff Output

This task handed off to:

- [../../60_reviews/accepted/review_phase_01_market_data.md](../../60_reviews/accepted/review_phase_01_market_data.md)
- [../../../current_phase.md](../../../current_phase.md)

## Why This Task Exists

Phase 01 needs a narrow execution packet so the first implementation does not expand into a vague data platform or a half-built ingestion framework.

The first slice must prove all of the following in one bounded path:

- raw market data can be captured as a deterministic semantic parent artifact
- canonical bar semantics can be enforced in code
- execution provenance can be recorded without contaminating semantic artifact identity
- invalid rows can be rejected truthfully
- duplicate behavior can be made explicit
- persistence can support both exact-key and ordered range retrieval
- typed lineage and manifest discipline can survive contact with real code

If this task is too broad, the project drifts. If it is too shallow, later ML stages build on an untrusted market-data base.

## Task Scope

### In Scope

1. support one bounded raw input family suitable for fixture-driven implementation
2. materialize a deterministic `raw_market_data_batch` for that input family
3. execute one deterministic `canonical_bar_spec` against that raw batch
4. materialize a truthful `import_run`
5. materialize a `rejected_raw_row_log`
6. materialize a deterministic `canonical_bar_set`
7. implement deterministic normalization for:
   - symbol
   - timeframe
   - timestamp
   - OHLCV fields
8. implement duplicate handling consistent with the canonical-bars and market-data-invariants contracts
9. persist canonical bars in a form that supports:
   - exact-key retrieval by `(symbol, timeframe, ts)`
   - ordered time-range retrieval by `(symbol, timeframe, ts_start, ts_end)`
10. emit the typed IDs, semantic manifests, and runtime audit metadata required for this slice
11. register enough lineage metadata that later phases can traverse parents without guessing from paths or filenames
12. add fixture-driven tests for the above

### Out Of Scope

- multiple raw vendor families in the first slice
- feature generation
- label generation
- dataset building
- training
- prediction generation
- simulation
- streaming or live ingestion
- broker or exchange integration
- speculative optimization beyond what is needed to prove correctness and retrieval boundaries
- storage migration work beyond what is needed to keep later migration possible
- generalized orchestration beyond the one bounded implementation lane

## Canonical Inputs

This task is governed by:

- [../../../endgame.md](../../../endgame.md)
- [../../../current_phase.md](../../../current_phase.md)
- [../../../repo_map.md](../../../repo_map.md)
- [../../../method.md](../../../method.md)
- [../../doc_index.md](../../doc_index.md)
- [../../10_architecture/system_overview.md](../../10_architecture/system_overview.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)
- [../../10_architecture/data_flow.md](../../10_architecture/data_flow.md)
- [../../10_architecture/storage_strategy.md](../../10_architecture/storage_strategy.md)
- [../../10_architecture/hot_paths_vs_orchestration.md](../../10_architecture/hot_paths_vs_orchestration.md)
- [../../20_contracts/raw_market_data_batch.md](../../20_contracts/raw_market_data_batch.md)
- [../../20_contracts/import_run.md](../../20_contracts/import_run.md)
- [../../20_contracts/rejected_raw_row_log.md](../../20_contracts/rejected_raw_row_log.md)
- [../../20_contracts/retrieval_contract.md](../../20_contracts/retrieval_contract.md)
- [../../20_contracts/canonical_bar_spec.md](../../20_contracts/canonical_bar_spec.md)
- [../../20_contracts/canonical_bars.md](../../20_contracts/canonical_bars.md)
- [../../20_contracts/market_data_invariants.md](../../20_contracts/market_data_invariants.md)
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)

## Contract Focus

This task is the first executable realization of:

- [../../20_contracts/raw_market_data_batch.md](../../20_contracts/raw_market_data_batch.md)
- [../../20_contracts/import_run.md](../../20_contracts/import_run.md)
- [../../20_contracts/rejected_raw_row_log.md](../../20_contracts/rejected_raw_row_log.md)
- [../../20_contracts/retrieval_contract.md](../../20_contracts/retrieval_contract.md)
- [../../20_contracts/canonical_bar_spec.md](../../20_contracts/canonical_bar_spec.md)
- [../../20_contracts/canonical_bars.md](../../20_contracts/canonical_bars.md)
- [../../20_contracts/market_data_invariants.md](../../20_contracts/market_data_invariants.md)
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)
- [../../10_architecture/storage_strategy.md](../../10_architecture/storage_strategy.md)

Do not weaken those contracts casually during implementation.

If code reveals a real contradiction, record it explicitly in the review surface or a narrow question packet. Do not silently reinterpret the docs.

## Bounded First Slice Definition

The first implementation slice for market data must be intentionally narrow.

It should include:

- one raw fixture family
- one raw-batch materialization path
- one canonical-bar-spec execution path
- one import-run path
- one rejected-row-log path
- one canonical-bar-set persistence path
- one canonical retrieval interface
- one deterministic duplicate-policy implementation
- one minimal lineage-registration path for the implemented artifacts

It should not attempt to solve every possible ingest or registry problem.

## Files Expected To Change

Primary code surfaces expected to move:

- `app/market_data/`
- `app/db/` or the equivalent persistence layer
- `app/lineage/` if a minimal registry or manifest surface is introduced here
- `tests/market_data/`
- `tests/fixtures/market_data/`

Likely support surfaces:

- `docs/60_reviews/active/`
- `docs/50_question_packets/active/` if implementation hits a genuine semantic blocker
- contract docs only if a concrete contradiction or render break is found

This task should not widen into arbitrary edits across the full repo.

## Required Implementation Boundaries

The implementation must preserve all of the following:

- `raw_market_data_batch` is a semantic parent artifact, not just a temp parsing step
- `import_run` is execution provenance, not semantic artifact identity
- `rejected_raw_row_log` is an audit artifact emitted by import execution
- `canonical_bar_set` is a deterministic data artifact, not a run record
- canonical bars are finalized bars only
- `ts` is the canonical bar end timestamp
- emitted canonical rows are point-in-time known at `ts`
- missing bars are represented by absence, not synthetic filler rows
- invalid rows are rejected, not silently coerced into canonical storage
- conflicting duplicates do not silently overwrite prior canonical rows
- runtime timestamps and local materialization paths do not affect semantic artifact identity
- canonical storage semantics remain backend-independent even if the first implementation uses SQLite or local files
- typed parent links and manifest fields are explicit enough to support later lineage traversal
- no feature, label, dataset, training, prediction, or simulation logic leaks into this task

## Required Deliverables

This task must produce:

1. a bounded raw-batch ingestion and materialization path  
2. deterministic semantic identity for `raw_market_data_batch`  
3. canonical normalization logic for that input family  
4. persistence for `canonical_bar_set`  
5. persistence for `import_run`  
6. persistence for `rejected_raw_row_log`  
7. exact-key retrieval for canonical bars  
8. ordered time-range retrieval for canonical bars  
9. minimal lineage registration or manifest persistence for the implemented artifacts  
10. fixture-driven tests covering the slice  
11. an implementation review note describing what was built and what remains deferred  

## Validation Required

This task is not complete without targeted tests.

At minimum, tests must prove:

- raw-batch identity is deterministic on fixed fixtures
- timestamp normalization correctness
- symbol normalization determinism
- timeframe normalization determinism
- invalid-row rejection behavior
- identical-duplicate collapse behavior
- conflicting-duplicate failure or explicit precedence behavior
- truthful `import_run` counts on known fixtures
- persistence of rejected rows for invalid inputs
- deterministic `canonical_bar_set` identity or content-hash behavior for the implemented slice
- exact-key retrieval correctness
- ordered time-range retrieval correctness
- deterministic ordering of retrieved bars
- lineage or manifest persistence sufficient to recover parent links for the implemented artifacts

## Risks

The main risks are:

- widening the task into a general ingestion framework
- quietly changing timestamp semantics for convenience
- hiding duplicate behavior in persistence logic rather than expressing it explicitly
- proving parsing only, without proving semantic artifact identity, persistence, and retrieval
- coupling `canonical_bar_set` identity to `import_run` runtime metadata
- skipping truthful run metadata or rejected-row logging
- leaking storage choices or materialization paths into semantic identity

## Done Means

This task is done only when all of the following are true:

- one bounded raw input family can be ingested end to end
- the slice materializes a deterministic `raw_market_data_batch`
- the same slice also produces a truthful `import_run`
- invalid rows, if present, are persisted through `rejected_raw_row_log`
- the result is a persisted deterministic `canonical_bar_set`
- duplicate handling matches the declared contract behavior
- exact-key retrieval works on known fixtures
- ordered time-range retrieval works on known fixtures
- tests lock the behavior
- the implementation preserves typed lineage and manifest discipline sufficient for later phases
- no feature, label, dataset, training, prediction, or simulation logic was introduced

## Handoff Output

At completion, leave behind:

- the updated implementation review for this task
- any question packet created for unresolved semantic blockers
- a concise note of deferred but intentional omissions
- a clear recommendation for the first follow-on slice within market data or for phase 02, depending on what remains

## Preferred Next Question Surface

If implementation discovers a real blocker, create a narrow packet under:

- `docs/50_question_packets/active/`

That packet should ask about one precise issue only, such as:

- duplicate precedence semantics
- semantic-artifact versus execution-record boundary confusion
- manifest or registry shape conflict
- retrieval boundary ambiguity
- raw timestamp convention ambiguity

Do not use a question packet to ask for generic design restatement.

## Control Rule

If a proposed change:

- broadens this task into generic platform work
- weakens canonical timestamp, rejection, duplicate, or identity semantics
- bypasses truthful audit artifacts
- couples semantic artifact identity to runtime execution provenance
- or starts feature, label, dataset, training, prediction, or simulation work before the canonical market-data base is proven

then it is out of scope for this task.
