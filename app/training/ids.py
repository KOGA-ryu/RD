from __future__ import annotations

from uuid import uuid4

from app.market_data.ids import sha256_json


def build_training_spec_id(training_spec_payload: dict[str, object]) -> str:
    return f"tspec_{sha256_json(training_spec_payload)}"


def build_training_run_id() -> str:
    return f"trun_{uuid4().hex}"


def build_model_artifact_id(
    *,
    training_run_id: str,
    fold_id: str,
    model_role: str,
    artifact_hash: str,
) -> str:
    return f"mart_{sha256_json({'training_run_id': training_run_id, 'fold_id': fold_id, 'model_role': model_role, 'artifact_hash': artifact_hash})}"


def _validate_prefixed_id(typed_id: str, prefix: str, field_name: str) -> None:
    if not isinstance(typed_id, str) or not typed_id.startswith(prefix):
        raise ValueError(f"{field_name} is required")


__all__ = [
    "build_model_artifact_id",
    "build_training_run_id",
    "build_training_spec_id",
]
