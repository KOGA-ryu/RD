- status: active
- canonical_for: end_state
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# End State

## Purpose

This file expands the intended finished operating state of `rudedude`.

It sits one layer below `endgame.md`.

- `endgame.md` defines the canonical finish line and decision standard.
- this file describes what that finished state looks like in practice for operators, developers, and the repo itself.

## Finished-System Picture

At end state, `rudedude` operates as an ML-first market-data platform with a stable artifact graph, explicit timing semantics, and reproducible evaluation flow.

The system is able to take raw historical market data and move it through a controlled sequence of artifact-producing stages until the user can compare trained models and simulated outcomes without relying on ad hoc scripts, hidden notebook state, or undocumented joins.

The finished system supports all of the following as normal, repeatable operations:

- raw market-data intake as versioned source artifacts
- canonical bar materialization under an explicit canonicalization spec
- reusable feature-set generation under explicit feature specs
- reusable label-set generation under explicit label specs
- dataset builds under explicit dataset and split definitions
- training runs that emit durable model artifacts
- prediction runs that emit durable row-level prediction artifacts
- simulation runs driven by prediction artifacts rather than model code
- lineage queries from terminal outputs back to upstream market-data artifacts

## What “Operationally Finished” Means

The system is operationally finished when a new experiment no longer requires inventing a new workflow.

Instead, the normal path is:

1. choose or create specs
2. materialize artifacts
3. train from a declared dataset build
4. score through a declared prediction run
5. simulate through a declared simulation spec
6. compare outcomes through lineage-aware metrics and manifests

That flow should feel standard, not improvised.

## End-State Properties

### 1. Artifact-first operation

The platform revolves around durable, typed artifacts and run records.

This includes first-class treatment of:

- `raw_market_data_batch`
- `canonical_bar_set`
- `feature_set`
- `label_set`
- `dataset_build`
- `training_run`
- `model_artifact`
- `prediction_run`
- `prediction_artifact`
- `simulation_run`

Important semantic definitions are also first-class:

- `canonical_bar_spec`
- `feature_spec`
- `label_spec`
- `dataset_spec`
- `split_config`
- `training_spec`
- `prediction_spec`
- `simulation_spec`

### 2. Explicit timing safety

The end state makes timing boundaries explicit and testable.

That includes:

- bar availability at canonical timestamps
- feature availability at `as_of_ts`
- label-window timing and anchor semantics
- fold and split membership timing
- `prediction_available_ts` for scored outputs
- `first_actionable_ts` for simulation behavior

Timing assumptions are not buried in code comments or informal convention.

### 3. Separation of semantic lineage from materialization provenance

The system distinguishes between:

- semantic artifact identity
- runtime materialization attempts
- audit metadata about where and when payloads were written

Equivalent semantic artifacts can be recognized as the same logical artifact even when materialized by different runs or stored through different backends.

This distinction must be visible in typed IDs, manifests, lineage traversal, and registry behavior.

### 4. Dataset discipline for ML work

The end state includes dataset builds that are reliable enough to serve as the standard input for model work.

That means:

- feature and label artifacts are joined only under explicit compatibility rules
- split assignment is deterministic and time-aware
- purge and embargo behavior can be enforced where needed
- row identity is stable within a dataset build
- fold membership is explicit rather than implied
- downstream training does not need to recompute dataset semantics

### 5. Clear training / prediction / simulation boundaries

The system does not collapse these stages together.

At end state:

- training fits models and emits model artifacts
- prediction scores rows and emits prediction artifacts
- simulation consumes prediction artifacts and market replay data under declared assumptions

Simulation does not call back into model code to decide what happened.

### 6. Queryable lineage

A user must be able to start from any terminal result and work backward through the graph.

For example, from a `simulation_run_id`, the platform should make it straightforward to recover:

- which prediction artifact was consumed
- which model artifact generated those predictions
- which training run produced that model artifact
- which dataset build was used for training and/or scoring
- which feature and label artifacts fed the dataset build
- which canonical bars and raw market-data batch formed the upstream base

### 7. Storage portability without semantic drift

The end state allows backend evolution.

The project may start with simpler storage and later adopt more scalable storage, but the following must remain stable across that transition:

- artifact contracts
- typed IDs
- manifest meaning
- lineage rules
- retrieval expectations at the contract level

Storage changes are allowed to improve performance and operability. They are not allowed to change the meaning of the graph.

## Normal End-State Workflow

A normal end-state workflow should look like this:

1. ingest a raw batch under a declared canonical bar spec
2. materialize canonical bars and record import audit artifacts
3. build feature and label artifacts from canonical bars
4. build a dataset from those artifacts using dataset and split definitions
5. execute a training run to emit model artifacts and training metrics
6. execute a prediction run to emit row-level scored outputs
7. execute a simulation run with explicit timing, sizing, fill, fee, and valuation assumptions
8. compare outputs across runs using manifests, metrics, and lineage traversal

This workflow should be routine enough that the system can support many variants without losing coherence.

## What The Repo Looks Like At End State

At end state, the repo itself is also disciplined.

It has:

- one canonical project brief
- one canonical endgame
- one canonical current phase
- architecture docs that match the actual contracts
- contract docs that match the actual code boundaries
- phase docs and task briefs that match the actual build slice
- review docs that record what changed and what remains risky
- a lineage-aware reading order for humans and agents
- hygiene rules strong enough to prevent stale planning sprawl

The docs layer is not decorative. It is part of the operating system of the project.

## What The User Experience Should Feel Like

At finish, working in `rudedude` should feel constrained in the good sense.

A user should be able to ask:

- what is the current market-data source for this artifact
- what feature spec generated this feature set
- what split config governed this dataset build
- which training spec produced this model artifact
- when were these predictions considered available
- under what simulation assumptions were these results produced

and get precise answers from manifests, typed IDs, and registry lookups instead of reconstructing the story manually.

## Non-Goals Of The End State

The end state does not require `rudedude` to become:

- a live trading engine
- a broker integration stack
- a discretionary charting product
- a generic analytics warehouse for every possible dataset
- a notebook-centric experimentation environment
- a vague “AI trader” shell with weak artifact discipline

Those may become adjacent systems. They are not the target operating state of this repo.

## Failure Signs Relative To End State

The system has not reached end state if any of the following remain normal:

- model work depends on undocumented ad hoc joins
- the same concept is represented by multiple incompatible docs
- timing assumptions are implicit rather than explicit
- simulation behavior depends directly on model code instead of prediction artifacts
- equivalent semantic artifacts cannot be recognized across materializations
- lineage queries depend on filenames, paths, or human memory
- storage choices leak into semantic identity

## Relationship To Current Work

This file describes the destination, not the current slice.

Questions about what to build now should defer to:

- `docs/10_architecture/current_control_state.md`
- `docs/10_architecture/program_map.md`
- `docs/10_architecture/promotion_frontier.md`
- the active task brief

Questions about what “finished” means should defer first to:

- `endgame.md`
- this file
- `success_criteria.md`

## Related Docs

- [../../endgame.md](../../endgame.md)
- [project_brief.md](project_brief.md)
- [success_criteria.md](success_criteria.md)
- [../10_architecture/system_overview.md](../10_architecture/system_overview.md)
- [../10_architecture/artifact_lineage.md](../10_architecture/artifact_lineage.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)
