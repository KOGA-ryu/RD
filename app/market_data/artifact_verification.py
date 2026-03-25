from __future__ import annotations

import hashlib
import json
from pathlib import Path

from app.db.connection import get_connection
from app.market_data.artifact_models import (
    MarketDataRunVerification,
    MarketDataRunVerificationBatch,
)
from app.market_data.artifacts import (
    get_artifact_root,
    get_canonical_bar_set_manifest,
    get_import_run_manifest,
    get_raw_market_data_batch_manifest,
    get_raw_market_data_source_object_bytes,
    get_rejected_raw_row_log_manifest,
    list_canonical_bar_set_rows,
    list_raw_market_data_source_objects,
    list_rejected_raw_row_log_entries,
)
from app.market_data.retrieval.import_runs import get_import_run, list_import_runs
from app.market_data.retrieval.rejected_rows import list_rejected_rows_for_run


def verify_completed_market_data_run_view(
    db_path: str,
    import_batch_id: str,
) -> MarketDataRunVerification | None:
    from app.market_data.artifact_retrieval import get_market_data_run_view

    import_run = get_import_run(db_path, import_batch_id)
    if import_run is None:
        return None

    import_run_manifest_path = get_artifact_root(db_path) / "import_runs" / import_batch_id / "manifest.json"
    if not import_run_manifest_path.exists():
        return MarketDataRunVerification(
            import_batch_id=import_batch_id,
            ok=False,
            issues=("missing root import_run manifest",),
        )

    missing_link_issues = collect_missing_linked_artifact_issues(
        db_path,
        import_batch_id,
    )
    if missing_link_issues:
        return MarketDataRunVerification(
            import_batch_id=import_batch_id,
            ok=False,
            issues=tuple(missing_link_issues),
        )

    run_view = get_market_data_run_view(db_path, import_batch_id)
    if run_view is None:
        return None

    issues: list[str] = []
    import_run = run_view.import_run
    artifact_run = run_view.import_run_artifact_summary
    import_run_manifest = get_import_run_manifest(db_path, import_batch_id)
    raw_batch_content_hash = import_run_manifest["raw_market_data_batch_content_hash"]
    raw_batch_manifest = get_raw_market_data_batch_manifest(
        db_path,
        raw_batch_content_hash,
    )

    if import_run.status != "completed":
        issues.append("run status is not completed")

    if artifact_run.status != import_run.status:
        issues.append("artifact run status does not match db run status")
    if artifact_run.source_object_count_total != import_run.files_discovered:
        issues.append("source_object_count_total does not match files_discovered")
    if artifact_run.rows_parsed != import_run.rows_parsed:
        issues.append("rows_parsed does not match")
    if artifact_run.rows_valid != import_run.rows_valid:
        issues.append("rows_valid does not match")
    if artifact_run.rows_invalid != import_run.rows_invalid:
        issues.append("rows_invalid does not match")
    if artifact_run.rows_inserted != import_run.rows_inserted:
        issues.append("rows_inserted does not match")
    if artifact_run.rows_duplicates_skipped != import_run.rows_duplicates_skipped:
        issues.append("rows_duplicates_skipped does not match")
    if artifact_run.rejected_row_count_total != import_run.rows_invalid:
        issues.append("rejected_row_count_total does not match rows_invalid")
    if artifact_run.duplicate_identical_count != import_run.rows_duplicates_skipped:
        issues.append("duplicate_identical_count does not match rows_duplicates_skipped")
    if import_run_manifest["raw_market_data_batch_content_hash"] != run_view.raw_market_data_batch_summary.content_hash:
        issues.append("import run manifest raw_market_data_batch_content_hash does not match raw batch summary")
    if artifact_run.canonical_bar_set_content_hash != (
        None if run_view.canonical_bar_set_summary is None else run_view.canonical_bar_set_summary.content_hash
    ):
        issues.append("import run manifest canonical_bar_set_content_hash does not match canonical bar set summary")
    if artifact_run.rejected_raw_row_log_content_hash != (
        None if run_view.rejected_raw_row_log_summary is None else run_view.rejected_raw_row_log_summary.content_hash
    ):
        issues.append("import run manifest rejected_raw_row_log_content_hash does not match rejected log summary")
    if artifact_run.import_run_id != import_run.import_run_id:
        issues.append("import run artifact summary import_run_id does not match db import_run_id")
    if artifact_run.raw_market_data_batch_id != run_view.raw_market_data_batch_summary.raw_market_data_batch_id:
        issues.append("import run artifact summary raw_market_data_batch_id does not match raw batch summary")
    if _compute_import_run_manifest_content_hash(import_run_manifest) != import_run_manifest["content_hash"]:
        issues.append("import run manifest content_hash does not match computed payload hash")
    if _compute_raw_market_data_batch_manifest_content_hash(raw_batch_manifest) != raw_batch_manifest["content_hash"]:
        issues.append("raw_market_data_batch manifest content_hash does not match computed payload hash")

    raw_source_objects = list_raw_market_data_source_objects(
        db_path,
        raw_batch_content_hash,
    )
    if len(raw_source_objects) != run_view.raw_market_data_batch_summary.source_object_count:
        issues.append("raw batch source object count does not match stored source objects")
    if sum(source_object.byte_count for source_object in raw_source_objects) != run_view.raw_market_data_batch_summary.byte_count_total:
        issues.append("raw batch byte_count_total does not match stored source object payload sizes")
    if raw_batch_manifest["raw_market_data_batch_id"] != run_view.raw_market_data_batch_summary.raw_market_data_batch_id:
        issues.append("raw batch manifest raw_market_data_batch_id does not match raw batch summary")
    for source_object in raw_source_objects:
        payload = get_raw_market_data_source_object_bytes(
            db_path,
            raw_batch_content_hash,
            source_object.source_object_index,
        )
        if len(payload) != source_object.byte_count:
            issues.append(
                f"raw source object byte_count does not match stored payload: {source_object.source_object_name}"
            )
        if hashlib.sha256(payload).hexdigest() != source_object.content_hash:
            issues.append(
                f"raw source object content_hash does not match stored payload: {source_object.source_object_name}"
            )

    canonical_summary = run_view.canonical_bar_set_summary
    if canonical_summary is None:
        issues.append("completed run is missing canonical_bar_set_summary")
    else:
        canonical_bar_set_content_hash = artifact_run.canonical_bar_set_content_hash
        canonical_manifest = get_canonical_bar_set_manifest(
            db_path,
            canonical_bar_set_content_hash,
        )
        canonical_rows = list_canonical_bar_set_rows(
            db_path,
            canonical_bar_set_content_hash,
        )
        if canonical_manifest["canonical_bar_set_id"] != canonical_summary.canonical_bar_set_id:
            issues.append("canonical bar set manifest canonical_bar_set_id does not match canonical summary")
        if canonical_manifest["raw_market_data_batch_id"] != canonical_summary.raw_market_data_batch_id:
            issues.append("canonical bar set manifest raw_market_data_batch_id does not match canonical summary")
        if canonical_manifest["canonical_bar_spec_id"] != canonical_summary.canonical_bar_spec_id:
            issues.append("canonical bar set manifest canonical_bar_spec_id does not match canonical summary")
        if canonical_summary.raw_market_data_batch_id != run_view.raw_market_data_batch_summary.raw_market_data_batch_id:
            issues.append("canonical bar set summary raw_market_data_batch_id does not match raw batch summary")
        if canonical_summary.canonical_bar_spec_id != artifact_run.canonical_bar_spec_id:
            issues.append("canonical bar set summary canonical_bar_spec_id does not match import run artifact summary")
        if artifact_run.canonical_bar_set_id != canonical_summary.canonical_bar_set_id:
            issues.append("import run artifact summary canonical_bar_set_id does not match canonical bar set summary")
        if _compute_canonical_bar_set_manifest_content_hash(canonical_manifest, canonical_rows) != canonical_manifest["content_hash"]:
            issues.append("canonical_bar_set manifest content_hash does not match computed payload hash")
        if len(canonical_rows) != canonical_summary.emitted_row_count:
            issues.append("canonical rows payload count does not match canonical emitted_row_count")
        db_canonical_rows = _list_import_run_price_bar_payloads(db_path, import_batch_id)
        if canonical_rows != db_canonical_rows:
            issues.append("canonical rows payload does not match db price_bars for import run")
        if canonical_summary.source_observation_count != import_run.rows_parsed:
            issues.append("canonical source_observation_count does not match rows_parsed")
        if canonical_summary.emitted_row_count != import_run.rows_valid - import_run.rows_duplicates_skipped:
            issues.append("canonical emitted_row_count does not match inserted canonical rows")
        if canonical_summary.rejected_row_count_total != import_run.rows_invalid:
            issues.append("canonical rejected_row_count_total does not match rows_invalid")

    rejected_summary = run_view.rejected_raw_row_log_summary
    expected_rejected_entries = import_run.rows_invalid
    if expected_rejected_entries == 0:
        if rejected_summary is not None:
            issues.append("clean completed run should not have rejected_raw_row_log_summary")
    else:
        if rejected_summary is None:
            issues.append("completed run with invalid rows is missing rejected_raw_row_log_summary")
        else:
            rejected_manifest = get_rejected_raw_row_log_manifest(
                db_path,
                import_batch_id,
            )
            rejected_entries = list_rejected_raw_row_log_entries(
                db_path,
                import_batch_id,
            )
            rejected_entry_payloads = _list_rejected_raw_row_log_entry_payloads(
                db_path,
                import_batch_id,
            )
            if rejected_manifest["rejected_raw_row_log_id"] != rejected_summary.rejected_raw_row_log_id:
                issues.append("rejected log manifest rejected_raw_row_log_id does not match rejected log summary")
            if rejected_manifest["import_run_id"] != rejected_summary.import_run_id:
                issues.append("rejected log manifest import_run_id does not match rejected log summary")
            if rejected_manifest["raw_market_data_batch_id"] != rejected_summary.raw_market_data_batch_id:
                issues.append("rejected log manifest raw_market_data_batch_id does not match rejected log summary")
            if rejected_manifest["canonical_bar_spec_id"] != rejected_summary.canonical_bar_spec_id:
                issues.append("rejected log manifest canonical_bar_spec_id does not match rejected log summary")
            if rejected_summary.import_run_id != artifact_run.import_run_id:
                issues.append("rejected log summary import_run_id does not match import run artifact summary")
            if rejected_summary.raw_market_data_batch_id != run_view.raw_market_data_batch_summary.raw_market_data_batch_id:
                issues.append("rejected log summary raw_market_data_batch_id does not match raw batch summary")
            if rejected_summary.canonical_bar_spec_id != artifact_run.canonical_bar_spec_id:
                issues.append("rejected log summary canonical_bar_spec_id does not match import run artifact summary")
            if artifact_run.rejected_raw_row_log_id != rejected_summary.rejected_raw_row_log_id:
                issues.append("import run artifact summary rejected_raw_row_log_id does not match rejected log summary")
            if _compute_rejected_raw_row_log_manifest_content_hash(
                rejected_manifest,
                rejected_entry_payloads,
            ) != rejected_manifest["content_hash"]:
                issues.append("rejected_raw_row_log manifest content_hash does not match computed payload hash")
            db_rejected_rows = list_rejected_rows_for_run(
                db_path,
                import_batch_id,
            )
            if len(rejected_entries) != rejected_summary.entry_count_total:
                issues.append("rejected log payload count does not match entry_count_total")
            if len({entry.source_object_index for entry in rejected_entries}) != rejected_summary.source_object_count_with_rejections:
                issues.append("rejected log source_object_count_with_rejections does not match payload entries")
            if _rejected_log_entries_do_not_match_db_rows(rejected_entry_payloads, db_rejected_rows):
                issues.append("rejected log payload does not match db rejected_rows for import run")
            if rejected_summary.entry_count_total != expected_rejected_entries:
                issues.append("rejected log entry_count_total does not match rows_invalid")
            if rejected_summary.parent_import_run_status != import_run.status:
                issues.append("rejected log parent status does not match db run status")
            if rejected_summary.audit_completeness_status != "complete":
                issues.append("completed run rejected log is not marked complete")

    return MarketDataRunVerification(
        import_batch_id=import_batch_id,
        ok=not issues,
        issues=tuple(issues),
    )


