from __future__ import annotations
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.market_data.artifacts import (
    materialize_canonical_bar_set,
    materialize_import_run_manifest,
    materialize_raw_market_data_batch,
    materialize_rejected_raw_row_log,
)
from app.market_data.canonical_bar_spec import CanonicalBarSpec
from app.market_data.ids import build_import_run_id
from app.market_data.ingest.discover import discover_csv_files
from app.market_data.ingest.load import load_valid_records, persist_rejected_records
from app.market_data.ingest.normalize import normalize_rows
from app.market_data.ingest.parse import parse_csv_file
from app.market_data.ingest.report import build_run_summary, print_run_summary
from app.market_data.ingest.validate import validate_records
from app.lineage import (
    register_canonical_bar_set,
    register_canonical_bar_spec,
    register_import_run_finished,
    register_import_run_materialization,
    register_import_run_started,
    register_raw_market_data_batch,
    register_rejected_raw_row_log,
)
from app.db.connection import get_connection
from app.db.init_db import init_db
from app.db.queries import create_import_run, finalize_import_run
from app.models.price_bar import PriceBar


@dataclass(frozen=True)
class RawMarketDataBatch:
    input_dir: str
    source_provider: str
    source_objects: tuple[str, ...]


@dataclass(frozen=True)
class CanonicalizationResult:
    source_object_index: int
    symbol: str
    source_object_path: str
    rows_parsed: int
    valid_records: list[PriceBar]
    invalid_records: list[dict[str, object]]


@dataclass(frozen=True)
class SourceObjectProgress:
    rows_parsed: int
    rows_valid: int
    rows_invalid: int
    rows_inserted: int
    rows_duplicates_skipped: int


@dataclass
class ImportRunProgress:
    current_stage: str = "run_init"
    source_object_count_processed: int = 0
    rows_parsed: int = 0
    rows_valid: int = 0
    rows_invalid: int = 0
    rows_inserted: int = 0
    rows_duplicates_skipped: int = 0
    committed_valid_records: list[PriceBar] | None = None
    committed_rejected_entries: list[dict[str, object]] | None = None

    def __post_init__(self) -> None:
        if self.committed_valid_records is None:
            self.committed_valid_records = []
        if self.committed_rejected_entries is None:
            self.committed_rejected_entries = []


