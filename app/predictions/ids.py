from __future__ import annotations

from uuid import uuid4

from app.market_data.ids import sha256_json


def build_prediction_spec_id(prediction_spec_payload: dict[str, object]) -> str:
    return f"pspec_{sha256_json(prediction_spec_payload)}"


def build_prediction_run_id() -> str:
    return f"prun_{uuid4().hex}"


def build_prediction_artifact_id(*, prediction_run_id: str, content_hash: str) -> str:
    return f"part_{sha256_json({'prediction_run_id': prediction_run_id, 'content_hash': content_hash})}"


def _validate_prefixed_id(typed_id: str, prefix: str, field_name: str) -> None:
    if not isinstance(typed_id, str) or not typed_id.startswith(prefix):
        raise ValueError(f"{field_name} is required")


__all__ = [
    "build_prediction_artifact_id",
    "build_prediction_run_id",
    "build_prediction_spec_id",
]