def verify_completed_market_data_runs(
    db_path: str,
    *,
    limit: int | None = None,
) -> MarketDataRunVerificationBatch:
    verifications: list[MarketDataRunVerification] = []
    completed_runs = list_import_runs(
        db_path,
        status="completed",
        limit=None,
    )

    for run_row in completed_runs:
        verification = verify_completed_market_data_run_view(
            db_path,
            run_row.import_batch_id,
        )
        if verification is not None:
            verifications.append(verification)
            if limit is not None and len(verifications) >= limit:
                break

    return MarketDataRunVerificationBatch(
        run_count_checked=len(verifications),
        ok=all(verification.ok for verification in verifications),
        verifications=tuple(verifications),
    )


def collect_missing_linked_artifact_issues(
    db_path: str,
    import_batch_id: str,
) -> list[str]:
    import_run_manifest_path = get_artifact_root(db_path) / "import_runs" / import_batch_id / "manifest.json"
    if not import_run_manifest_path.exists():
        return []

    import_run_manifest = get_import_run_manifest(db_path, import_batch_id)
    issues: list[str] = []

    raw_batch_manifest_path = (
        get_artifact_root(db_path)
        / "raw_market_data_batches"
        / import_run_manifest["raw_market_data_batch_content_hash"]
        / "manifest.json"
    )
    if not raw_batch_manifest_path.exists():
        issues.append("import run manifest points to missing raw_market_data_batch artifact")

    canonical_bar_set_content_hash = import_run_manifest["canonical_bar_set_content_hash"]
    if canonical_bar_set_content_hash is not None:
        canonical_manifest_path = (
            get_artifact_root(db_path)
            / "canonical_bar_sets"
            / canonical_bar_set_content_hash
            / "manifest.json"
        )
        if not canonical_manifest_path.exists():
            issues.append("import run manifest points to missing canonical_bar_set artifact")

    rejected_raw_row_log_content_hash = import_run_manifest["rejected_raw_row_log_content_hash"]
    if rejected_raw_row_log_content_hash is not None:
        rejected_manifest_path = (
            get_artifact_root(db_path)
            / "rejected_raw_row_logs"
            / import_batch_id
            / "manifest.json"
        )
        if not rejected_manifest_path.exists():
            issues.append("import run manifest points to missing rejected_raw_row_log artifact")

    return issues


