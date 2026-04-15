from __future__ import annotations

from dataclasses import dataclass

from app.dataset_builder.dataset_spec import DatasetSpec
from app.dataset_builder.split_config import SplitConfig


@dataclass(frozen=True)
class DatasetRow:
    dataset_build_id: str
    observation_id: str
    ticker: str
    timeframe: str
    as_of_ts: str
    label_window_start_ts: str
    label_window_end_ts: str
    f__close_lag_1: float
    f__close_lag_5: float
    f__return_1: float
    f__return_5: float
    f__rolling_mean_5: float
    f__rolling_std_5: float
    y__forward_return_5: float | None
    y__forward_return_20: float | None
    y__action_hold_monthly_return: float | None


@dataclass(frozen=True)
class DatasetFoldMembership:
    dataset_build_id: str
    observation_id: str
    fold_id: str
    split_name: str
    ticker: str
    timeframe: str
    as_of_ts: str


@dataclass(frozen=True)
class DatasetBuildSummary:
    dataset_build_id: str
    dataset_spec_id: str
    dataset_spec: DatasetSpec
    split_config_id: str
    split_config: SplitConfig
    feature_set_id: str
    label_set_id: str
    market_data_parent_id: str
    canonical_bar_set_id: str | None
    timeframe: str
    feature_column_list: tuple[str, ...]
    label_column_list: tuple[str, ...]
    row_count_total: int
    membership_count_total: int
    excluded_row_count_total: int
    excluded_row_count_by_reason: dict[str, int]
    excluded_membership_count_total: int
    excluded_membership_count_by_reason: dict[str, int]
    membership_count_by_fold_and_split: dict[str, dict[str, int]]
    content_hash: str


@dataclass(frozen=True)
class DatasetBuildVerification:
    dataset_build_id: str
    ok: bool
    issues: tuple[str, ...]


__all__ = [
    "DatasetBuildSummary",
    "DatasetBuildVerification",
    "DatasetFoldMembership",
    "DatasetRow",
]
