- status: accepted
- canonical_for: phase_01_market_data_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Review: Phase 01 Market Data

## Review Status

This is the accepted review surface for the first code-bearing phase of `rudedude`.

Its job is to record whether the implementation actually matched the bounded promise made by:

- `current_phase.md`
- `docs/30_build_phases/phase_01_market_data.md`
- `docs/40_task_briefs/completed/task_phase_01_market_data.md`

This document records the accepted control state for the bounded market-data slice after implementation review.

Current review state:

- accepted in principle as the completed first bounded market-data slice
- no open code blocker is currently known for the bounded slice
- remaining work moved forward into later phases and final hardening

## Reviewed Slice

Implement the first bounded market-data artifact slice for `rudedude` so one supported raw historical input shape can be turned into a trustworthy canonical market-data base.

The reviewed slice should prove all of the following in one coherent path:

- bounded `raw_market_data_batch` registration or materialization as a real parent-artifact boundary
- deterministic canonicalization governed by one declared `canonical_bar_spec`
- truthful `import_run` persistence as an execution-scoped materialization record rather than a semantic artifact
- durable `rejected_raw_row_log` persistence as an execution-derived audit artifact for invalid rows
- durable `canonical_bar_set` persistence as a deterministic data artifact
- deterministic duplicate handling
- exact-key retrieval by `(symbol, timeframe, ts)`
- ordered time-range retrieval by `(symbol, timeframe, ts_start, ts_end)`
- explicit separation between semantic-entry fields and materialization-provenance fields
- enough manifest or registry discipline to support later lineage growth without making runtime details part of artifact identity

## Phase And Task Alignment

- phase doc: [../../30_build_phases/phase_01_market_data.md](../../30_build_phases/phase_01_market_data.md)
- task brief: [../../40_task_briefs/completed/task_phase_01_market_data.md](../../40_task_briefs/completed/task_phase_01_market_data.md)
- current phase control: [../../../current_phase.md](../../../current_phase.md)
- endgame: [../../../endgame.md](../../../endgame.md)

This review must not drift beyond the scope bounded by the phase doc and task brief.

## Canonical Inputs For Review

This review should be read against at least the following canonical docs:

- [../../20_contracts/raw_market_data_batch.md](../../20_contracts/raw_market_data_batch.md)
- [../../20_contracts/canonical_bar_spec.md](../../20_contracts/canonical_bar_spec.md)
- [../../20_contracts/import_run.md](../../20_contracts/import_run.md)
- [../../20_contracts/rejected_raw_row_log.md](../../20_contracts/rejected_raw_row_log.md)
- [../../20_contracts/retrieval_contract.md](../../20_contracts/retrieval_contract.md)
- [../../20_contracts/canonical_bars.md](../../20_contracts/canonical_bars.md)
- [../../20_contracts/market_data_invariants.md](../../20_contracts/market_data_invariants.md)
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)

## Files Expected To Change

Primary implementation surfaces expected to move:

- `app/market_data/`
- `app/db/` or the first persistence layer used by the slice
- `app/lineage/` or equivalent minimal registry/manifest support if needed by the slice
- `tests/market_data/`
- `tests/fixtures/market_data/`

Possible support surfaces:

- `docs/50_question_packets/active/` if a genuine semantic blocker appears
- `docs/20_contracts/` only if implementation exposes a concrete contradiction, missing contract, or render break
- `docs/60_reviews/accepted/review_phase_01_market_data.md` as accepted review history

The review should push back on broad repo-wide edits that are not necessary to complete the bounded market-data slice.

## Contract Impact

This phase is the first executable realization of the repo’s market-data architecture.

If accepted, it should make the following materially true in code rather than only in docs:

- `raw_market_data_batch` is a real semantic parent boundary, not just an implied input folder
- `canonical_bar_spec` actually governs normalization behavior instead of existing only as prose
- `canonical_bar_set` is a real persisted deterministic data artifact rather than a design concept
- `import_run` is a truthful execution-scoped record rather than a substitute for artifact identity
- `rejected_raw_row_log` is a real execution-derived audit artifact rather than an informal side effect
- `ts` semantics are enforceable as canonical end-of-bar timestamps
- invalid rows are rejected truthfully instead of being silently coerced
- duplicate handling is explicit rather than hidden inside persistence behavior
- retrieval shape is range-scan-oriented and usable by later feature and label stages
- semantic-entry fields are distinguishable from materialization-provenance fields
- runtime paths, temp names, and execution timestamps do not leak into deterministic artifact identity

This review should also watch for a secondary effect:

- implementation may force support semantics for `raw_market_data_batch`, `canonical_bar_spec`, `import_run`, `rejected_raw_row_log`, first-pass registry registration, or manifest storage to become more explicit than they are today

If that happens, the gap must be documented intentionally rather than left implicit.

## Review Focus

This review must focus on whether the implementation preserved the architectural boundaries that matter most for later phases.

### 1. Raw-batch and spec boundary

Check that:

- one supported raw input shape is bounded explicitly
- the raw input boundary is stable enough to identify a single `raw_market_data_batch`
- canonicalization behavior is driven by one declared `canonical_bar_spec`
- raw-batch identity, canonical-bar identity, and import-run identity are not collapsed into one object by convenience

### 2. Canonical timestamp semantics

Check that:

- `ts` is treated as the canonical bar end timestamp
- emitted bars are point-in-time known at `ts`
- timestamp normalization is deterministic
- the implementation does not quietly shift semantics for convenience

### 3. Rejection truthfulness

Check that:

- malformed rows are rejected deterministically
- rejected rows do not become canonical bars
- the rejected-row log preserves enough detail for audit and replay of the rejection reason
- invalid-row behavior is not mixed up with duplicate behavior

