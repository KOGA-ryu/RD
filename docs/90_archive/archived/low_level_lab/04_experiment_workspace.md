- status: archived
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-21
- owner: shared

# Experiment Workspace

This file defines the intended workspace layout for experiments.

## Goal

Keep experimental code visible and easy to compare without polluting the trusted core path.

## Suggested Layout

```text
experiments/
  index/
    notes/
    benches/
    variants/
```

The same pattern can be used later for:

- `parse/`
- `normalize/`
- `validate/`
- `storage_prep/`

## Meaning

### `variants/`

Alternative implementations live here.

Examples:

- `linear_scan.py`
- `dict_index.py`
- `sorted_bisect.py`

### `benches/`

Benchmark harnesses live here.

Examples:

- `bench_index_lookup.py`
- `bench_index_build.py`

### `notes/`

Short lesson notes live here.

Examples:

- `2026-03-20-linear-vs-dict.md`

## Rule

Experiment code should not silently replace production code.

If an experiment proves itself, then it can be promoted deliberately.
