from __future__ import annotations

import math

from app.models.candidate_row import CandidateRow
from app.models.price_bar import PriceBar


def normalize_rows(
    raw_rows: list[dict[str, str]],
    ticker: str,
    import_batch_id: str,
    timeframe: str = "1d",
    source: str = "massive_csv",
    adjustment_source_semantics: str = "none_raw",
) -> list[CandidateRow]:
    normalized_rows: list[CandidateRow] = []

    for raw_row in raw_rows:
        try:
            record = PriceBar(
                ticker=ticker.upper(),
                timeframe=timeframe,
                ts=_normalize_date(raw_row["date"]),
                open=float(raw_row["open"]),
                high=float(raw_row["high"]),
                low=float(raw_row["low"]),
                close=float(raw_row["close"]),
                volume=_normalize_volume(raw_row["volume"]),
                source=source,
                import_batch_id=import_batch_id,
                adj_close=_normalize_adj_close(raw_row.get("adj_close")),
                adjustment_source_semantics=adjustment_source_semantics,
            )
            normalized_rows.append(
                CandidateRow(
                    raw_row=raw_row,
                    record=record,
                    issues=[],
                )
            )
        except (KeyError, TypeError, ValueError) as error:
            normalized_rows.append(
                CandidateRow(
                    raw_row=raw_row,
                    record=None,
                    issues=[str(error)],
                )
            )

    return normalized_rows


def _normalize_date(raw_date: str) -> str:
    return f"{raw_date}T00:00:00Z"


def _normalize_volume(raw_volume: str) -> int | float:
    volume = float(raw_volume)
    if not math.isfinite(volume):
        raise ValueError("volume must be finite")
    if volume.is_integer():
        return int(volume)
    return volume


def _normalize_adj_close(raw_adj_close: str | None) -> float | None:
    if raw_adj_close is None or raw_adj_close == "":
        return None
    value = float(raw_adj_close)
    if not math.isfinite(value):
        raise ValueError("adj_close must be finite")
    return value


__all__ = ["normalize_rows"]
