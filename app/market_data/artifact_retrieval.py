from __future__ import annotations

from app.market_data.artifact_models import (
    CanonicalBarSetSummary,
    ImportRunArtifactSummary,
    MarketDataRunVerification,
    MarketDataRunVerificationBatch,
    MarketDataRunView,
    RawMarketDataBatchSummary,
    RawMarketDataSourceObject,
    RejectedRawRowLogEntry,
    RejectedRawRowLogSummary,
)
from app.market_data.market_parent import MarketHistorySliceSummary
from app.market_data.artifacts import (
    filter_rejected_raw_row_log_entries,
    get_artifact_root,
    get_market_data_artifact_root,
    get_canonical_bar_set_manifest,
    get_canonical_bar_set_manifest_by_id,
    get_canonical_bar_set_summary,
    get_canonical_bar_set_summary_by_id,
    get_import_run_manifest,
    get_import_run_summary,
    get_market_data_parent_manifest_by_id,
    get_market_history_slice_manifest,
    get_market_history_slice_manifest_by_id,
    get_market_history_slice_summary,
    get_market_history_slice_summary_by_id,
    get_raw_market_data_batch_manifest,
    get_raw_market_data_batch_manifest_by_id,
    get_raw_market_data_batch_summary,
    get_raw_market_data_batch_summary_by_id,
    get_raw_market_data_source_object_bytes,
    get_rejected_raw_row_log_manifest,
    get_rejected_raw_row_log_summary,
    list_canonical_bar_set_rows,
    list_market_data_parent_rows_by_id,
    list_market_history_slice_rows,
    list_raw_market_data_source_objects,
    list_rejected_raw_row_log_entries,
)
from app.market_data.artifact_verification import (
    collect_missing_linked_artifact_issues,
    verify_completed_market_data_run_view,
    verify_completed_market_data_runs,
)
from app.market_data.retrieval.import_runs import get_import_run, list_import_runs


def get_market_data_run_view(
    db_path: str,
    import_batch_id: str,
) -> MarketDataRunView | None:
    import_run = get_import_run(db_path, import_batch_id)
    if import_run is None:
        return None

    import_run_manifest_path = get_artifact_root(db_path) / "import_runs" / import_batch_id / "manifest.json"
    if not import_run_manifest_path.exists():
        return None
    if collect_missing_linked_artifact_issues(db_path, import_batch_id):
        return None

    import_run_manifest = get_import_run_manifest(db_path, import_batch_id)
    import_run_artifact_summary = get_import_run_summary(db_path, import_batch_id)
    raw_market_data_batch_summary = get_raw_market_data_batch_summary(
        db_path,
        import_run_manifest["raw_market_data_batch_content_hash"],
    )

    canonical_bar_set_summary = None
    if import_run_artifact_summary.canonical_bar_set_content_hash is not None:
        canonical_bar_set_summary = get_canonical_bar_set_summary(
            db_path,
            import_run_artifact_summary.canonical_bar_set_content_hash,
        )

    rejected_raw_row_log_summary = None
    if import_run_artifact_summary.rejected_raw_row_log_content_hash is not None:
        rejected_raw_row_log_summary = get_rejected_raw_row_log_summary(
            db_path,
            import_batch_id,
        )

    return MarketDataRunView(
        import_run=import_run,
        import_run_artifact_summary=import_run_artifact_summary,
        raw_market_data_batch_summary=raw_market_data_batch_summary,
        canonical_bar_set_summary=canonical_bar_set_summary,
        rejected_raw_row_log_summary=rejected_raw_row_log_summary,
    )


def list_market_data_run_views(
    db_path: str,
    *,
    status: str | None = None,
    limit: int | None = None,
) -> list[MarketDataRunView]:
    run_rows = list_import_runs(db_path, status=status, limit=None)
    run_views: list[MarketDataRunView] = []

    for run_row in run_rows:
        run_view = get_market_data_run_view(db_path, run_row.import_batch_id)
        if run_view is not None:
            run_views.append(run_view)
            if limit is not None and len(run_views) >= limit:
                break

    return run_views


