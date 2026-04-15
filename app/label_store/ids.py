from __future__ import annotations

import hashlib
import json


def build_label_spec_id(label_spec_payload: dict[str, object]) -> str:
    return f"lspec_{_sha256_json(label_spec_payload)}"


def build_label_set_id(content_hash: str) -> str:
    return f"lset_{content_hash}"


def label_set_content_hash_from_id(label_set_id: str) -> str:
    if not isinstance(label_set_id, str) or not label_set_id.startswith("lset_"):
        raise ValueError("expected typed id with prefix lset_")
    payload = label_set_id[len("lset_") :]
    if not payload:
        raise ValueError("expected typed id with prefix lset_")
    return payload


def _sha256_json(payload: dict[str, object]) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()


__all__ = [
    "build_label_set_id",
    "build_label_spec_id",
    "label_set_content_hash_from_id",
]
