from __future__ import annotations

from dataclasses import dataclass

from app.market_data.canonical_bar_spec import CanonicalBarSpec
from app.models.import_run import ImportRun


@dataclass(frozen=True)
class RawMarketDataBatchSummary:
    raw_market_data_batch_id: str
    content_hash: str
    source_object_count: int
    byte_count_total: int
    source_provider_family: str


@dataclass(frozen=True)
class RawMarketDataSourceObject:
    source_object_index: int
    source_object_name: str
    source_object_path: str
    content_hash: str
    byte_count: int


@dataclass(frozen=True)
class CanonicalBarSetSummary:
    canonical_bar_set_id: str
    raw_market_data_batch_id: str
    canonical_bar_spec_id: str
    canonical_bar_spec: CanonicalBarSpec
    content_hash: str
    emitted_row_count: int
    source_observation_count: int
    rejected_row_count_total: int
    duplicate_identical_count: int
    duplicate_conflict_count: int
    ts_timezone: str
    ts_convention: str
    price_basis: str
    adjustment_input_field: str
    adjustment_source_semantics: str
    volume_adjustment_rule: str


@dataclass(frozen=True)
class ImportRunArtifactSummary:
    import_run_id: str
    raw_market_data_batch_id: str
    canonical_bar_spec_id: str
    canonical_bar_spec: CanonicalBarSpec
    import_batch_id: str
    status: str
    source_object_count_total: int
    source_object_count_processed: int
    rows_parsed: int
    rows_valid: int
    rows_invalid: int
    rows_inserted: int
    rows_duplicates_skipped: int
    rejected_row_count_total: int
    duplicate_identical_count: int
    duplicate_precedence_discard_count: int
    duplicate_conflict_count: int
    canonical_bar_set_id: str | None
    canonical_bar_set_content_hash: str | None
    rejected_raw_row_log_id: str | None
    rejected_raw_row_log_content_hash: str | None


@dataclass(frozen=True)
class RejectedRawRowLogSummary:
    rejected_raw_row_log_id: str
    import_run_id: str
    raw_market_data_batch_id: str
    canonical_bar_spec_id: str
    canonical_bar_spec: CanonicalBarSpec
    import_batch_id: str
    parent_import_run_status: str
    audit_completeness_status: str
    entry_count_total: int
    source_object_count_with_rejections: int
    content_hash: str


@dataclass(frozen=True)
class RejectedRawRowLogEntry:
    source_object_index: int
    source_object_label: str
    source_record_index: int | None
    source_record_locator: str
    rejection_stage: str
    rejection_reason_primary: str
    rejection_reason_list: tuple[str, ...]


@dataclass(frozen=True)
class MarketDataRunView:
    import_run: ImportRun
    import_run_artifact_summary: ImportRunArtifactSummary
    raw_market_data_batch_summary: RawMarketDataBatchSummary
    canonical_bar_set_summary: CanonicalBarSetSummary | None
    rejected_raw_row_log_summary: RejectedRawRowLogSummary | None


@dataclass(frozen=True)
class MarketDataRunVerification:
    import_batch_id: str
    ok: bool
    issues: tuple[str, ...]


@dataclass(frozen=True)
class MarketDataRunVerificationBatch:
    run_count_checked: int
    ok: bool
    verifications: tuple[MarketDataRunVerification, ...]