def run_import(
    input_dir: str,
    db_path: str,
    schema_path: str,
    import_batch_id: str | None = None,
    timeframe: str = "1d",
    source: str = "massive_csv",
    adjustment_source_semantics: str = "none_raw",
) -> dict[str, int]:
    # Compatibility note:
    # the storage layer still keys runs by `import_batch_id`, but the orchestration
    # surface now treats the work as one `raw_market_data_batch` executed under one
    # `canonical_bar_spec` that materializes canonical bars plus rejection audit output.
    init_db(db_path, schema_path)

    raw_market_data_batch = _discover_raw_market_data_batch(input_dir, source)
    canonical_bar_spec = CanonicalBarSpec(
        timeframe=timeframe,
        source=source,
        canonical_price_basis=(
            "split_adjusted"
            if adjustment_source_semantics == "vendor_declared_split_adjusted"
            else "raw"
        ),
        adjustment_input_field=(
            "adj_close"
            if adjustment_source_semantics != "none_raw"
            else "none"
        ),
        adjustment_source_semantics=adjustment_source_semantics,
        volume_adjustment_rule=(
            "inverse_price_adjustment_ratio"
            if adjustment_source_semantics == "vendor_declared_split_adjusted"
            else "none"
        ),
    )
    import_run_id = import_batch_id or _generate_batch_id()
    progress = ImportRunProgress()
    started_at = _utc_now()
    raw_batch_artifact: dict[str, object] | None = None
    canonical_bar_set_artifact: dict[str, object] | None = None
    rejected_raw_row_log_artifact: dict[str, object] | None = None
    canonical_bar_set_materialized_at: str | None = None
    rejected_raw_row_log_materialized_at: str | None = None
    completed_run_committed = False
    completed_run_completed_at: str | None = None
    import_run_artifact: dict[str, object] | None = None

    with get_connection(db_path) as conn:
        _start_import_run(
            conn=conn,
            import_run_id=import_run_id,
            raw_market_data_batch=raw_market_data_batch,
            canonical_bar_spec=canonical_bar_spec,
            started_at=started_at,
        )
        conn.commit()

        try:
            progress.current_stage = "materialize_raw_market_data_batch"
            raw_batch_artifact = materialize_raw_market_data_batch(
                db_path=db_path,
                input_dir=input_dir,
                source_provider=raw_market_data_batch.source_provider,
                source_objects=raw_market_data_batch.source_objects,
            )
            register_raw_market_data_batch(
                conn,
                manifest=raw_batch_artifact["manifest"],
                materialized_at=_utc_now(),
                manifest_path=raw_batch_artifact["manifest_path"],
                source_objects_path=raw_batch_artifact["source_objects_path"],
            )
            register_canonical_bar_spec(
                conn,
                canonical_bar_spec=canonical_bar_spec,
                registered_at=_utc_now(),
            )
            register_import_run_started(
                conn,
                import_batch_id=import_run_id,
                raw_market_data_batch_id=str(raw_batch_artifact["raw_market_data_batch_id"]),
                canonical_bar_spec=canonical_bar_spec,
                source_object_count_total=len(raw_market_data_batch.source_objects),
                started_at=started_at,
            )
            conn.commit()

            for source_object_index, source_object_path in enumerate(raw_market_data_batch.source_objects):
                canonicalization_result = _canonicalize_source_object(
                    source_object_index=source_object_index,
                    source_object_path=source_object_path,
                    import_run_id=import_run_id,
                    canonical_bar_spec=canonical_bar_spec,
                    progress=progress,
                    adjustment_source_semantics=adjustment_source_semantics,
                )
                source_object_progress = _materialize_source_object(
                    conn=conn,
                    canonicalization_result=canonicalization_result,
                    import_run_id=import_run_id,
                    progress=progress,
                )
                conn.commit()
                _merge_source_object_progress(progress, canonicalization_result, source_object_progress)

            progress.current_stage = "run_finalize"
            canonical_bar_set_artifact = materialize_canonical_bar_set(
                db_path=db_path,
                raw_market_data_batch_content_hash=raw_batch_artifact["content_hash"],
                canonical_bar_spec=canonical_bar_spec,
                committed_valid_records=progress.committed_valid_records,
                rejected_entries=progress.committed_rejected_entries,
                source_reference_list=[
                    descriptor["source_object_name"]
                    for descriptor in raw_batch_artifact["source_object_descriptor_list"]
                ],
                source_observation_count=progress.rows_parsed,
                rejected_row_count_total=progress.rows_invalid,
            )
            rejected_raw_row_log_artifact = materialize_rejected_raw_row_log(
                db_path=db_path,
                import_batch_id=import_run_id,
                raw_market_data_batch_content_hash=raw_batch_artifact["content_hash"],
                canonical_bar_spec=canonical_bar_spec,
                status="completed",
                rejected_entries=progress.committed_rejected_entries,
            )
            canonical_bar_set_materialized_at = _utc_now()
            register_canonical_bar_set(
                conn,
                manifest=canonical_bar_set_artifact["manifest"],
                materialized_at=canonical_bar_set_materialized_at,
                manifest_path=canonical_bar_set_artifact["manifest_path"],
                rows_path=canonical_bar_set_artifact["rows_path"],
                producer_run_id=build_import_run_id(import_run_id),
            )
            if rejected_raw_row_log_artifact is not None:
                rejected_raw_row_log_materialized_at = _utc_now()
                register_rejected_raw_row_log(
                    conn,
                    manifest=rejected_raw_row_log_artifact["manifest"],
                    materialized_at=rejected_raw_row_log_materialized_at,
                    manifest_path=rejected_raw_row_log_artifact["manifest_path"],
                    entries_path=rejected_raw_row_log_artifact["entries_path"],
                    producer_run_id=build_import_run_id(import_run_id),
                )
            completed_at = _utc_now()
            _finish_import_run(
                conn=conn,
                import_run_id=import_run_id,
                raw_market_data_batch=raw_market_data_batch,
                progress=progress,
                status="completed",
                failure_reason=None,
                completed_at=completed_at,
            )
            conn.commit()
            completed_run_committed = True
            completed_run_completed_at = completed_at
            import_run_artifact = materialize_import_run_manifest(
                db_path=db_path,
                import_batch_id=import_run_id,
                raw_market_data_batch_content_hash=raw_batch_artifact["content_hash"],
                canonical_bar_spec=canonical_bar_spec,
                input_dir=input_dir,
                status="completed",
                stage_failed=None,
                failure_reason=None,
                failure_class=None,
                started_at=started_at,
                completed_at=completed_at,
                source_object_count_total=len(raw_market_data_batch.source_objects),
                source_object_count_processed=progress.source_object_count_processed,
                rows_parsed=progress.rows_parsed,
                rows_valid=progress.rows_valid,
                rows_invalid=progress.rows_invalid,
                rows_inserted=progress.rows_inserted,
                rows_duplicates_skipped=progress.rows_duplicates_skipped,
                rejected_entries=progress.committed_rejected_entries,
                canonical_bar_set_content_hash=canonical_bar_set_artifact["content_hash"],
                rejected_raw_row_log_content_hash=None
                if rejected_raw_row_log_artifact is None
                else rejected_raw_row_log_artifact["content_hash"],
            )
            register_import_run_finished(
                conn,
                import_batch_id=import_run_id,
                raw_market_data_batch_id=str(raw_batch_artifact["raw_market_data_batch_id"]),
                canonical_bar_spec=canonical_bar_spec,
                status="completed",
                failure_class=None,
                failure_message=None,
                started_at=started_at,
                completed_at=completed_at,
                source_object_count_total=len(raw_market_data_batch.source_objects),
                source_object_count_processed=progress.source_object_count_processed,
                rows_parsed=progress.rows_parsed,
                rows_valid=progress.rows_valid,
                rows_invalid=progress.rows_invalid,
                rows_inserted=progress.rows_inserted,
                rows_duplicates_skipped=progress.rows_duplicates_skipped,
                rejected_row_count_total=progress.rows_invalid,
                rejected_row_count_by_reason=_rejected_row_count_by_reason(progress.committed_rejected_entries),
                duplicate_identical_count=progress.rows_duplicates_skipped,
                duplicate_precedence_discard_count=0,
                duplicate_conflict_count=0,
                canonical_bar_set_id=canonical_bar_set_artifact["canonical_bar_set_id"],
                rejected_raw_row_log_id=None if rejected_raw_row_log_artifact is None else rejected_raw_row_log_artifact["rejected_raw_row_log_id"],
                content_hash=import_run_artifact["content_hash"],
            )
            register_import_run_materialization(
                conn,
                import_run_id=import_run_artifact["import_run_id"],
                manifest_path=import_run_artifact["manifest_path"],
                materialized_at=completed_at,
            )
            conn.commit()
        except Exception as exc:
            conn.rollback()
            if completed_run_committed:
                if raw_batch_artifact is not None and completed_run_completed_at is not None:
                    register_import_run_finished(
                        conn,
                        import_batch_id=import_run_id,
                        raw_market_data_batch_id=str(raw_batch_artifact["raw_market_data_batch_id"]),
                        canonical_bar_spec=canonical_bar_spec,
                        status="completed",
                        failure_class=None,
                        failure_message=None,
                        started_at=started_at,
                        completed_at=completed_run_completed_at,
                        source_object_count_total=len(raw_market_data_batch.source_objects),
                        source_object_count_processed=progress.source_object_count_processed,
                        rows_parsed=progress.rows_parsed,
                        rows_valid=progress.rows_valid,
                        rows_invalid=progress.rows_invalid,
                        rows_inserted=progress.rows_inserted,
                        rows_duplicates_skipped=progress.rows_duplicates_skipped,
                        rejected_row_count_total=progress.rows_invalid,
                        rejected_row_count_by_reason=_rejected_row_count_by_reason(progress.committed_rejected_entries),
                        duplicate_identical_count=progress.rows_duplicates_skipped,
                        duplicate_precedence_discard_count=0,
                        duplicate_conflict_count=0,
                        canonical_bar_set_id=canonical_bar_set_artifact["canonical_bar_set_id"],
                        rejected_raw_row_log_id=None if rejected_raw_row_log_artifact is None else rejected_raw_row_log_artifact["rejected_raw_row_log_id"],
                        content_hash=None if import_run_artifact is None else import_run_artifact["content_hash"],
                    )
                    if import_run_artifact is not None:
                        register_import_run_materialization(
                            conn,
                            import_run_id=import_run_artifact["import_run_id"],
                            manifest_path=import_run_artifact["manifest_path"],
                            materialized_at=completed_run_completed_at,
                        )
                conn.commit()
                raise

            completed_at = _utc_now()
            _finish_import_run(
                conn=conn,
                import_run_id=import_run_id,
                raw_market_data_batch=raw_market_data_batch,
                progress=progress,
                status="failed",
                failure_reason=str(exc),
                completed_at=completed_at,
            )
            if raw_batch_artifact is not None:
                if canonical_bar_set_artifact is not None and canonical_bar_set_materialized_at is not None:
                    register_canonical_bar_set(
                        conn,
                        manifest=canonical_bar_set_artifact["manifest"],
                        materialized_at=canonical_bar_set_materialized_at,
                        manifest_path=canonical_bar_set_artifact["manifest_path"],
                        rows_path=canonical_bar_set_artifact["rows_path"],
                        producer_run_id=build_import_run_id(import_run_id),
                    )
                if rejected_raw_row_log_artifact is not None and rejected_raw_row_log_materialized_at is not None:
                    register_rejected_raw_row_log(
                        conn,
                        manifest=rejected_raw_row_log_artifact["manifest"],
                        materialized_at=rejected_raw_row_log_materialized_at,
                        manifest_path=rejected_raw_row_log_artifact["manifest_path"],
                        entries_path=rejected_raw_row_log_artifact["entries_path"],
                        producer_run_id=build_import_run_id(import_run_id),
                    )
                register_import_run_finished(
                    conn,
                    import_batch_id=import_run_id,
                    raw_market_data_batch_id=str(raw_batch_artifact["raw_market_data_batch_id"]),
                    canonical_bar_spec=canonical_bar_spec,
                    status="failed",
                    failure_class=type(exc).__name__,
                    failure_message=str(exc),
                    started_at=started_at,
                    completed_at=completed_at,
                    source_object_count_total=len(raw_market_data_batch.source_objects),
                    source_object_count_processed=progress.source_object_count_processed,
                    rows_parsed=progress.rows_parsed,
                    rows_valid=progress.rows_valid,
                    rows_invalid=progress.rows_invalid,
                    rows_inserted=progress.rows_inserted,
                    rows_duplicates_skipped=progress.rows_duplicates_skipped,
                    rejected_row_count_total=progress.rows_invalid,
                    rejected_row_count_by_reason=_rejected_row_count_by_reason(progress.committed_rejected_entries),
                    duplicate_identical_count=progress.rows_duplicates_skipped,
                    duplicate_precedence_discard_count=0,
                    duplicate_conflict_count=0,
                    canonical_bar_set_id=None if canonical_bar_set_artifact is None else canonical_bar_set_artifact["canonical_bar_set_id"],
                    rejected_raw_row_log_id=None if rejected_raw_row_log_artifact is None else rejected_raw_row_log_artifact["rejected_raw_row_log_id"],
                    content_hash=None,
                )
            conn.commit()
            raise

    summary = build_run_summary(
        files_discovered=len(raw_market_data_batch.source_objects),
        rows_parsed=progress.rows_parsed,
        rows_valid=progress.rows_valid,
        rows_invalid=progress.rows_invalid,
        rows_inserted=progress.rows_inserted,
        rows_duplicates_skipped=progress.rows_duplicates_skipped,
    )
    _assert_summary_invariants(summary)
    print_run_summary(summary)
    return summary


