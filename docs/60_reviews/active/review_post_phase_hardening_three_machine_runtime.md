- status: active
- canonical_for: post_phase_hardening_three_machine_runtime_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-05
- owner: shared

# Review: Post-Phase Hardening - Three-Machine Runtime

## Review Target

This review tracks the first bounded three-machine runtime slice:

- ingest server canonical for market data
- ML box canonical for downstream ML artifacts
- dev Mac reduced to code plus tiny samples

## Claimed Change

The repo now adds:

- market snapshot export from the canonical ingest-server market store
- market snapshot sync into an ML-box cache
- versioned ML workspace refresh from a verified snapshot
- Linux systemd templates for nightly ingest and snapshot publication
- a runtime-topology doc describing the split

## Review Focus

The implementation should be accepted only if:

- snapshots are immutable and verified
- the ML box does not need live remote SQLite access
- the Mac is not required to host heavy data
- typed IDs, manifests, and lineage meaning remain unchanged

## Validation To Check

- targeted snapshot tests
- targeted CLI routing tests
- targeted systemd template tests
- full repo pytest

## Risks Still Worth Watching

- replacing an ML workspace too aggressively instead of using versioned clones
- treating snapshot publication as semantic identity rather than provenance
- silently widening the ingest server into downstream ML ownership
