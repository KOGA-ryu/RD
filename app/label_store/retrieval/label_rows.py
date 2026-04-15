from __future__ import annotations

from app.db.connection import get_connection
from app.label_store.artifact_models import LabelRow


def get_label_row(
    db_path: str,
    label_set_id: str,
    ticker: str,
    timeframe: str,
    as_of_ts: str,
) -> LabelRow | None:
    _validate_label_set_id(label_set_id)
    _validate_ticker(ticker)
    _validate_timeframe(timeframe)
    _validate_ts(as_of_ts, name="as_of_ts")

    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                label_set_id,
                ticker,
                timeframe,
                as_of_ts,
                label_window_start_ts,
                label_window_end_ts,
                label_spec_id,
                label_spec_version,
                forward_return_5,
                forward_return_20,
                action_hold_monthly_return
            FROM label_rows
            WHERE label_set_id = ? AND ticker = ? AND timeframe = ? AND as_of_ts = ?
            """,
            (label_set_id, ticker.upper(), timeframe, as_of_ts),
        ).fetchone()

    return None if row is None else _row_to_label_row(row)


def get_label_rows(
    db_path: str,
    label_set_id: str,
    ticker: str,
    timeframe: str,
    start_ts: str | None,
    end_ts: str | None,
    limit: int | None = None,
) -> list[LabelRow]:
    _validate_label_set_id(label_set_id)
    _validate_ticker(ticker)
    _validate_timeframe(timeframe)
    if start_ts is not None:
        _validate_ts(start_ts, name="start_ts")
    if end_ts is not None:
        _validate_ts(end_ts, name="end_ts")
    _validate_limit(limit)

    query = """
    SELECT
        label_set_id,
        ticker,
        timeframe,
        as_of_ts,
        label_window_start_ts,
        label_window_end_ts,
        label_spec_id,
        label_spec_version,
        forward_return_5,
        forward_return_20,
        action_hold_monthly_return
    FROM label_rows
    WHERE label_set_id = ? AND ticker = ? AND timeframe = ?
    """
    parameters: list[object] = [label_set_id, ticker.upper(), timeframe]

    if start_ts is not None:
        query += " AND as_of_ts >= ?"
        parameters.append(start_ts)
    if end_ts is not None:
        query += " AND as_of_ts <= ?"
        parameters.append(end_ts)

    query += " ORDER BY as_of_ts ASC"

    if limit is not None:
        query += " LIMIT ?"
        parameters.append(limit)

    with get_connection(db_path) as conn:
        rows = conn.execute(query, parameters).fetchall()

    return [_row_to_label_row(row) for row in rows]


def _row_to_label_row(row: object) -> LabelRow:
    return LabelRow(
        label_set_id=row["label_set_id"],
        ticker=row["ticker"],
        timeframe=row["timeframe"],
        as_of_ts=row["as_of_ts"],
        label_window_start_ts=row["label_window_start_ts"],
        label_window_end_ts=row["label_window_end_ts"],
        label_spec_id=row["label_spec_id"],
        label_spec_version=row["label_spec_version"],
        forward_return_5=row["forward_return_5"],
        forward_return_20=row["forward_return_20"],
        action_hold_monthly_return=row["action_hold_monthly_return"],
    )


def _validate_label_set_id(label_set_id: str) -> None:
    if not isinstance(label_set_id, str) or not label_set_id.startswith("lset_"):
        raise ValueError("label_set_id is required")


def _validate_ticker(ticker: str) -> None:
    if not isinstance(ticker, str) or not ticker.strip():
        raise ValueError("ticker is required")


def _validate_timeframe(timeframe: str) -> None:
    if not isinstance(timeframe, str) or not timeframe.strip():
        raise ValueError("timeframe is required")


def _validate_ts(value: str, *, name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} is required")


def _validate_limit(limit: int | None) -> None:
    if limit is not None and limit <= 0:
        raise ValueError("limit must be > 0")


__all__ = [
    "get_label_row",
    "get_label_rows",
]
