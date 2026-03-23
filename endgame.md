- status: active
- canonical_for: project_endgame
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Endgame

## Purpose

This file defines the finished-state target for `rudedude`.

It is the semantic top of the repo. `README.md`, `roadmap.md`, `current_phase.md`, build-phase docs, task briefs, reviews, and implementation decisions must decompose toward this end state rather than invent competing project identities.

## Endgame Statement

`rudedude` is finished when it operates as an ML-first market-data platform that can take raw historical market data and reproducibly produce a disciplined artifact graph of:

- raw ingest parents and governing specs
- canonical market-data artifacts
- point-in-time-safe feature artifacts
- point-in-time-safe label artifacts
- leakage-safe dataset builds
- lineage-complete training runs and model artifacts
- row-level prediction artifacts with explicit prediction availability timing
- deterministic simulation runs driven by predictions rather than model code
- machine-checkable lineage and registry records tying the whole graph together

The core success condition is not “we can backtest” or “we can train a model once.” The core success condition is that new modeling ideas can be expressed inside a disciplined graph of typed definitions, artifacts, and execution records, then evaluated without falling back to ad hoc scripts, hidden joins, silent leakage, ambiguous timing, or undocumented assumptions.

## What This Project Must Be At Finish

At finish, `rudedude` is:

1. an artifact-first system  
   Every important stage produces a named, typed, durable artifact or run record with explicit parent links.

2. an ML-first system  
   Market data, specs, features, labels, datasets, training runs, model artifacts, prediction artifacts, simulation runs, and lineage records are first-class objects. The architecture exists to support trustworthy model development and evaluation.

3. a semantic-entry-aware and materialization-aware system  
   Deterministic semantic definitions and artifacts are distinct from execution-scoped run records and materialization provenance. Equivalent semantic rebuilds can preserve identity without pretending that every execution attempt is the same run.

4. a point-in-time-safe system  
   Feature availability, label windows, dataset joins, split assignment, prediction availability timing, and simulation action timing are all explicit and testable.

5. a reproducible system  
   Deterministic entries can be rebuilt from the same semantic inputs. Execution-scoped runs remain distinguishable attempts with truthful manifests and provenance.

6. a lineage-queryable system  
   Any terminal result can be traced upstream through direct parent links to the exact raw batch, specs, canonical bars, datasets, models, predictions, and simulations that produced it.

7. a bounded-memory, range-readable system  
   Historical data access is organized around ordered scans and partitioned reads, not universe-wide in-memory assumptions.

## Definition Of Done

The project is done when all of the following are true.

### 1. Raw market data can be ingested through an explicit parent-plus-execution lane

The system can accept one or more raw historical market-data payloads as a `raw_market_data_batch`, govern canonicalization through a `canonical_bar_spec`, and execute an `import_run` that truthfully emits:

- a `canonical_bar_set` when import succeeds
- a `rejected_raw_row_log` for row-level auditability
- a failed run record when execution fails without inventing successful artifacts

This lane must have:

- deterministic symbol, timeframe, and timestamp normalization
- explicit duplicate handling
- explicit rejected-row handling
- explicit separation between semantic artifact identity and execution provenance
- no synthetic gap filling unless explicitly defined by contract

### 2. Canonical bars are a reusable semantic market-data base

The system can materialize a `canonical_bar_set` with:

- deterministic bar-end timestamp semantics
- exact-key retrieval
- ordered time-range retrieval
- uniform price-basis semantics per artifact
- no hidden dependence on materialization path, temporary filenames, or runtime timestamps for semantic identity

### 3. Features and labels are materialized as independent reusable artifacts under explicit specs

The system can build:

- `feature_set` under `feature_spec`
- `label_set` under `label_spec`

from canonical bars, with:

- point-in-time-safe semantics
- deterministic row grain
- explicit audit window fields
- manifest and hash metadata
- direct lineage to upstream canonical bars
- no need to recompute the same features or labels inside downstream stages

### 4. Dataset builds are supervised-learning artifacts, not ad hoc joins

The system can materialize a `dataset_build` under a `dataset_spec` and `split_config` that:

- joins compatible feature and label artifacts on explicit observation keys
- enforces time-aware split logic
- supports walk-forward or holdout evaluation
- supports purge and embargo behavior when label horizons require it
- produces flat model-ready columns
- assigns deterministic `observation_id` values
- separates primary row payload from fold-membership payload
- avoids duplicating full feature/label row payloads merely to encode split membership
- records row and membership exclusions explicitly

### 5. Training is a first-class lineage stage

The system can execute a `training_run` under a `training_spec` against a declared `dataset_build` and emit `model_artifact` outputs with:

- explicit target columns
- explicit feature selection
- train-only transform discipline
- fold-aware evaluation driven by dataset fold-membership data
- deterministic or best-effort reproducibility mode
- explicit model-selection metadata
- no silent use of test rows for fitting or selection

### 6. Predictions are durable artifacts with explicit availability timing

The system can execute a `prediction_run` under a `prediction_spec` and emit a `prediction_artifact` that:

- scores a declared input dataset using a declared model artifact
- preserves input observation lineage
- preserves scoring membership context where required
- does not refit anything
- materializes flat prediction outputs
- records `prediction_available_ts` or an equivalent explicit availability boundary
- remains directly joinable back to dataset rows without loading model binaries

### 7. Simulation is downstream of predictions and respects actionability timing

The system can execute a `simulation_run` under a `simulation_spec` that:

- consumes a `prediction_artifact`
- resolves replay market data through lineage
- distinguishes `prediction_available_ts` from `first_actionable_ts`
- applies explicit action-timing, sizing, fill, fee, and valuation rules
- materializes durable decisions, orders, fills, trades, positions, and portfolio timeseries
- computes reproducible summary metrics from those durable outputs
- never calls back into model code to decide what happened

### 8. Lineage is complete, machine-checkable, and registry-backed

For every durable semantic entry, execution record, and downstream artifact, the repo can answer:

- what are the direct parents
- what spec or config governed creation
- what runtime attempt materialized it
- what content or artifact hash fingerprints it
- what downstream artifacts depend on it
- which fields are semantic identity versus materialization provenance

For any `simulation_run_id`, the system must be able to trace back to at least:

- `prediction_artifact_id`
- `prediction_spec_id`
- `model_artifact_id`
- `training_run_id`
- `training_spec_id`
- `dataset_build_id`
- `dataset_spec_id`
- `split_config_id`
- `feature_set_id`
- `feature_spec_id`
- `label_set_id`
- `label_spec_id`
- `canonical_bar_set_id`
- `canonical_bar_spec_id`
- `raw_market_data_batch_id`

without relying on filenames, path conventions, or human memory.

### 9. Storage backend changes do not change project meaning

The project may begin with SQLite and local files, but the end state must preserve the ability to move core artifacts toward partitioned Parquet or another range-read-friendly backend without changing:

- semantic contracts
- typed IDs for deterministic entries
- lineage meaning
- point-in-time semantics

Materialization provenance may change when storage changes. Semantic identity must not.

### 10. The repo itself is operable

The docs layer must support ongoing execution of the project. At finish, the repo contains:

- one canonical mission story
- one canonical endgame
- one canonical current phase
- architecture and contract docs that match the implementation
- question packets for unresolved reasoning problems
- review docs that capture what changed and what remains risky
- hygiene rules that prevent stale-doc sprawl
- a doc index and repo map that point readers and agents to the right starting places

## The Golden Path

The finished system must support this standard flow cleanly:

1. define or ingest a `raw_market_data_batch`  
2. execute `import_run` under `canonical_bar_spec`  
3. emit `canonical_bar_set` and `rejected_raw_row_log` as appropriate  
4. build `feature_set` under `feature_spec`  
5. build `label_set` under `label_spec`  
6. build `dataset_build` under `dataset_spec` and `split_config`  
7. run `training_run` under `training_spec` and emit `model_artifact`  
8. run `prediction_run` under `prediction_spec` and emit `prediction_artifact`  
9. run `simulation_run` under `simulation_spec`  
10. compare results across specs, datasets, models, predictions, and simulations using typed lineage and registry queries

That flow must work without hand-editing raw data, without notebook-only hidden state, without undocumented side paths, and without collapsing semantic identity into runtime provenance.

## Major Subsystems Required At Finish