def _discover_raw_market_data_batch(input_dir: str, source_provider: str) -> RawMarketDataBatch:
    return RawMarketDataBatch(
        input_dir=input_dir,
        source_provider=source_provider,
        source_objects=tuple(discover_csv_files(input_dir)),
    )


def _canonicalize_source_object(
    *,
    source_object_index: int,
    source_object_path: str,
    import_run_id: str,
    canonical_bar_spec: CanonicalBarSpec,
    progress: ImportRunProgress,
    adjustment_source_semantics: str,
) -> CanonicalizationResult:
    progress.current_stage = "parse"
    raw_rows = parse_csv_file(source_object_path)
    symbol = _extract_ticker_from_filename(source_object_path)

    progress.current_stage = "canonicalize"
    candidate_rows = normalize_rows(
        raw_rows,
        ticker=symbol,
        import_batch_id=import_run_id,
        timeframe=canonical_bar_spec.timeframe,
        source=canonical_bar_spec.source,
        adjustment_source_semantics=adjustment_source_semantics,
    )

    progress.current_stage = "validate"
    valid_records, invalid_records = validate_records(candidate_rows)
    return CanonicalizationResult(
        source_object_index=source_object_index,
        symbol=symbol,
        source_object_path=source_object_path,
        rows_parsed=len(raw_rows),
        valid_records=valid_records,
        invalid_records=invalid_records,
    )


