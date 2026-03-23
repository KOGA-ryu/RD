- status: active
- canonical_for: scratch_chat_commit_review_checklist
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Commit Review Checklist

Target commit:
- `b04a28f`
- `checkpoint: phases 07 and 08 accepted`

This is a scratch review checklist for chat.
It is not canonical control.

## Review Order

1. control-surface contradictions
2. phase-07 simulation code and tests
3. phase-08 lineage completion code and tests
4. residual repo hygiene risks

## Highest-Value Findings To Look For

### Control Surface

- [current_phase.md](current_phase.md)
  - should now be treated as the controlling truth
- [docs/doc_index.md](docs/doc_index.md)
  - should agree with `current_phase.md`
- [README.md](README.md)
  - should agree with the post-phase control state
- [roadmap.md](roadmap.md)
  - should agree with the post-phase control state

### Phase 07

- [app/simulation/materialize.py](app/simulation/materialize.py)
- [app/simulation/verification.py](app/simulation/verification.py)
- [tests/simulation/test_simulation_phase_07.py](tests/simulation/test_simulation_phase_07.py)

Look for:
- actionability timing drift
- next-bar-open fill mistakes
- payload/db parity gaps
- lineage-parent mismatch handling

### Phase 08

- [app/lineage/verification.py](app/lineage/verification.py)
- [app/market_data/lineage_registry.py](app/market_data/lineage_registry.py)
- [tests/lineage/test_phase_08_lineage_and_registry.py](tests/lineage/test_phase_08_lineage_and_registry.py)
- [tests/market_data/test_lineage_registry.py](tests/market_data/test_lineage_registry.py)

Look for:
- graph verifier checking the wrong abstraction layer
- missing first-class object coverage
- missing required materialization records
- parent-edge parity mistakes
- path-existence checks that are too weak or too strong

## Things Already Known To Be Intentionally True

- there is no active numbered build phase now
- phase 08 is accepted in principle for control purposes
- the graph verifier is intentionally narrower than “rerun every deep verifier for every class”
- `import_run` now has a registry materialization record for its durable manifest

## Post-Checkpoint Correction Note

After `b04a28f`, a narrow confirmed-defect correction pass landed.

Confirmed defects closed:

- nonexistent-root lineage verification silent success
- missing parent-role object-class validation
- missing typed-ID validation on simulation artifact-file accessors
- raw-batch deterministic identity drift from machine-local acquisition references
- transitive canonical identity drift from that raw-batch identity problem

Pass discipline:

- no scope broadening
- deferred risks intentionally unchanged

## Suggested Output Shape For Chat

1. findings by severity
2. exact file references
3. control/doc findings separate from code findings
4. residual risks
5. brief acceptance read only after findings
