from __future__ import annotations

from app.market_data.ids import sha256_json


def build_label_spec_id(label_spec_payload: dict[str, object]) -> str:
    return f"lspec_{sha256_json(label_spec_payload)}"


def build_label_set_id(content_hash: str) -> str:
    return f"lset_{content_hash}"


def label_set_content_hash_from_id(label_set_id: str) -> str:
    if not isinstance(label_set_id, str) or not label_set_id.startswith("lset_"):
        raise ValueError("expected typed id with prefix lset_")
    payload = label_set_id[len("lset_") :]
    if not payload:
        raise ValueError("expected typed id with prefix lset_")
    return payload


__all__ = [
    "build_label_set_id",
    "build_label_spec_id",
    "label_set_content_hash_from_id",
]
