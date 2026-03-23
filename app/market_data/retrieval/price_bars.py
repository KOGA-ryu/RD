from __future__ import annotations

from app.db.connection import get_connection
from app.models.price_bar import PriceBar


def get_price_bars(
    db_path: str,
    ticker: str | None,
    timeframe: str,
    start_ts: str | None,
    end_ts: str | None,
    limit: int | None = None,
) -> list[PriceBar]:
    _validate_timeframe(timeframe)
    _validate_optional_ticker(ticker)
    _validate_limit(limit)

    query = """
    SELECT ticker, timeframe, ts, open, high, low, close, volume, source, import_batch_id
    FROM price_bars
    WHERE timeframe = ?
    """
    parameters: list[object] = [timeframe]

    if ticker is not None:
        query += " AND ticker = ?"
        parameters.append(ticker.upper())
    if start_ts is not None:
        query += " AND ts >= ?"
        parameters.append(start_ts)
    if end_ts is not None:
        query += " AND ts <= ?"
        parameters.append(end_ts)

    query += " ORDER BY ts ASC, ticker ASC"

    if limit is not None:
        query += " LIMIT ?"
        parameters.append(limit)

    with get_connection(db_path) as conn:
        rows = conn.execute(query, parameters).fetchall()

    return [_row_to_price_bar(row) for row in rows]


def get_price_bar(
    db_path: str,
    ticker: str,
    timeframe: str,
    ts: str,
) -> PriceBar | None:
    _validate_timeframe(timeframe)
    if not isinstance(ticker, str) or not ticker.strip():
        raise ValueError("ticker is required")
    if not isinstance(ts, str) or not ts.strip():
        raise ValueError("ts is required")

    query = """
    SELECT ticker, timeframe, ts, open, high, low, close, volume, source, import_batch_id
    FROM price_bars
    WHERE ticker = ? AND timeframe = ? AND ts = ?
    """

    with get_connection(db_path) as conn:
        row = conn.execute(query, (ticker.upper(), timeframe, ts)).fetchone()

    if row is None:
        return None
    return _row_to_price_bar(row)


def _validate_timeframe(timeframe: str) -> None:
    if not isinstance(timeframe, str) or not timeframe.strip():
        raise ValueError("timeframe is required")


def _validate_optional_ticker(ticker: str | None) -> None:
    if ticker is not None and (not isinstance(ticker, str) or not ticker.strip()):
        raise ValueError("ticker must be a non-empty string when provided")


def _validate_limit(limit: int | None) -> None:
    if limit is not None and limit <= 0:
        raise ValueError("limit must be > 0")


def _row_to_price_bar(row: object) -> PriceBar:
    return PriceBar(
        ticker=row["ticker"],
        timeframe=row["timeframe"],
        ts=row["ts"],
        open=row["open"],
        high=row["high"],
        low=row["low"],
        close=row["close"],
        volume=row["volume"],
        source=row["source"],
        import_batch_id=row["import_batch_id"],
    )


__all__ = ["get_price_bar", "get_price_bars"]
