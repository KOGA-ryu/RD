from __future__ import annotations

from dataclasses import dataclass

from app.label_store.label_spec import LabelSpec


@dataclass(frozen=True)
class LabelRow:
    label_set_id: str
    ticker: str
    timeframe: str
    as_of_ts: str
    label_window_start_ts: str
    label_window_end_ts: str
    label_spec_id: str
    label_spec_version: str
    forward_return_5: float | None
    forward_return_20: float | None
    action_hold_monthly_return: float | None


@dataclass(frozen=True)
class LabelSetSummary:
    label_set_id: str
    label_spec_id: str
    label_spec: LabelSpec
    market_data_parent_id: str
    canonical_bar_set_id: str | None
    timeframe: str
    label_column_list: tuple[str, ...]
    source_observation_count: int
    emitted_row_count: int
    excluded_row_count_total: int
    excluded_row_count_by_reason: dict[str, int]
    null_count_by_label: dict[str, int]
    content_hash: str


@dataclass(frozen=True)
class LabelSetVerification:
    label_set_id: str
    ok: bool
    issues: tuple[str, ...]


@dataclass(frozen=True)
class LabelSetVerificationBatch:
    label_set_count_checked: int
    ok: bool
    verifications: tuple[LabelSetVerification, ...]


__all__ = [
    "LabelRow",
    "LabelSetSummary",
    "LabelSetVerification",
    "LabelSetVerificationBatch",
]
