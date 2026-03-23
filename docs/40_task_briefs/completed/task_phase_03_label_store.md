- status: active
- canonical_for: phase_03_label_store_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 03 Implementation Packet

## Objective

Implement the first bounded label-store slice so one compatible `canonical_bar_set` can be turned into one deterministic, horizon-explicit `label_set`.

## Why This Task Exists

Phase 02 proved that reusable feature artifacts can be materialized cleanly from canonical bars.

This slice existed because the next missing ML-first substrate was reusable targets:

- dataset building needs a stable label parent, not ad hoc forward-outcome recomputation
- anchor and horizon semantics must be made explicit before split and purge logic can be built safely
- the repo needed one bounded label artifact lane before it widened into dataset, training, prediction, or simulation work

## Phase

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_03_labels.md](../../30_build_phases/phase_03_labels.md)
- accepted review: [../../60_reviews/accepted/review_phase_03_label_store.md](../../60_reviews/accepted/review_phase_03_label_store.md)
- related question packet, if any: none

## Task Class

- code-bearing

## Scope

### In Scope

- one deterministic `label_spec`
- one deterministic `label_set`
- one bounded label family: fixed-horizon simple forward return
- exact-key retrieval for label rows
- ordered time-range retrieval for label rows
- manifest and typed-ID support for `label_set`
- lineage registration for `label_spec` and `label_set`
- verification support strong enough to audit label-set truth against persisted rows
- targeted fixtures and tests for the above

### Out Of Scope

- dataset joins
- split logic
- training
- predictions
- simulation
- thresholded or barrier-based label families
- class labels
- multiple competing label families in the same slice

## Completion Read

This task is complete.

Delivered outcomes:

- one deterministic `label_spec`
- one deterministic `label_set`
- typed-ID retrieval
- manifest and lineage registration
- verification for payload drift and lineage drift
- duplicate-parent ambiguity rejection
- multi-parent behavior under the same `label_spec`

## Handoff Output

This task handed off to:

- [../../60_reviews/accepted/review_phase_03_label_store.md](../../60_reviews/accepted/review_phase_03_label_store.md)
- [../../../current_phase.md](../../../current_phase.md)

The next active implementation slice is phase 04 dataset building.
