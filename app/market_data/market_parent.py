from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MarketHistorySliceSummary:
    market_history_slice_id: str
    canonical_bar_spec_id: str
    canonical_bar_set_ids: tuple[str, ...]
    content_hash: str
    emitted_row_count: int
    unique_trading_date_count: int
    duplicate_identical_count: int
    duplicate_conflict_count: int
    ts_timezone: str
    ts_convention: str
    price_basis: str
    timeframe: str


def market_data_parent_id_is_canonical_bar_set(market_data_parent_id: str) -> bool:
    return isinstance(market_data_parent_id, str) and market_data_parent_id.startswith("cbs_")


def market_data_parent_id_is_market_history_slice(market_data_parent_id: str) -> bool:
    return isinstance(market_data_parent_id, str) and market_data_parent_id.startswith("mhs_")


def classify_market_data_parent_id(market_data_parent_id: str) -> str:
    if market_data_parent_id_is_canonical_bar_set(market_data_parent_id):
        return "canonical_bar_set"
    if market_data_parent_id_is_market_history_slice(market_data_parent_id):
        return "market_history_slice"
    raise ValueError("market_data_parent_id must start with cbs_ or mhs_")


def market_data_parent_sort_key(row: dict[str, Any]) -> tuple[str, str, str]:
    return (str(row["ticker"]), str(row["timeframe"]), str(row["ts"]))


__all__ = [
    "MarketHistorySliceSummary",
    "classify_market_data_parent_id",
    "market_data_parent_id_is_canonical_bar_set",
    "market_data_parent_id_is_market_history_slice",
    "market_data_parent_sort_key",
]
