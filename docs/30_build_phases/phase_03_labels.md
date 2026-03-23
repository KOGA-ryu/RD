- status: active
- canonical_for: phase_03_definition
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 03: Label Store

## Purpose

Phase 03 turns the trusted canonical market-data base into reusable, deterministic label artifacts.

Its job is to prove that `rudedude` can materialize one bounded label family under explicit anchor and horizon rules without leaking split, dataset, or training semantics into label generation.

## Phase Status

Phase 03 is pending activation.

This file defines the intended implementation slice, but it does not control the repo until `current_phase.md` points at phase 03.

## Phase Goal

Implement the first label-store slice that can:

- define one deterministic `label_spec`
- materialize one deterministic `label_set` from one compatible `canonical_bar_set`
- enforce explicit anchor and horizon semantics
- enforce deterministic incomplete-horizon behavior
- support exact-key and ordered time-range retrieval over label rows
- preserve typed-ID, manifest, and lineage boundaries required by later dataset phases

## Why This Phase Exists

Phase 02 proved that deterministic feature artifacts can be built from canonical bars.

Phase 03 exists because supervised learning also needs a reusable, reviewable target layer with:

- explicit future-outcome semantics
- deterministic anchor and horizon rules
- compatibility with later purge, embargo, and dataset logic
- no silent leakage of split or training assumptions into label generation

## Canonical Inputs

This phase is governed by:

- [../../current_phase.md](../../current_phase.md)
- [../../endgame.md](../../endgame.md)
- [../../repo_map.md](../../repo_map.md)
- [../../method.md](../../method.md)
- [../doc_index.md](../doc_index.md)
- [../10_architecture/system_overview.md](../10_architecture/system_overview.md)
- [../10_architecture/artifact_lineage.md](../10_architecture/artifact_lineage.md)
- [../10_architecture/data_flow.md](../10_architecture/data_flow.md)
- [../10_architecture/module_responsibilities.md](../10_architecture/module_responsibilities.md)
- [../10_architecture/storage_strategy.md](../10_architecture/storage_strategy.md)
- [../10_architecture/hot_paths_vs_orchestration.md](../10_architecture/hot_paths_vs_orchestration.md)
- [../20_contracts/canonical_bars.md](../20_contracts/canonical_bars.md)
- [../20_contracts/label_spec.md](../20_contracts/label_spec.md)
- [../20_contracts/label_store.md](../20_contracts/label_store.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)

## Question Packet Status

This phase should open a question packet only if one of the following cannot be settled from the active contracts:

- the first bounded label family cannot be chosen without changing dataset or split semantics
- anchor timing and horizon timing create a real contradiction with the canonical-bar contract
- incomplete-horizon policy cannot be specified without implicitly deciding split or purge behavior

Routine uncertainty about which label family is most useful is not, by itself, a blocker.

## Scope In

- one bounded `label_spec`
- one bounded label family
- deterministic label materialization from one compatible `canonical_bar_set`
- explicit anchor timing
- explicit horizon timing
- deterministic incomplete-horizon behavior
- exact-key retrieval by `(ticker, timeframe, as_of_ts)` within one `label_set`
- ordered time-range retrieval by `(ticker, timeframe, ts_start, ts_end)` within one `label_set`
- label-set manifest support
- typed-ID support for `label_spec` and `label_set`
- first-pass lineage registration for `label_spec` and `label_set`
- targeted fixtures and tests for the above

## Scope Out

- dataset building
- split assignment
- training
- predictions
- simulation
- train-only transforms
- portfolio semantics
- feature-label join logic beyond what is needed to define the label row itself

## Required Work Products

Phase 03 must produce all of the following:

1. one deterministic `label_spec`  
2. one deterministic `label_set`  
3. exact-key retrieval for label rows  
4. ordered time-range retrieval for label rows  
5. manifest and typed-ID support for `label_set`  
6. lineage registration for `label_spec` and `label_set`  
7. tests proving horizon correctness, boundary correctness, and deterministic rebuild behavior  

## Implementation Surfaces Expected To Move

This phase is expected to modify or create code primarily under:

- `app/label_store/`
- `app/db/`
- `tests/label_store/`
- `tests/fixtures/`

## Contract Focus

This phase is primarily responsible for making the following contracts executable:

- [../20_contracts/label_spec.md](../20_contracts/label_spec.md)
- [../20_contracts/label_store.md](../20_contracts/label_store.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)
- [../20_contracts/canonical_bars.md](../20_contracts/canonical_bars.md)

## Required Architectural Boundaries

The implementation for this phase must preserve all of the following:

- `label_spec` is a deterministic definition object
- `label_set` is a deterministic semantic artifact
- label anchor semantics are explicit
- horizon semantics are explicit
- future outcome usage is allowed only where the label contract explicitly declares it
- incomplete-horizon behavior is explicit and deterministic
- no split, dataset, training, prediction, or simulation logic leaks into the phase

## Test Targets

At minimum, phase 03 must prove:

- fixed-fixture label correctness
- horizon correctness
- anchor boundary correctness
- incomplete-horizon behavior
- deterministic rebuild identity
- parent compatibility failure
- exact-key retrieval correctness
- ordered time-range retrieval correctness
- registry parent-edge correctness

## Risks

The main risks in this phase are:

- letting label semantics widen into dataset or split semantics
- under-specifying anchor and horizon rules
- leaking future information in ways the label contract did not explicitly declare
- hiding runtime provenance inside deterministic label-set identity

## Questions For Chat

Use chat only if one of these remains unresolved after reading the active contracts:

1. What should the first bounded label family be: simple forward return, direction label, or thresholded return class?
2. Should the first label slice anchor on current-bar close or next-bar open, and what exact contract language should lock that choice?
3. Does the first label slice require purge or embargo implications to be stated now, or can that stay deferred to split configuration and dataset phases?

## Exit Criteria

Phase 03 is complete only when all of the following are true:

- one bounded `label_spec` is implemented as a real deterministic definition object
- one compatible `canonical_bar_set` can be materialized end to end into a `label_set`
- the resulting `label_set` is deterministic across equivalent rebuilds
- anchor and horizon semantics match the declared contract
- exact-key retrieval works on known fixtures
- ordered time-range retrieval works on known fixtures
- typed lineage and manifest discipline are strong enough for later dataset phases
- tests lock correctness, retrieval, and deterministic rebuild behavior
- no dataset, split, training, prediction, or simulation logic leaked into this phase

## Completion Evidence

To close phase 03, the repo should be able to show:

- one real deterministic `label_spec`
- one compatible `canonical_bar_set` materialized into one `label_set`
- exact-key retrieval on a known label row
- ordered time-range retrieval on a known label partition
- registry or manifest evidence that `label_set` semantic identity remains distinct from runtime provenance
- tests that lock label correctness and horizon behavior

## Follow-On Phase Dependencies

Successful completion of phase 03 enables:

- phase 04 dataset building
- later time-aware splits over joined feature and label artifacts
