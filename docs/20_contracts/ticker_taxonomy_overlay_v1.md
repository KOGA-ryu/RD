- status: active
- canonical_for: ticker_taxonomy_overlay_v1_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-19
- owner: shared

# Contract: Ticker Taxonomy Overlay v1

## Purpose

This document defines the curated, repo-owned taxonomy overlay used to
deterministically complete `common_stock` and `adr` rows after identity has
already been resolved by the organized-universe reference overlay.

This overlay is:

- human-maintained
- current-state only
- the single business-taxonomy source of truth for deterministic company-linked
  prefill in this slice

It is **not**:

- a live feed
- a Parquet artifact
- a byproduct mined from completed agent CSVs

Canonical artifact path:

- `data/ticker_taxonomy_overlay_v1.csv`

## Row Key

Each row is keyed by:

- `norm_ticker`
- `norm_exchange`

Duplicate `(norm_ticker, norm_exchange)` rows are a **hard failure**.

## Required Columns

| field | required column | blank allowed | notes |
| --- | --- | --- | --- |
| `norm_ticker` | yes | no | uppercase listing ticker |
| `norm_exchange` | yes | no | exact canonical exchange value after normalization |
| `instrument_class` | yes | no | must be `common_stock` or `adr` |
| `company_name` | yes | no | used for deterministic identity-taxonomy conflict checks |
| `cik` | yes | yes | blank allowed; non-blank values use zero-padded 10-digit SEC CIK form |
| `sector` | yes | no | required business taxonomy field |
| `industry` | yes | no | required business taxonomy field |
| `subindustry` | yes | yes | optional finer taxonomy |
| `taxonomy_source` | yes | no | lowercase snake_case identifier |
| `taxonomy_version` | yes | no | non-empty version token |
| `taxonomy_confidence` | yes | no | controlled enum |
| `default_research_universe_candidate` | yes | yes | blank means “use class default” |
| `taxonomy_reviewed_by` | yes | no | curator identity |
| `taxonomy_reviewed_at` | yes | no | `YYYY-MM-DDTHH:MM:SSZ` |
| `taxonomy_notes` | yes | yes | optional curation notes |

## Instrument Class Scope

Only these values are allowed:

- `common_stock`
- `adr`

Any other class in the overlay is invalid.

## Taxonomy Field Formats

### `cik`

`cik` may be blank.

If present, it must be stored and compared in canonical SEC form:

- digits only
- zero-padded to 10 digits

Example:

- `0000320193`

### `taxonomy_confidence`

Allowed enum values:

- `high`
- `medium`
- `low`

Deterministic company-linked prefill in this slice accepts only `high`.

### `taxonomy_source`

`taxonomy_source` must be lowercase snake_case, for example:

- `curated_current_market_taxonomy`

### `taxonomy_version`

`taxonomy_version` must be a non-empty token matching:

- letters
- digits
- `.`
- `_`
- `-`

Example:

- `current_v1`

### `taxonomy_reviewed_at`

`taxonomy_reviewed_at` must use one exact UTC timestamp format:

- `YYYY-MM-DDTHH:MM:SSZ`

### `default_research_universe_candidate`

Allowed values:

- blank
- `true`
- `false`

Blank means:

- use the class default during deterministic prefill
- `true` for `common_stock`
- `false` for `adr`

## Exact Exchange Normalization

Exchange normalization is shared between the overlay loader and the prefill
matcher.

Normalization steps:

1. trim leading/trailing whitespace
2. collapse internal whitespace to a single space
3. uppercase
4. apply these synonym mappings

Mappings:

- `NASDAQ`, `NASDAQ GLOBAL SELECT`, `NASDAQ GLOBAL MARKET`, `NASDAQ CAPITAL MARKET`, `XNAS` -> `NASDAQ`
- `NYSE`, `XNYS` -> `NYSE`
- `NYSE ARCA`, `ARCA`, `ARCX` -> `NYSE ARCA`
- `NYSE AMERICAN`, `AMEX`, `ASE`, `XASE` -> `NYSE AMERICAN`

Any other exchange value becomes the normalized uppercase literal and must match
exactly on both sides.

No fuzzy exchange matching is allowed.

## Company-Name Conflict Rule

The company-name comparison is deterministic.

If either side is blank:

- skip the name check

Otherwise normalize both values by:

1. uppercasing
2. removing punctuation
3. collapsing whitespace
4. stripping these terminal legal suffix tokens repeatedly:
   - `INC`, `INCORPORATED`
   - `CORP`, `CORPORATION`
   - `CO`, `COMPANY`
   - `LTD`, `LIMITED`
   - `PLC`
   - `SA`, `NV`

After normalization, the names must match exactly.

If the normalized names differ:

- deterministic prefill is skipped with `identity_taxonomy_name_conflict`

No fuzzy name matching is allowed in this slice.

## Deterministic Prefill Gate

The taxonomy overlay may complete a `common_stock` or `adr` row only when all
of these are true:

- generated identity overlay `overlay_status = matched`
- generated identity overlay `instrument_class IN ('common_stock', 'adr')`
- generated identity overlay `match_confidence = high`
- generated identity overlay `listing_exchange` is present and normalizes successfully
- generated identity overlay `security_key` is present
- exactly one taxonomy row matches `(norm_ticker, norm_exchange)`
- if both identity and taxonomy rows have `cik`, they must match after the same 10-digit CIK normalization
- normalized company names do not conflict
- taxonomy overlay row is validator-clean
- taxonomy overlay `taxonomy_confidence = high`

`security_key` always comes from the generated identity overlay in this slice.
The taxonomy overlay never creates or overrides it.

## Hard Failure vs Skip Semantics

The overlay loader itself hard-fails on:

- duplicate `(norm_ticker, norm_exchange)` rows
- missing required columns
- invalid instrument classes
- invalid `taxonomy_confidence`
- invalid `taxonomy_source`
- invalid `taxonomy_version`
- invalid `taxonomy_reviewed_at`

During prefill, deterministic company-linked rows may be skipped only for:

- `taxonomy_missing`
- `identity_not_high_confidence`
- `identity_exchange_missing`
- `identity_taxonomy_cik_conflict`
- `identity_taxonomy_name_conflict`
- `taxonomy_low_confidence`

There is **no** `taxonomy_duplicate` skip reason. Duplicate overlay rows are a
loader failure, not a row-level skip.

## Provenance Requirements

Every taxonomy-prefilled row must carry lineage that includes:

- identity overlay snapshot fingerprint
- identity overlay match method
- identity overlay match confidence
- generated identity `security_key`
- taxonomy overlay artifact path
- taxonomy overlay fingerprint
- taxonomy overlay row key
- source package fingerprint
- prefill run fingerprint

## Seeded Repo Overlay

The repo may carry a seeded initial overlay at:

- `data/ticker_taxonomy_overlay_v1.csv`

That seeded file is still subject to this full contract and validator.
