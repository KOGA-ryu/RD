- status: active
- canonical_for: project_center_adr
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# ADR 0001: ML-First Project Center

## Status

Accepted

## Purpose

This ADR locks the durable center of gravity for `rudedude`.

It exists so that phase work, contracts, architecture docs, storage choices, and implementation slices do not drift into competing project identities.

## Context

The repo can be interpreted in several superficially plausible ways:

- a generic trading engine that may later gain ML support
- a backtesting framework with models attached as optional helpers
- a market-data storage layer with downstream experimentation left ad hoc
- an ML-first market-data platform with explicit artifact, timing, and lineage discipline

Those directions are not equivalent.

Without one durable decision, implementation will drift toward convenience boundaries instead of semantic boundaries. That creates the exact failure mode this repo is trying to avoid: hidden joins, mixed training and evaluation stages, weak lineage, and unverifiable point-in-time behavior.

## Decision

`rudedude` is an ML-first market-data platform.

The project center is the artifact graph that transforms raw historical market data into reusable, lineage-complete ML and evaluation artifacts.

The following are first-class objects, not helper side tables:

- raw market-data batches
- canonical bar artifacts
- feature artifacts
- label artifacts
- dataset builds
- training runs
- model artifacts
- prediction artifacts
- simulation runs
- the deterministic definition objects and registry surfaces that govern them

## Architectural Commitments

### 1. ML is the organizing principle

The repo is not a generic trading engine with ML added later.

Storage, normalization, feature generation, label generation, dataset assembly, training, prediction, and simulation all exist to support trustworthy model development and evaluation.

### 2. The artifact graph is the system spine

The primary architecture is:

```text
raw market data
-> canonical bars
-> feature set
-> label set
-> dataset build
-> training run
-> model artifact
-> prediction run
-> prediction artifact
-> simulation run
```

That graph, plus its definition/config objects and registry, is the semantic center of the repo.

### 3. Semantic identity is separate from materialization provenance

The system distinguishes between:

- deterministic semantic entries such as specs, configs, and deterministic artifacts
- execution-scoped run records
- materialization and audit provenance

Runtime timestamps, storage locations, and materialization paths support traceability, but they do not define semantic identity.

### 4. Simulation is downstream of prediction artifacts

Simulation must consume scored prediction artifacts under explicit replay rules.

Simulation is not allowed to bypass prediction artifacts and call model code directly as its primary decision input.

### 5. Point-in-time safety is architectural, not optional

The following must be explicit and testable:

- canonical bar availability timing
- feature availability at `as_of_ts`
- label future-window semantics
- dataset row assembly and fold membership
- `prediction_available_ts`
- `first_actionable_ts`
- purge and embargo behavior where relevant

### 6. Reproducibility and leakage control are core requirements

The project is not successful if it can only produce one-off experimental results.

The system must preserve:

- deterministic semantic manifests where required
- explicit parent links
- typed IDs
- auditability of exclusions, splits, and rebuilds
- strict separation between training, prediction, and simulation boundaries

## Consequences

This decision implies all of the following.

### Architecture consequences

- labels and datasets are not secondary helper tables
- prediction artifacts remain separate from simulation outputs
- storage strategy must serve the artifact graph rather than replace it
- registry and lineage validation must be designed early
- contract docs must describe both semantic artifacts and execution/materialization boundaries clearly

### Implementation consequences

- phase work must be bounded around artifact and contract seams
- convenience shortcuts that hide timing or lineage are architectural regressions
- train-only transforms belong in training, not feature materialization
- simulation rules must remain explicit and reproducible
- dataset assembly must preserve row identity and fold membership without collapsing them into ambiguous payloads

### Repo-operation consequences

- docs must maintain one clear project center
- ADRs, contracts, phase docs, and task briefs must agree on the ML-first identity
- roadmap and phase work should be evaluated against whether they strengthen the artifact graph and timing discipline

## What This ADR Rejects

This ADR rejects treating the repo as:

- a generic trading engine with ML added later
- a backtesting-first framework where models are optional helpers
- a storage layer plus notebooks with hidden downstream joins
- a system where simulation can bypass durable prediction artifacts
- a project where runtime materialization details define artifact meaning

## Decision Standard For Future Changes

A future change is aligned with this ADR only if it strengthens at least one of the following without weakening the others:

- artifact clarity
- lineage completeness
- point-in-time safety
- reproducibility
- evaluation discipline
- storage/back-end portability of semantic identity

A change should be challenged or deferred if it:

- mixes training, prediction, and simulation boundaries
- hides semantic identity inside runtime provenance
- weakens typed lineage
- introduces convenience joins that are not artifactized
- makes timing assumptions less explicit

## Related Docs

- [../../endgame.md](../../endgame.md)
- [../10_architecture/system_overview.md](../10_architecture/system_overview.md)
- [../10_architecture/artifact_lineage.md](../10_architecture/artifact_lineage.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)
- [../20_contracts/dataset_builder.md](../20_contracts/dataset_builder.md)
- [../20_contracts/prediction_artifacts.md](../20_contracts/prediction_artifacts.md)
- [../20_contracts/simulation_runs.md](../20_contracts/simulation_runs.md)
