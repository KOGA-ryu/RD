from __future__ import annotations

from app.db.connection import get_connection
from app.models.rejected_row import RejectedRow


def list_rejected_rows_for_run(
    db_path: str,
    import_batch_id: str,
    limit: int | None = None,
) -> list[RejectedRow]:
    if not isinstance(import_batch_id, str) or not import_batch_id.strip():
        raise ValueError("import_batch_id is required")

    # The current schema can only support execution-order retrieval for rejected
    # rows. It does not contain the source-order audit fields needed to expose a
    # full deterministic source-order view here.
    query = """
    SELECT
        id,
        import_batch_id,
        ticker,
        file_path,
        raw_row_json,
        issues_json,
        created_at
    FROM rejected_rows
    WHERE import_batch_id = ?
    ORDER BY created_at ASC, id ASC
    """
    parameters: list[object] = [import_batch_id]

    if limit is not None:
        query += " LIMIT ?"
        parameters.append(limit)

    with get_connection(db_path) as conn:
        rows = conn.execute(query, parameters).fetchall()

    return [_row_to_rejected_row(row) for row in rows]


def _row_to_rejected_row(row: object) -> RejectedRow:
    return RejectedRow(
        id=row["id"],
        import_batch_id=row["import_batch_id"],
        ticker=row["ticker"],
        file_path=row["file_path"],
        raw_row_json=row["raw_row_json"],
        issues_json=row["issues_json"],
        created_at=row["created_at"],
    )


__all__ = ["list_rejected_rows_for_run"]
