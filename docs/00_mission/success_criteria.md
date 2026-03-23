- status: active
- canonical_for: success_criteria
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Success Criteria

## Purpose

Define what success means for `rudedude` at the system level.

This file is narrower than `endgame.md`. `endgame.md` describes the finished-state vision. This file defines the concrete conditions that must be true for the project to count as successful rather than merely promising.

## Core Success Standard

`rudedude` succeeds only if it can repeatedly turn raw historical market data into trustworthy ML evaluation artifacts through an explicit, lineage-complete, point-in-time-safe artifact graph.

Success is not:
- training one model once
- producing one attractive backtest
- having a large number of docs or scripts
- collecting data without artifact discipline

Success is:
- reproducible data artifacts
- explicit semantic definitions
- deterministic or truthfully scoped execution records
- durable predictions separate from simulation logic
- simulation results that are traceable back to exact upstream artifacts

## System-Level Success Conditions

### 1. The artifact graph is explicit and complete

The project must expose first-class contracts for:
- raw market data batches
- canonical bar specs and canonical bar artifacts
- feature specs and feature artifacts
- label specs and label artifacts
- dataset specs, split configs, and dataset artifacts
- training specs, training runs, and model artifacts
- prediction specs, prediction runs, and prediction artifacts
- simulation specs and simulation runs
- typed IDs and lineage registry behavior

No critical stage may depend on undocumented intermediate state or notebook-only conventions.

### 2. Market-data ingress is deterministic and auditable

The system must be able to:
- ingest raw historical market data through explicit `raw_market_data_batch` inputs
- canonicalize that data under an explicit `canonical_bar_spec`
- emit a reproducible `canonical_bar_set`
- record execution through `import_run`
- preserve row-level rejection audit through `rejected_raw_row_log`

This path must support:
- deterministic symbol, timeframe, and timestamp normalization
- deterministic duplicate handling
- explicit invalid-row rejection behavior
- exact-key retrieval and ordered range retrieval over canonical bars
- absence-based gap handling rather than silent synthetic fill

### 3. Feature artifacts are reusable and point-in-time safe

The system must be able to produce `feature_set` artifacts from canonical bars under explicit `feature_spec` definitions.

Success requires:
- deterministic observation grain
- explicit `as_of_ts` semantics
- explicit feature window audit fields
- no use of future data after `as_of_ts`
- reusable flat feature columns rather than opaque blobs
- deterministic warmup/null behavior

### 4. Label artifacts are reusable and point-in-time safe

The system must be able to produce `label_set` artifacts from canonical bars under explicit `label_spec` definitions.

Success requires:
- deterministic label semantics
- explicit anchor behavior
- explicit forward-window behavior
- explicit `label_window_end_ts`
- no silent truncation of incomplete future windows
- reusable flat label columns rather than opaque blobs

### 5. Dataset builds are supervised-learning artifacts, not ad hoc joins

The system must be able to materialize `dataset_build` artifacts from compatible feature and label artifacts under explicit `dataset_spec` and `split_config` definitions.

Success requires:
- deterministic join behavior on explicit observation keys
- deterministic `observation_id` assignment
- explicit primary-row payload separate from fold-membership payload
- time-aware split assignment only
- purge and embargo support where label windows require it
- explicit exclusion accounting
- flat model-ready columns without nested feature/label blobs

### 6. Training is a first-class lineage stage

The system must be able to execute `training_run` workflows governed by explicit `training_spec` definitions and emit durable `model_artifact` outputs.

Success requires:
- fold-aware training behavior
- explicit feature and target selection
- train-only transform discipline
- no use of test rows for fitting, tuning, or refit
- explicit metric capture
- explicit model-selection behavior
- lineage from every model artifact back to the exact dataset build and training spec

### 7. Predictions are durable artifacts separate from training and simulation

The system must be able to execute `prediction_run` workflows governed by explicit `prediction_spec` definitions and emit durable `prediction_artifact` outputs.

Success requires:
- scoring against declared inputs only
- no refit of transforms, calibrators, or models at prediction time
- preservation of `observation_id` and fold-membership context
- explicit prediction output schema
- explicit `prediction_available_ts` or equivalent prediction-availability boundary
- direct joinability back to the scored dataset rows

### 8. Simulation consumes prediction artifacts, not model code

The system must be able to execute `simulation_run` workflows governed by explicit `simulation_spec` definitions.

Success requires:
- simulation input anchored on `prediction_artifact`
- replay market data resolved through lineage, not ad hoc side loading
- explicit action-timing rules
- explicit distinction between decisions, orders, fills, trades, positions, and portfolio state
- deterministic or truthfully scoped execution assumptions
- explicit `first_actionable_ts` behavior where timing matters
- durable evaluation outputs and reproducible summary metrics

A simulation is not successful if it calls back into raw model code to decide what happened.

### 9. Typed IDs and lineage queries work across the graph

The system must support:
- typed IDs for artifacts, definitions, configs, runs, and row-level observations
- explicit direct parent links
- lineage traversal from downstream artifacts back to upstream data
- semantic-parent versus materialization-provenance separation
- registry validation of parent completeness and role correctness
- storage-backend independence of semantic identity

At minimum, the system must be able to trace a simulation result back through predictions, models, datasets, features, labels, and canonical bars without relying on filenames or human memory.

### 10. Reproducibility is truthful

The system must distinguish clearly between:
- deterministic semantic definitions
- deterministic data artifacts
- execution-scoped run records
- execution-derived materializations

Success requires:
- equal semantic inputs reproduce equal deterministic IDs where promised
- repeated execution attempts remain distinguishable where they are meant to be runtime-scoped
- runtime audit metadata does not silently contaminate semantic identity
- storage location, local paths, and materialization details do not redefine the meaning of artifacts

### 11. The repo itself remains operable as a control plane

The project is not successful if the docs layer collapses into contradiction.

Success requires:
- one canonical endgame
- one canonical current phase
- contract docs aligned with architecture docs
- task, review, and question surfaces aligned with actual work
- hygiene rules that keep stale docs out of active circulation
- a readable entry path for both humans and coding agents

## Acceptance Questions

The project should be able to answer “yes” to all of the following.

1. Can we rebuild canonical bars from the same raw batch and spec without changing their semantic identity?
2. Can we explain exactly what each feature and label row means at `as_of_ts`?
3. Can we build datasets with deterministic row identity and time-aware fold membership?
4. Can we prove that training never used test rows for fitting or selection?
5. Can we generate predictions without refitting anything?
6. Can we run simulation purely from prediction artifacts plus declared replay rules?
7. Can we trace any downstream artifact back to exact upstream parents through typed lineage?
8. Can we change storage backend without changing semantic meaning?
9. Can a new work slice be executed from the docs without guessing which files are authoritative?

If any of these answers is still “no,” the project is not yet successful.

## Failure Indicators

The project should be considered unsuccessful if any of the following remain true:
- critical joins exist only in code or notebooks and not in contracts
- point-in-time semantics are implicit rather than explicit
- training, prediction, and simulation boundaries are blurred
- predictions are not durable artifacts
- simulation depends directly on model code rather than scored artifacts
- lineage cannot be traversed reliably
- deterministic IDs are polluted by runtime metadata
- active docs disagree about what the project is or what phase is active

## Related Docs

- [../../endgame.md](../../endgame.md)
- [project_brief.md](project_brief.md)
- [end_state.md](end_state.md)
- [../10_architecture/system_overview.md](../10_architecture/system_overview.md)
- [../10_architecture/artifact_lineage.md](../10_architecture/artifact_lineage.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)