### 4. Duplicate semantics

Check that:

- identical duplicates collapse deterministically only if that is the declared contract behavior
- conflicting duplicates do not silently overwrite canonical rows
- duplicate behavior is visible and reviewable, not buried in database upsert logic
- duplicate extras are not misreported as invalid-row rejections

### 5. Semantic-entry versus materialization-provenance separation

Check that:

- `canonical_bar_set` behaves like a deterministic data artifact
- `import_run` behaves like a truthful execution-scoped record
- `rejected_raw_row_log` behaves like an execution-derived audit artifact tied to the run
- semantic manifest fields are distinguishable from runtime provenance fields
- runtime audit fields do not leak into deterministic artifact identity
- local paths, temp names, and storage-local details do not define semantic identity

### 6. Persistence and retrieval boundaries

Check that:

- canonical bars are durably persisted
- `import_run` is durably persisted
- `rejected_raw_row_log` is durably persisted when invalid rows are present
- exact-key retrieval works on known fixtures
- ordered time-range retrieval works on known fixtures
- retrieval does not require ad hoc re-normalization or hidden full-universe loading

### 7. Registry and manifest discipline

Check that:

- parent links are explicit enough to support later artifact traversal
- semantic-manifest fields are distinguishable from runtime provenance fields
- typed IDs or equivalent manifest fields are emitted where this slice requires them
- if first-pass lineage registration is in scope, it preserves direct parents without making runtime metadata part of identity

### 8. Boundary enforcement

Check that the implementation did not widen into:

- feature generation
- label generation
- dataset building
- training
- prediction generation
- simulation
- generic platform work unrelated to the bounded market-data slice

## Risks

The main review risks are:

- the implementation widens into a general ingestion framework
- timestamp semantics are weakened for convenience
- duplicate handling is left implicit in storage code rather than made explicit in logic and tests
- invalid rows are silently dropped without truthful audit artifacts
- exact-key retrieval is implemented but ordered range retrieval remains weak or ad hoc
- semantic-entry fields and materialization-provenance fields become mixed
- missing support contracts for `raw_market_data_batch`, `canonical_bar_spec`, `import_run`, or `rejected_raw_row_log` remain implicit when code now depends on them
- the first slice proves parsing only, not durable persistence and retrieval

## Missing Tests

Phase 01 should not be accepted unless tests cover at least:

- raw-batch boundary handling on the supported input shape
- canonical-bar-spec-driven timestamp normalization correctness
- symbol normalization determinism
- timeframe normalization determinism
- invalid-row rejection behavior
- identical-duplicate collapse behavior
- conflicting-duplicate failure or explicit precedence behavior
- truthful `import_run` count behavior on known fixtures
- rejected-row persistence for invalid inputs
- exact-key retrieval correctness
- ordered time-range retrieval correctness
- deterministic ordering of retrieved canonical bars
- deterministic semantic-manifest behavior for the implemented slice
- non-canonical runtime provenance staying out of deterministic artifact identity
- first-pass parent-link or registry registration behavior where in scope
- fixture-boundary or partition-boundary behavior where relevant

If any of these are missing, the review should record that explicitly rather than implying the slice is complete.

## Acceptance Checks

This review should not be marked accepted until all of the following are true:

- one bounded raw input shape is supported end to end
- that input shape is represented as one stable raw-batch boundary
- canonicalization is governed by one explicit `canonical_bar_spec`
- the same execution persists a truthful `import_run`
- the same execution persists a deterministic `canonical_bar_set`
- invalid rows, if present, persist a `rejected_raw_row_log`
- duplicate behavior matches the declared contract behavior
- exact-key retrieval works on known fixtures
- ordered time-range retrieval works on known fixtures
- tests lock the above behavior
- semantic identity is not polluted by runtime provenance
- no feature, label, dataset, training, prediction, or simulation logic leaked into the phase
- any newly exposed contract gap is documented explicitly

## Cleanup Needed Before Acceptance

Before this review can be moved out of `active/`:

- move this review to `accepted/` only after the phase-01 slice is genuinely reviewed, not merely scaffolded or partially implemented
- ensure the stale packet `docs/50_question_packets/superseded/question_reserved_semantic_docs.md` is not still treated as active
- archive or resolve any question packets opened during implementation once their decisions are incorporated
- ensure any support contracts created because of implementation pressure are linked from `doc_index.md` if they become canonical
- record any intentionally deferred market-data work so later slices do not mistake omission for oversight

## Deferred Scope To Defend

The review should explicitly defend these deferrals unless the phase doc is intentionally reopened:

- multiple raw vendor formats in the first slice
- feature generation
- label generation
- dataset building
- training and experiment work
- prediction generation
- simulation
- storage migration work beyond what is needed to keep the architecture portable
- broad optimization passes beyond what is needed to prove correctness and retrieval boundaries
- large registry/platform work beyond what is needed to preserve first-pass manifest and parent-link discipline

## Follow-On Work

If phase 01 is accepted cleanly, the likely next work includes:

- tightening any missing market-data support contracts exposed during implementation
- opening the next bounded market-data slice if the foundation still needs one more narrow pass
- or moving to phase 02 feature-store implementation once the canonical market-data base is trustworthy

## Review Control Rule

If a proposed implementation change:

- broadens the slice into generic platform work
- weakens canonical timestamp, rejection, or duplicate semantics
- blurs semantic-entry identity with materialization provenance
- bypasses truthful audit artifacts
- weakens retrieval discipline
- or starts later-phase logic before the market-data foundation is proven

then this review should mark that change as out of scope for phase 01.