def _list_import_run_price_bar_payloads(
    db_path: str,
    import_batch_id: str,
) -> list[dict[str, object]]:
    query = """
    SELECT ticker, timeframe, ts, open, high, low, close, volume, source
    FROM price_bars
    WHERE import_batch_id = ?
    ORDER BY ts ASC, ticker ASC
    """
    with get_connection(db_path) as conn:
        rows = conn.execute(query, (import_batch_id,)).fetchall()

    return [
        {
            "ticker": row["ticker"],
            "timeframe": row["timeframe"],
            "ts": row["ts"],
            "open": row["open"],
            "high": row["high"],
            "low": row["low"],
            "close": row["close"],
            "volume": row["volume"],
            "source": row["source"],
        }
        for row in rows
    ]


def _compute_raw_market_data_batch_manifest_content_hash(
    manifest: dict[str, object],
) -> str:
    return _sha256_json(
        {
            "artifact_type": manifest["artifact_type"],
            "source_provider_family": manifest["source_provider_family"],
            "source_object_descriptor_list": [
                {
                    key: value
                    for key, value in descriptor.items()
                    if key != "source_object_name"
                }
                for descriptor in manifest["source_object_descriptor_list"]
            ],
        }
    )


def _compute_canonical_bar_set_manifest_content_hash(
    manifest: dict[str, object],
    canonical_rows: list[dict[str, object]],
) -> str:
    return _sha256_json(
        {
            "artifact_type": manifest["artifact_type"],
            "raw_market_data_batch_content_hash": manifest["raw_market_data_batch_content_hash"],
            "canonical_bar_spec_content_hash": manifest["canonical_bar_spec_content_hash"],
            "source_observation_count": manifest["source_observation_count"],
            "rejected_row_count_by_reason": manifest["rejected_row_count_by_reason"],
            "duplicate_identical_count": manifest["duplicate_identical_count"],
            "duplicate_conflict_count": manifest["duplicate_conflict_count"],
            "rows": canonical_rows,
        }
    )


