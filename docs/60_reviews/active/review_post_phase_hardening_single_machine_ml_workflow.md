- status: active
- canonical_for: post_phase_hardening_single_machine_ml_workflow_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-05
- owner: shared

# Review: Post-Phase Hardening - Single-Machine ML Data Prep

## Review Target

This review tracks the local-Mac cleaned-data ML prep slice.

## Claimed Change

The repo now adds:

- a deterministic `market_history_slice` artifact for combining compatible cleaned canonical parents
- CLI entrypoints for history assembly, readiness inspection, and latest-holdout dataset prep
- generic market-data-parent support in feature, label, and dataset stages
- control-doc updates that make single-machine ML data prep the active slice

## Review Focus

The implementation should be accepted only if:

- the assembled history starts from truthful existing market-data parents
- the added CLI surface preserves typed parent relationships
- insufficient cleaned history fails clearly before training rather than silently producing empty downstream artifacts
- the shelved three-machine runtime is no longer presented as the active slice
- tests prove assembly, readiness, and latest-holdout operability instead of only parser coverage

## Validation To Check

- targeted market-history assembly and readiness tests
- targeted latest-holdout dataset-build tests
- targeted CLI routing tests
- full repo pytest

## Risks Still Worth Watching

- CLI convenience hiding which parent artifact was actually used
- drifting local workflow into ad hoc shortcuts that bypass the artifact graph
- silently treating short cleaned history as trainable when it cannot realize the declared horizon
- letting the shelved runtime docs keep masquerading as active control state
