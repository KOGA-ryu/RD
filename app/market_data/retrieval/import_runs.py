from __future__ import annotations

from app.db.connection import get_connection
from app.models.import_run import ImportRun


def get_import_run(
    db_path: str,
    import_batch_id: str,
) -> ImportRun | None:
    if not isinstance(import_batch_id, str) or not import_batch_id.strip():
        raise ValueError("import_batch_id is required")

    query = """
    SELECT
        import_batch_id,
        source,
        timeframe,
        input_path,
        status,
        started_at,
        completed_at,
        failure_reason,
        stage_failed,
        files_discovered,
        rows_parsed,
        rows_valid,
        rows_invalid,
        rows_inserted,
        rows_duplicates_skipped
    FROM import_runs
    WHERE import_batch_id = ?
    """

    with get_connection(db_path) as conn:
        row = conn.execute(query, (import_batch_id,)).fetchone()

    if row is None:
        return None
    return _row_to_import_run(row)


def list_import_runs(
    db_path: str,
    status: str | None = None,
    limit: int | None = None,
) -> list[ImportRun]:
    query = """
    SELECT
        import_batch_id,
        source,
        timeframe,
        input_path,
        status,
        started_at,
        completed_at,
        failure_reason,
        stage_failed,
        files_discovered,
        rows_parsed,
        rows_valid,
        rows_invalid,
        rows_inserted,
        rows_duplicates_skipped
    FROM import_runs
    """
    parameters: list[object] = []

    if status is not None:
        if not isinstance(status, str) or not status.strip():
            raise ValueError("status must be a non-empty string")
        query += " WHERE status = ?"
        parameters.append(status)

    query += " ORDER BY started_at DESC, import_batch_id DESC"

    if limit is not None:
        query += " LIMIT ?"
        parameters.append(limit)

    with get_connection(db_path) as conn:
        rows = conn.execute(query, parameters).fetchall()

    return [_row_to_import_run(row) for row in rows]


def _row_to_import_run(row: object) -> ImportRun:
    return ImportRun(
        import_batch_id=row["import_batch_id"],
        source=row["source"],
        timeframe=row["timeframe"],
        input_path=row["input_path"],
        status=row["status"],
        started_at=row["started_at"],
        completed_at=row["completed_at"],
        failure_reason=row["failure_reason"],
        stage_failed=row["stage_failed"],
        files_discovered=row["files_discovered"],
        rows_parsed=row["rows_parsed"],
        rows_valid=row["rows_valid"],
        rows_invalid=row["rows_invalid"],
        rows_inserted=row["rows_inserted"],
        rows_duplicates_skipped=row["rows_duplicates_skipped"],
    )


__all__ = ["get_import_run", "list_import_runs"]
