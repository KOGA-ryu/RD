- status: archived
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-21
- owner: shared

# Lab Structure Notes

## Guiding Principle

Abstract around data movement and data shape, not around services.

Good seams:

- parser
- normalizer
- validator
- indexer
- storage prep

Weak seams:

- managers
- service factories
- broad repositories
- controller-style abstractions

## Production Core vs Experiment Code

Keep a clear split:

- production core
  - simplest trusted path
  - the thing you rely on

- experiment code
  - alternate implementations
  - benchmark harnesses
  - learning-oriented structures

Do not confuse:

- "best current implementation"

with:

- "interesting structure to study"

## Best Next Step

Build the indexing experiment first.

That gives the cleanest early answer to:

- is a lower-level structure sensible here?
- what does exact-key lookup actually cost?
- what does a hash-based helper buy over the simplest path?
