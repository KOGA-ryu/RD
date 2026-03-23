from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.dataset_builder.ids import build_split_config_id
from app.market_data.ids import sha256_json


@dataclass(frozen=True)
class SplitConfig:
    version: str = "v1"

    @property
    def split_config_id(self) -> str:
        return build_split_config_id(self.payload)

    @property
    def content_hash(self) -> str:
        return sha256_json(self.payload)

    @property
    def payload(self) -> dict[str, Any]:
        return {
            "split_config_version": self.version,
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


def get_default_split_config() -> SplitConfig:
    return SplitConfig()


def get_split_config(split_config_id: str) -> SplitConfig:
    default_config = get_default_split_config()
    if split_config_id != default_config.split_config_id:
        raise KeyError(f"unknown split_config_id: {split_config_id}")
    return default_config


__all__ = [
    "SplitConfig",
    "get_default_split_config",
    "get_split_config",
]