def _compute_rejected_raw_row_log_manifest_content_hash(
    manifest: dict[str, object],
    rejected_entry_payloads: list[dict[str, object]],
) -> str:
    return _sha256_json(
        {
            "artifact_type": manifest["artifact_type"],
            "import_batch_id": manifest["import_batch_id"],
            "entries": rejected_entry_payloads,
            "audit_completeness_status": manifest["audit_completeness_status"],
        }
    )


def _compute_import_run_manifest_content_hash(
    manifest: dict[str, object],
) -> str:
    return _sha256_json(
        {
            "artifact_type": manifest["artifact_type"],
            "raw_market_data_batch_content_hash": manifest["raw_market_data_batch_content_hash"],
            "canonical_bar_spec_content_hash": manifest["canonical_bar_spec_content_hash"],
            "status": manifest["status"],
            "stage_failed": manifest["stage_failed"],
            "failure_class": manifest["failure_class"],
            "failure_reason": manifest["failure_reason"],
            "source_object_count_total": manifest["source_object_count_total"],
            "source_object_count_processed": manifest["source_object_count_processed"],
            "rows_parsed": manifest["rows_parsed"],
            "rows_valid": manifest["rows_valid"],
            "rows_invalid": manifest["rows_invalid"],
            "rows_inserted": manifest["rows_inserted"],
            "rows_duplicates_skipped": manifest["rows_duplicates_skipped"],
            "rejected_row_count_total": manifest["rejected_row_count_total"],
            "rejected_row_count_by_reason": manifest["rejected_row_count_by_reason"],
            "duplicate_identical_count": manifest["duplicate_identical_count"],
            "duplicate_precedence_discard_count": manifest["duplicate_precedence_discard_count"],
            "duplicate_conflict_count": manifest["duplicate_conflict_count"],
            "canonical_bar_set_id": manifest["canonical_bar_set_id"],
            "canonical_bar_set_content_hash": manifest["canonical_bar_set_content_hash"],
            "rejected_raw_row_log_id": manifest["rejected_raw_row_log_id"],
            "rejected_raw_row_log_content_hash": manifest["rejected_raw_row_log_content_hash"],
        }
    )