def _materialize_source_object(
    *,
    conn: object,
    canonicalization_result: CanonicalizationResult,
    import_run_id: str,
    progress: ImportRunProgress,
) -> SourceObjectProgress:
    progress.current_stage = "materialize_canonical_bar_set"
    load_result = load_valid_records(conn, canonicalization_result.valid_records)

    progress.current_stage = "materialize_rejected_raw_row_log"
    persist_rejected_records(
        conn,
        canonicalization_result.invalid_records,
        import_batch_id=import_run_id,
        ticker=canonicalization_result.symbol,
        file_path=canonicalization_result.source_object_path,
    )

    return SourceObjectProgress(
        rows_parsed=canonicalization_result.rows_parsed,
        rows_valid=len(canonicalization_result.valid_records),
        rows_invalid=len(canonicalization_result.invalid_records),
        rows_inserted=load_result["rows_inserted"],
        rows_duplicates_skipped=load_result["rows_duplicates_skipped"],
    )


def _merge_source_object_progress(
    progress: ImportRunProgress,
    canonicalization_result: CanonicalizationResult,
    source_object_progress: SourceObjectProgress,
) -> None:
    progress.source_object_count_processed += 1
    progress.rows_parsed += source_object_progress.rows_parsed
    progress.rows_valid += source_object_progress.rows_valid
    progress.rows_invalid += source_object_progress.rows_invalid
    progress.rows_inserted += source_object_progress.rows_inserted
    progress.rows_duplicates_skipped += source_object_progress.rows_duplicates_skipped
    progress.committed_valid_records.extend(canonicalization_result.valid_records)
    progress.committed_rejected_entries.extend(
        _build_rejected_entries(canonicalization_result)
    )


