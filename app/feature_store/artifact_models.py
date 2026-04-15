from __future__ import annotations

from dataclasses import dataclass

from app.feature_store.feature_spec import FeatureSpec


@dataclass(frozen=True)
class FeatureRow:
    feature_set_id: str
    ticker: str
    timeframe: str
    as_of_ts: str
    feature_window_start_ts: str
    feature_window_end_ts: str
    feature_spec_id: str
    feature_spec_version: str
    close_lag_1: float
    close_lag_5: float
    return_1: float
    return_5: float
    rolling_mean_5: float
    rolling_std_5: float


@dataclass(frozen=True)
class FeatureSetSummary:
    feature_set_id: str
    feature_spec_id: str
    feature_spec: FeatureSpec
    market_data_parent_id: str
    canonical_bar_set_id: str | None
    timeframe: str
    feature_column_list: tuple[str, ...]
    source_observation_count: int
    emitted_row_count: int
    excluded_row_count_total: int
    excluded_row_count_by_reason: dict[str, int]
    null_count_by_feature: dict[str, int]
    content_hash: str


@dataclass(frozen=True)
class FeatureSetVerification:
    feature_set_id: str
    ok: bool
    issues: tuple[str, ...]


@dataclass(frozen=True)
class FeatureSetVerificationBatch:
    feature_set_count_checked: int
    ok: bool
    verifications: tuple[FeatureSetVerification, ...]


__all__ = [
    "FeatureRow",
    "FeatureSetSummary",
    "FeatureSetVerification",
    "FeatureSetVerificationBatch",
]