def list_market_data_run_views_for_canonical_bar_spec(
    db_path: str,
    canonical_bar_spec_id: str,
    *,
    status: str | None = None,
    limit: int | None = None,
) -> list[MarketDataRunView]:
    run_views = list_market_data_run_views(
        db_path,
        status=status,
        limit=None,
    )
    matching_run_views = [
        run_view
        for run_view in run_views
        if run_view.import_run_artifact_summary.canonical_bar_spec_id == canonical_bar_spec_id
    ]
    if limit is not None:
        return matching_run_views[:limit]
    return matching_run_views


def list_canonical_bar_set_summaries_for_canonical_bar_spec(
    db_path: str,
    canonical_bar_spec_id: str,
    *,
    limit: int | None = None,
) -> list[CanonicalBarSetSummary]:
    summaries: list[CanonicalBarSetSummary] = []
    for run_view in list_market_data_run_views_for_canonical_bar_spec(
        db_path,
        canonical_bar_spec_id,
        status="completed",
        limit=None,
    ):
        if run_view.canonical_bar_set_summary is not None:
            summaries.append(run_view.canonical_bar_set_summary)
            if limit is not None and len(summaries) >= limit:
                break
    return summaries


def list_market_data_run_views_for_raw_market_data_batch(
    db_path: str,
    raw_market_data_batch_id: str,
    *,
    status: str | None = None,
    limit: int | None = None,
) -> list[MarketDataRunView]:
    run_views = list_market_data_run_views(
        db_path,
        status=status,
        limit=None,
    )
    matching_run_views = [
        run_view
        for run_view in run_views
        if run_view.raw_market_data_batch_summary.raw_market_data_batch_id == raw_market_data_batch_id
    ]
    if limit is not None:
        return matching_run_views[:limit]
    return matching_run_views


def list_canonical_bar_set_summaries_for_raw_market_data_batch(
    db_path: str,
    raw_market_data_batch_id: str,
    *,
    limit: int | None = None,
) -> list[CanonicalBarSetSummary]:
    summaries: list[CanonicalBarSetSummary] = []
    for run_view in list_market_data_run_views_for_raw_market_data_batch(
        db_path,
        raw_market_data_batch_id,
        status="completed",
        limit=None,
    ):
        if run_view.canonical_bar_set_summary is not None:
            summaries.append(run_view.canonical_bar_set_summary)
            if limit is not None and len(summaries) >= limit:
                break
    return summaries


__all__ = [
    "CanonicalBarSetSummary",
    "ImportRunArtifactSummary",
    "MarketHistorySliceSummary",
    "MarketDataRunVerification",
    "MarketDataRunVerificationBatch",
    "MarketDataRunView",
    "RawMarketDataBatchSummary",
    "RawMarketDataSourceObject",
    "RejectedRawRowLogEntry",
    "RejectedRawRowLogSummary",
    "filter_rejected_raw_row_log_entries",
    "get_artifact_root",
    "get_market_data_artifact_root",
    "get_canonical_bar_set_manifest",
    "get_canonical_bar_set_manifest_by_id",
    "get_canonical_bar_set_summary",
    "get_canonical_bar_set_summary_by_id",
    "get_import_run_manifest",
    "get_import_run_summary",
    "get_market_data_parent_manifest_by_id",
    "get_market_data_run_view",
    "get_market_history_slice_manifest",
    "get_market_history_slice_manifest_by_id",
    "get_market_history_slice_summary",
    "get_market_history_slice_summary_by_id",
    "get_raw_market_data_batch_manifest",
    "get_raw_market_data_batch_manifest_by_id",
    "get_raw_market_data_batch_summary",
    "get_raw_market_data_batch_summary_by_id",
    "get_raw_market_data_source_object_bytes",
    "get_rejected_raw_row_log_manifest",
    "get_rejected_raw_row_log_summary",
    "list_canonical_bar_set_rows",
    "list_market_data_parent_rows_by_id",
    "list_market_history_slice_rows",
    "list_canonical_bar_set_summaries_for_canonical_bar_spec",
    "list_canonical_bar_set_summaries_for_raw_market_data_batch",
    "list_market_data_run_views",
    "list_market_data_run_views_for_canonical_bar_spec",
    "list_market_data_run_views_for_raw_market_data_batch",
    "list_raw_market_data_source_objects",
    "list_rejected_raw_row_log_entries",
    "verify_completed_market_data_run_view",
    "verify_completed_market_data_runs",
]