def _sha256_json(payload: dict[str, object]) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()


def _list_rejected_raw_row_log_entry_payloads(
    db_path: str,
    import_batch_id: str,
) -> list[dict[str, object]]:
    entries_path = get_artifact_root(db_path) / "rejected_raw_row_logs" / import_batch_id / "entries.jsonl"
    return [
        json.loads(line)
        for line in entries_path.read_text(encoding="utf-8").splitlines()
        if line
    ]


def _rejected_log_entries_do_not_match_db_rows(
    rejected_entries: list[dict[str, object]],
    db_rejected_rows: list[object],
) -> bool:
    if len(rejected_entries) != len(db_rejected_rows):
        return True

    for rejected_entry, db_row in zip(rejected_entries, db_rejected_rows, strict=True):
        if rejected_entry["source_object_label"] != Path(db_row.file_path).name:
            return True
        if tuple(rejected_entry["rejection_reason_list"]) != tuple(json.loads(db_row.issues_json)):
            return True
        if rejected_entry["rejection_reason_primary"] != json.loads(db_row.issues_json)[0]:
            return True
        if rejected_entry["source_record_locator"] != f"row:{rejected_entry['source_record_index']}":
            return True
        if rejected_entry["source_record_index"] is None:
            return True
        if json.loads(db_row.raw_row_json) != rejected_entry["raw_row_json"]:
            return True

    return False


__all__ = [
    "collect_missing_linked_artifact_issues",
    "verify_completed_market_data_runs",
    "verify_completed_market_data_run_view",
]
