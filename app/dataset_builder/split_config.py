from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.dataset_builder.ids import build_split_config_id
from app.hash_utils import sha256_json


DEFAULT_SPLIT_CONFIG_PAYLOAD = {
    "split_config_version": "v1",
    "split_strategy": "single_holdout",
    "time_axis_field": "as_of_ts",
    "boundary_convention": "half_open",
    "fold_definition_mode": "explicit_windows",
    "fold_definition_payload": {
        "folds": [
            {
                "fold_id": "fold_000",
                "splits": {
                    "train": [
                        {
                            "start_ts": "2024-01-06T00:00:00Z",
                            "end_ts": "2024-01-07T00:00:00Z",
                        }
                    ],
                    "test": [
                        {
                            "start_ts": "2024-01-07T00:00:00Z",
                            "end_ts": "2024-01-08T00:00:00Z",
                        }
                    ],
                },
            }
        ]
    },
    "allowed_split_names": ["train", "test"],
    "purge_policy": "none",
    "embargo_policy": "none",
    "insufficient_coverage_policy": "fail",
    "fold_naming_rule": "fold_000_only",
}


@dataclass(frozen=True)
class SplitConfig:
    payload_data: dict[str, Any]
    version: str = "v1"

    @property
    def split_config_id(self) -> str:
        return build_split_config_id(self.payload)

    @property
    def content_hash(self) -> str:
        return sha256_json(self.payload)

    @property
    def payload(self) -> dict[str, Any]:
        return self.payload_data


def split_config_from_payload(payload: dict[str, Any], *, version: str = "v1") -> SplitConfig:
    return SplitConfig(payload_data=payload, version=version)


def get_default_split_config() -> SplitConfig:
    return split_config_from_payload(dict(DEFAULT_SPLIT_CONFIG_PAYLOAD))


def get_split_config(split_config_id: str) -> SplitConfig:
    default_config = get_default_split_config()
    if split_config_id != default_config.split_config_id:
        raise KeyError(f"unknown split_config_id: {split_config_id}")
    return default_config


def build_rolling_walk_forward_split_config(
    *,
    fold_windows: list[dict[str, Any]],
    time_axis_field: str = "as_of_ts",
) -> SplitConfig:
    payload = {
        "split_config_version": "v1",
        "split_strategy": "rolling_walk_forward",
        "time_axis_field": time_axis_field,
        "boundary_convention": "half_open",
        "fold_definition_mode": "explicit_windows",
        "fold_definition_payload": {
            "folds": fold_windows,
        },
        "allowed_split_names": ["train", "test"],
        "purge_policy": "none",
        "embargo_policy": "none",
        "insufficient_coverage_policy": "truncate_deterministically",
        "fold_naming_rule": "zero_padded_chronological",
        # ML walk-forward requires label completion inside the split end boundary.
        "label_window_boundary_policy": "require_label_window_end_before_split_end",
    }
    return split_config_from_payload(payload)


__all__ = [
    "DEFAULT_SPLIT_CONFIG_PAYLOAD",
    "SplitConfig",
    "build_rolling_walk_forward_split_config",
    "get_default_split_config",
    "get_split_config",
    "split_config_from_payload",
]
