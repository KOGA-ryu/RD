- status: active
- canonical_for: raw_market_data_batch_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Contract: Raw Market Data Batch

## Purpose

The raw market data batch is the immutable pre-normalization parent artifact for market-data ingest.

Its job is to preserve acquired source payloads and source-level provenance exactly enough that canonical bar builds can be rerun, audited, and compared without reacquiring external data.

It exists so the system has a durable raw input boundary before any:

- symbol normalization
- timeframe normalization
- timestamp interpretation into canonical semantics
- numeric coercion
- duplicate handling
- rejected-row classification
- canonical bar emission

## Non-Goals

The raw market data batch does not:

- define canonical symbol meaning
- define canonical timeframe meaning
- define canonical bar timestamps
- parse numeric values into normalized market-data fields
- reject malformed rows as invalid market data
- collapse duplicates
- emit canonical OHLCV rows
- assign dataset, training, prediction, or simulation semantics

Those responsibilities begin downstream.

## Artifact Name

`raw_market_data_batch`

## Parent Artifacts

V1 has no required internal typed parent artifacts for `raw_market_data_batch`.

External provenance such as:

- local files
- downloaded files
- vendor exports
- API pulls
- object-store snapshots

must be captured in batch metadata and source-object descriptors, not as internal typed parent links.

## What The Batch Must Preserve

A raw market data batch must preserve enough information to make downstream parsing deterministic and auditable.

At minimum, it must preserve:

- the raw payload for each source object
- the source-object boundary for each payload
- the per-object acquisition/provenance descriptor
- the per-object content fingerprint
- the ordering of source objects within the batch
- the source-local order of records within each source object, when record-level access is exposed

The batch is immutable once committed.

## Source Object Model

A batch consists of one or more source objects.

A source object is a single acquired raw payload unit, such as:

- one CSV file
- one compressed CSV file
- one JSON lines file
- one API export blob
- one vendor payload object

V1 does not require a universal parsed row schema at the raw-batch layer.

## Source Object Descriptor Contract

Each source object must have a durable descriptor sufficient for audit and replay.

Required descriptor fields:

- `source_object_index`
- `source_object_name` or equivalent stable label
- `source_provider`
- `content_hash`
- `byte_count` or equivalent payload-size field
- `compression_descriptor`
- `encoding_descriptor`
- `schema_variant_hint` or `none`
- `timeframe_hint` or `none`
- `symbol_namespace_hint` or `none`
- `source_timezone_hint` or `none`
- `acquisition_reference` or `none`

These hints are compatibility and audit metadata. They are not canonical truth.

## Payload Preservation Contract

The batch must preserve each source object in one of these implementation-equivalent ways:

- exact raw bytes, with explicit encoding/compression descriptors
- exact raw text, with explicit encoding descriptor and a guarantee that downstream parsing sees the same text content on replay

The system may choose any backend representation, but the preserved payload must support deterministic reparse under the declared source-object descriptors.

The raw-batch layer must not silently normalize line endings, delimiters, timestamps, symbols, or numeric fields if that would change downstream parse results.

## Row And Record Semantics

The raw market data batch does not define a canonical market-observation key.

At this stage, the relevant identity is:

- batch membership
- source-object membership
- source-local record position, if record-level access is exposed

If record-level locators are exposed, they must be source-local and deterministic, for example:

- `source_object_index + line_number`
- `source_object_index + row_number`
- `source_object_index + byte_offset`

These are audit locators, not typed artifact IDs.

## Materialized Components

A raw market data batch must materialize:

- the raw payload store
- the source-object manifest
- the batch manifest

It may additionally materialize implementation-specific indexes or stream helpers, but those do not replace the required preserved payload and manifests.

## Compatibility Contract With Canonical Ingest

A downstream canonical-bar import must be able to validate whether a `canonical_bar_spec` is compatible with a `raw_market_data_batch` before parsing begins.

At minimum, compatibility validation may depend on:

- provider identity
- schema variant hints
- encoding descriptors
- compression descriptors
- source timezone hints
- timeframe hints
- symbol namespace hints

If deterministic compatibility cannot be established from the batch metadata and import configuration, the canonical import must fail rather than guess.

## Required Metadata

- `raw_market_data_batch_id`
- `source_provider_family` or `mixed`
- `source_object_count`
- `source_object_descriptor_list`
- `content_hash`
- `byte_count_total`
- `encoding_descriptor_set`
- `compression_descriptor_set`
- `schema_variant_hint_set`
- `timeframe_hint_set`
- `symbol_namespace_hint_set`
- `source_timezone_hint_set`
- `acquisition_reference_list`
- `row_count_hint_total` or `none`
- `created_at`

`content_hash` must be derived from a deterministic canonical serialization of:

- ordered source-object descriptors
- per-object content hashes
- any semantic batch fields required to distinguish one preserved raw batch from another

Runtime noise such as local temp paths must not affect `raw_market_data_batch_id` or batch `content_hash`.

## Invariants

- the batch is immutable after commit
- each source object has a stable descriptor and content fingerprint
- source-object ordering in the batch is deterministic
- raw payload preservation is sufficient to support deterministic downstream reparse
- hints remain hints; they do not become canonical truth at this layer
- malformed or duplicate source records may exist in the raw batch without making the batch invalid
- no canonical-market-data semantics are introduced at this layer
- storage migration does not change typed identity when preserved content and semantic batch metadata are unchanged

## Failure Conditions

The batch creation or validation process must fail, not silently coerce, when:

- a required source payload is missing
- a source-object descriptor is incomplete for required fields
- a stored payload does not match its recorded content fingerprint
- source-object ordering is ambiguous
- the batch manifest cannot be generated deterministically
- the system cannot guarantee deterministic downstream replay of the preserved payload

Malformed market-data rows inside preserved payloads are not, by themselves, batch-creation failures. They become relevant during downstream parsing and canonicalization.

## Retrieval Expectations

- retrieval is keyed by `raw_market_data_batch_id`
- the full source-object manifest is retrievable without reparsing payloads
- each source object is retrievable independently
- payload retrieval preserves source-object identity and ordering
- downstream import logic can consume the preserved raw payload without reacquiring external data
- audit tools can interpret source-local locators used by rejected-row logs or import diagnostics

The raw-batch layer is not required to support canonical time-range retrieval. That begins at the canonical-bar layer.

## Test Targets

- deterministic batch identity on fixed source inputs
- exact payload round-trip preservation
- stable source-object ordering
- stable per-object content fingerprints
- failure on descriptor/payload fingerprint mismatch
- failure on ambiguous batch manifest generation
- compatibility-check support for downstream canonical ingest
- retrieval of individual source objects and manifest metadata without reparsing the whole batch

## Open Dependencies

This contract should remain aligned with:

- `docs/20_contracts/canonical_bars.md`
- `docs/20_contracts/typed_ids.md`
- `docs/20_contracts/market_data_invariants.md`
- `docs/10_architecture/artifact_lineage.md`