def _start_import_run(
    *,
    conn: object,
    import_run_id: str,
    raw_market_data_batch: RawMarketDataBatch,
    canonical_bar_spec: CanonicalBarSpec,
    started_at: str,
) -> None:
    create_import_run(
        conn=conn,
        import_batch_id=import_run_id,
        source=canonical_bar_spec.source,
        timeframe=canonical_bar_spec.timeframe,
        input_path=raw_market_data_batch.input_dir,
        status="running",
        started_at=started_at,
    )


def _finish_import_run(
    *,
    conn: object,
    import_run_id: str,
    raw_market_data_batch: RawMarketDataBatch,
    progress: ImportRunProgress,
    status: str,
    failure_reason: str | None,
    completed_at: str,
) -> None:
    finalize_import_run(
        conn=conn,
        import_batch_id=import_run_id,
        completed_at=completed_at,
        status=status,
        failure_reason=failure_reason,
        stage_failed=None if status == "completed" else progress.current_stage,
        files_discovered=len(raw_market_data_batch.source_objects),
        rows_parsed=progress.rows_parsed,
        rows_valid=progress.rows_valid,
        rows_invalid=progress.rows_invalid,
        rows_inserted=progress.rows_inserted,
        rows_duplicates_skipped=progress.rows_duplicates_skipped,
    )


def _extract_ticker_from_filename(file_path: str) -> str:
    return Path(file_path).stem.split("_")[0].upper()


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _generate_batch_id() -> str:
    return f"batch-{uuid4().hex[:12]}"


def _assert_summary_invariants(summary: dict[str, int]) -> None:
    assert summary["rows_parsed"] == summary["rows_valid"] + summary["rows_invalid"]
    assert summary["rows_valid"] == summary["rows_inserted"] + summary["rows_duplicates_skipped"]


def _rejected_row_count_by_reason(rejected_entries: list[dict[str, object]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for entry in rejected_entries:
        reason = str(entry["rejection_reason_primary"])
        counts[reason] = counts.get(reason, 0) + 1
    return dict(sorted(counts.items()))


def _build_rejected_entries(
    canonicalization_result: CanonicalizationResult,
) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    for invalid_record in canonicalization_result.invalid_records:
        source_record_index = invalid_record.get("source_record_index")
        rejection_reason_list = list(invalid_record["issues"])
        entries.append(
            {
                "source_object_index": canonicalization_result.source_object_index,
                "source_object_label": Path(canonicalization_result.source_object_path).name,
                "source_record_index": source_record_index,
                "source_record_locator": f"row:{source_record_index}",
                "raw_row_json": invalid_record["raw_row"],
                "rejection_stage": invalid_record.get("rejection_stage", "validate"),
                "rejection_reason_list": rejection_reason_list,
                "rejection_reason_primary": rejection_reason_list[0],
            }
        )
    return entries