The endgame requires all of these subsystems to exist and cohere.

### Market-data ingest and canonicalization lane

Owns raw ingest parent handling, canonicalization specs, import execution, rejection audit logs, canonical bar materialization, duplicate policy, and ordered retrieval.

### Feature store

Owns reusable point-in-time-safe feature generation from canonical bars under explicit feature specs.

### Label store

Owns reusable point-in-time-safe label generation from canonical bars under explicit label specs.

### Dataset builder

Owns supervised-learning row assembly, dataset specs, split configs, purge/embargo policy, primary-row materialization, and fold-membership materialization.

### Training and experiment layer

Owns training specs, train-only transforms, model fitting, fold evaluation, selection logic, and model artifact emission.

### Prediction layer

Owns scoring against declared inputs, explicit prediction-availability timing, and durable prediction artifact generation.

### Simulation layer

Owns decision replay, actionability timing, order/fill/accounting rules, portfolio valuation, and evaluation metrics.

### Lineage and registry layer

Owns typed IDs, manifests, direct parent validation, semantic-entry versus materialization-provenance boundaries, reverse lookup, and graph traversal.

### Repo operating layer

Owns docs, active task briefs, question packets, reviews, ADRs, and hygiene discipline so the project remains navigable as it grows.

## Non-Goals For The Endgame

The finished project is not required to be:

- a generic research notebook zoo
- a broker integration or live execution system
- a discretionary charting tool
- a general-purpose data lake for every data source
- a low-latency production trading stack
- a vague “AI trader” shell without artifact discipline
- a system that equates semantic identity with whatever machine, path, or runtime happened to materialize an artifact

Those may become adjacent systems later. They are not the definition of success for this repo.

## Failure Conditions

The project should be considered architecturally failed if any of the following remain true:

- models are trained from undocumented joins or one-off scripts
- dataset rows do not have stable observation identity
- fold participation is represented by duplicating full row payloads rather than explicit membership data
- point-in-time semantics remain implicit
- prediction availability timing remains implicit
- simulations act on predictions without an explicit actionability boundary
- simulations depend directly on model code rather than prediction artifacts
- lineage cannot be followed from terminal evaluation artifacts back to raw market-data parents and governing specs
- docs and implementation describe different project centers
- storage or materialization choices leak into semantic identity
- every new experiment requires inventing a new workflow instead of using the existing artifact graph

## Decision Standard For Future Work

Future work is good only when it makes the artifact graph stronger, safer, more reproducible, more explicit in timing, or more usable.

A proposed change should be rejected or deferred when it:

- weakens lineage
- hides timing assumptions
- mixes semantic identity with materialization provenance
- mixes training, prediction, and simulation boundaries
- introduces new artifact classes without clear contracts
- adds convenience at the cost of reproducibility
- pulls the repo away from ML-first evaluation discipline

## Related Docs

- [README.md](README.md)
- [roadmap.md](roadmap.md)
- [current_phase.md](current_phase.md)
- [docs/00_mission/project_brief.md](docs/00_mission/project_brief.md)
- [docs/00_mission/end_state.md](docs/00_mission/end_state.md)
- [docs/00_mission/success_criteria.md](docs/00_mission/success_criteria.md)
- [docs/10_architecture/system_overview.md](docs/10_architecture/system_overview.md)
- [docs/10_architecture/artifact_lineage.md](docs/10_architecture/artifact_lineage.md)
- [docs/20_contracts/typed_ids.md](docs/20_contracts/typed_ids.md)
- [docs/20_contracts/lineage_registry.md](docs/20_contracts/lineage_registry.md)
- [docs/20_contracts/raw_market_data_batch.md](docs/20_contracts/raw_market_data_batch.md)
- [docs/20_contracts/canonical_bars.md](docs/20_contracts/canonical_bars.md)
- [docs/20_contracts/dataset_builder.md](docs/20_contracts/dataset_builder.md)
- [docs/20_contracts/training_runs.md](docs/20_contracts/training_runs.md)
- [docs/20_contracts/prediction_artifacts.md](docs/20_contracts/prediction_artifacts.md)
- [docs/20_contracts/simulation_runs.md](docs/20_contracts/simulation_runs.md)
