from __future__ import annotations

from app.market_data.ids import sha256_json


def build_feature_spec_id(feature_spec_payload: dict[str, object]) -> str:
    return f"fspec_{sha256_json(feature_spec_payload)}"


def build_feature_set_id(content_hash: str) -> str:
    return f"fset_{content_hash}"


def feature_set_content_hash_from_id(feature_set_id: str) -> str:
    if not isinstance(feature_set_id, str) or not feature_set_id.startswith("fset_"):
        raise ValueError("expected typed id with prefix fset_")
    payload = feature_set_id[len("fset_") :]
    if not payload:
        raise ValueError("expected typed id with prefix fset_")
    return payload


__all__ = [
    "build_feature_set_id",
    "build_feature_spec_id",
    "feature_set_content_hash_from_id",
]
