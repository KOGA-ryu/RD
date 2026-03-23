from __future__ import annotations

from app.market_data.ids import sha256_json


def build_dataset_spec_id(dataset_spec_payload: dict[str, object]) -> str:
    return f"dspec_{sha256_json(dataset_spec_payload)}"


def build_split_config_id(split_config_payload: dict[str, object]) -> str:
    return f"splitcfg_{sha256_json(split_config_payload)}"


def build_dataset_build_id(content_hash: str) -> str:
    return f"dbld_{content_hash}"


def dataset_build_content_hash_from_id(dataset_build_id: str) -> str:
    if not isinstance(dataset_build_id, str) or not dataset_build_id.startswith("dbld_"):
        raise ValueError("expected typed id with prefix dbld_")
    payload = dataset_build_id[len("dbld_") :]
    if not payload:
        raise ValueError("expected typed id with prefix dbld_")
    return payload


def build_observation_id(
    *,
    dataset_build_id: str,
    ticker: str,
    timeframe: str,
    as_of_ts: str,
) -> str:
    payload = {
        "dataset_build_id": dataset_build_id,
        "ticker": ticker,
        "timeframe": timeframe,
        "as_of_ts": as_of_ts,
    }
    return f"obs_{sha256_json(payload)}"


__all__ = [
    "build_dataset_build_id",
    "build_dataset_spec_id",
    "build_observation_id",
    "build_split_config_id",
    "dataset_build_content_hash_from_id",
]
