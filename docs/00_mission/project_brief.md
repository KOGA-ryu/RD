- status: active
- canonical_for: mission
- supersedes: ../90_archive/superseded/project_definition.md
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Project Brief

## Purpose

Canonical project-purpose doc.

This file defines what `rudedude` is, what it is for, and what kinds of work fit or do not fit the project. When other docs drift on project identity, this file wins unless a later accepted ADR explicitly overrides it.

## Mission Statement

`rudedude` is an ML-first market-data platform.

Its purpose is to transform raw historical market data into reproducible, point-in-time-safe, leakage-safe artifacts for model development, scoring, and evaluation under explicit lineage and timing rules.

The project is successful when new modeling ideas can move through a stable artifact graph rather than through ad hoc notebooks, hidden joins, one-off scripts, or undocumented execution assumptions.

## Center Of Gravity

The project is centered on first-class artifacts and execution records for:

1. raw market-data batches
2. canonical bar sets
3. feature sets
4. label sets
5. dataset builds
6. training runs
7. model artifacts
8. prediction artifacts
9. simulation runs
10. lineage and registry records that connect them

The center of gravity is the artifact graph itself, not a generic backtester, a notebook workflow, or a monolithic trainer.

## What The Project Must Do

At a mission level, `rudedude` must support all of the following:

- ingest and normalize raw historical market data into canonical bars
- build reusable point-in-time-safe feature artifacts
- build reusable point-in-time-safe label artifacts
- assemble leakage-safe supervised-learning datasets under explicit split rules
- train models under explicit fold and transform boundaries
- emit durable prediction artifacts separate from model fitting
- evaluate predictions through simulation rules that are explicit and reproducible
- preserve direct lineage from terminal evaluation artifacts back to source market data

## Core Architectural Commitments

The following commitments define the project’s identity.

### 1. ML-first, not backtester-first

The system exists to support trustworthy model development and evaluation. Simulation is important, but it is downstream of the modeling pipeline rather than the project’s center.

### 2. Artifact-first, not notebook-first

Important work products must exist as named, typed, durable artifacts or run records. If a result matters to model development or evaluation, it should not live only inside transient notebook state.

### 3. Market data is the approved upstream base

Features and labels are derived from canonical market data artifacts, not from hidden side inputs embedded inside downstream scripts.

### 4. Point-in-time semantics are explicit

Feature availability, label horizons, dataset joins, split logic, prediction timing, and simulation action timing are part of the project’s architecture, not informal implementation details.

### 5. Training, prediction, and simulation stay separate

Training emits model artifacts. Prediction emits scored artifacts. Simulation consumes prediction artifacts rather than calling model code directly.

### 6. Lineage is mandatory

Direct parent links, typed IDs, and manifest-level traceability are required. The system must be able to answer what produced a result and what depends on it.

### 7. Storage choices do not define meaning

The project may evolve from simple local storage to stronger artifact storage, but backend changes must not change the contracts, typed identities, or lineage semantics.

## What This Project Is Not

`rudedude` is not:

- a generic trading-engine architecture with ML stapled on later
- a backtester that happens to train models sometimes
- a notebook-only experimentation environment
- a live broker integration stack
- a low-latency execution system
- a grab bag of scripts without durable contracts
- a simulation layer coupled directly to model code

## Non-Goals

The project does not aim to make these the center of the repo:

- discretionary charting workflows
- ad hoc research pipelines without lineage
- generic data-lake ambitions unrelated to the artifact graph
- workflow convenience that weakens reproducibility or timing safety

These may become adjacent tools later, but they are not the mission of this repository.

## Decision Standard

A proposed change fits the project only if it strengthens or preserves at least one of the following:

- artifact clarity
- lineage quality
- point-in-time safety
- reproducibility
- evaluation discipline
- bounded, explicit stage boundaries

A proposed change should be rejected or deferred when it:

- weakens lineage
- hides timing assumptions
- collapses training, prediction, and simulation into one step
- shifts the project back toward notebook-only or script-only workflows
- treats storage details as semantic identity
- makes the system more convenient at the cost of reproducibility

## Related Docs

- [end_state.md](end_state.md)
- [success_criteria.md](success_criteria.md)
- [../../endgame.md](../../endgame.md)
- [../70_decisions/adr_0001_ml_first_project_center.md](../70_decisions/adr_0001_ml_first_project_center.md)
- [../10_architecture/system_overview.md](../10_architecture/system_overview.md)
- [../10_architecture/artifact_lineage.md](../10_architecture/artifact_lineage.md)
