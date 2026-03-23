from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.label_store.ids import build_label_spec_id
from app.market_data.ids import sha256_json


@dataclass(frozen=True)
class LabelSpec:
    timeframe: str = "1d"
    version: str = "v1"

    @property
    def label_spec_id(self) -> str:
        return build_label_spec_id(self.payload)

    @property
    def content_hash(self) -> str:
        return sha256_json(self.payload)

    @property
    def label_column_list(self) -> tuple[str, ...]:
        return ("forward_return_5",)

    @property
    def payload(self) -> dict[str, Any]:
        return {
            "label_spec_version": self.version,
            "source_artifact_type": "canonical_bar_set",
            "timeframe": self.timeframe,
            "required_canonical_bar_manifest_fields": {
                "symbol_namespace": "upper_ticker_v1",
                "ts_timezone": "UTC",
                "ts_convention": "bar_end",
                "price_basis": "raw",
            },
            "required_canonical_bar_columns": [
                "ticker",
                "timeframe",
                "ts",
                "close",
            ],
            "as_of_semantics": "row_anchor_ts",
            "anchor_convention": "current_bar_close_at_as_of_ts",
            "anchor_baseline_rule": "close_at_as_of_ts",
            "horizon_family": "observed_bar_count_forward",
            "horizon_parameters": {
                "future_bars": 5,
            },
            "resolution_policy": "fixed_horizon",
            "incomplete_horizon_policy": "exclude_row",
            "missing_input_policy": "fail_on_missing_required_inputs",
            "numeric_input_policy": {
                "close_must_be_strictly_positive": True,
                "non_finite_close_is_error": True,
            },
            "label_columns": [
                {
                    "name": "forward_return_5",
                    "kind": "simple_forward_return",
                    "future_bars": 5,
                }
            ],
            "ordering_rule": "ticker_asc_timeframe_asc_as_of_ts_asc",
        }


def get_default_label_spec() -> LabelSpec:
    return LabelSpec()


def get_label_spec(label_spec_id: str) -> LabelSpec:
    default_spec = get_default_label_spec()
    if label_spec_id != default_spec.label_spec_id:
        raise KeyError(f"unknown label_spec_id: {label_spec_id}")
    return default_spec


__all__ = [
    "LabelSpec",
    "get_default_label_spec",
    "get_label_spec",
]
