- status: active
- canonical_for: post_phase_hardening_single_machine_ml_workflow_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-05
- owner: shared

# Task: Post-Phase Hardening - Single-Machine ML Data Prep

## Objective

Make cleaned market-data history on the local Mac trainable without relying on raw data or the shelved multi-machine runtime split.

The bounded outcome is:

- one deterministic `market_history_slice` artifact that assembles compatible cleaned canonical parents
- one local readiness/report path that explains whether current cleaned history can support the default ML specs
- one explicit local CLI surface for history assembly, readiness inspection, and latest-holdout dataset prep
- one truthful active control state that names single-machine ML data prep as the active slice

## Why This Task Exists

The build-phase sequence already implemented features, labels, datasets, training, predictions, and simulation.

What is still weak is local ML data preparation:

- raw data is not an acceptable ML parent
- the current cleaned history is short and needs explicit readiness checks
- the Mac needs a deterministic way to combine compatible cleaned parents before feature, label, and dataset work

This task exists to make the cleaned-data-to-training-data lane directly usable on one machine before returning to any future multi-machine runtime split.

## Scope

### In Scope

1. add one deterministic `market_history_slice` artifact and typed ID
2. add local CLI entrypoints for:
   - market-history assembly
   - ML readiness reporting
   - feature materialization from a generic market-data parent
   - label materialization from a generic market-data parent
   - dataset build materialization with explicit latest-holdout support
3. fail clearly when cleaned history is insufficient for the current default feature/label horizon
4. add targeted tests for assembly, readiness, latest-holdout dataset prep, and CLI routing
5. switch `current_phase.md` and supporting control docs to this single-machine ML data-prep slice

### Out Of Scope

- reviving the three-machine runtime in this pass
- redefining `canonical_bar_set` as a multi-parent artifact
- raw-data ML workflows
- GPU orchestration
- notebook-specific workflow assumptions

## Contracts And Rules

- downstream ML stages must continue to consume typed parent artifacts
- `market_history_slice` must preserve explicit lineage back to each contributing `canonical_bar_set`
- the local Mac may execute the full artifact graph, but that does not redefine canonical artifact semantics
- CLI convenience must not blur semantic identity with runtime provenance
- repo-relative links only in doc changes

## Validation Required

- targeted pytest for the new CLI routes
- targeted pytest for market-history assembly, readiness reporting, and latest-holdout dataset prep
- full repo pytest

## Done Means

This task is done only when:

- compatible cleaned canonical parents can be assembled into one deterministic market-data parent
- the repo can explain clearly when cleaned history is insufficient for the current ML defaults
- the major prep stages are individually invocable from the CLI
- the active control docs no longer claim the shelved three-machine runtime is the active slice
- the added workflow is covered by tests
