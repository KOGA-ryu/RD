from __future__ import annotations

from app.db.connection import get_connection
from app.feature_store.artifact_models import FeatureRow


def get_feature_row(
    db_path: str,
    feature_set_id: str,
    ticker: str,
    timeframe: str,
    as_of_ts: str,
) -> FeatureRow | None:
    _validate_feature_set_id(feature_set_id)
    _validate_ticker(ticker)
    _validate_timeframe(timeframe)
    _validate_ts(as_of_ts, name="as_of_ts")

    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                feature_set_id,
                ticker,
                timeframe,
                as_of_ts,
                feature_window_start_ts,
                feature_window_end_ts,
                feature_spec_id,
                feature_spec_version,
                close_lag_1,
                close_lag_5,
                return_1,
                return_5,
                rolling_mean_5,
                rolling_std_5
            FROM feature_rows
            WHERE feature_set_id = ? AND ticker = ? AND timeframe = ? AND as_of_ts = ?
            """,
            (feature_set_id, ticker.upper(), timeframe, as_of_ts),
        ).fetchone()

    return None if row is None else _row_to_feature_row(row)


def get_feature_rows(
    db_path: str,
    feature_set_id: str,
    ticker: str,
    timeframe: str,
    start_ts: str | None,
    end_ts: str | None,
    limit: int | None = None,
) -> list[FeatureRow]:
    _validate_feature_set_id(feature_set_id)
    _validate_ticker(ticker)
    _validate_timeframe(timeframe)
    if start_ts is not None:
        _validate_ts(start_ts, name="start_ts")
    if end_ts is not None:
        _validate_ts(end_ts, name="end_ts")
    _validate_limit(limit)

    query = """
    SELECT
        feature_set_id,
        ticker,
        timeframe,
        as_of_ts,
        feature_window_start_ts,
        feature_window_end_ts,
        feature_spec_id,
        feature_spec_version,
        close_lag_1,
        close_lag_5,
        return_1,
        return_5,
        rolling_mean_5,
        rolling_std_5
    FROM feature_rows
    WHERE feature_set_id = ? AND ticker = ? AND timeframe = ?
    """
    parameters: list[object] = [feature_set_id, ticker.upper(), timeframe]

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

    return [_row_to_feature_row(row) for row in rows]


def _row_to_feature_row(row: object) -> FeatureRow:
    return FeatureRow(
        feature_set_id=row["feature_set_id"],
        ticker=row["ticker"],
        timeframe=row["timeframe"],
        as_of_ts=row["as_of_ts"],
        feature_window_start_ts=row["feature_window_start_ts"],
        feature_window_end_ts=row["feature_window_end_ts"],
        feature_spec_id=row["feature_spec_id"],
        feature_spec_version=row["feature_spec_version"],
        close_lag_1=row["close_lag_1"],
        close_lag_5=row["close_lag_5"],
        return_1=row["return_1"],
        return_5=row["return_5"],
        rolling_mean_5=row["rolling_mean_5"],
        rolling_std_5=row["rolling_std_5"],
    )


def _validate_feature_set_id(feature_set_id: str) -> None:
    if not isinstance(feature_set_id, str) or not feature_set_id.startswith("fset_"):
        raise ValueError("feature_set_id is required")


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
    "get_feature_row",
    "get_feature_rows",
]
