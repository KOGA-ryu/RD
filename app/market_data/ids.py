from __future__ import annotations

import hashlib
import json


def build_canonical_bar_spec_id(canonical_bar_spec: dict[str, str]) -> str:
    return _typed_id("cbspec_", sha256_json(canonical_bar_spec))


def build_raw_market_data_batch_id(content_hash: str) -> str:
    return _typed_id("rmb_", content_hash)


def build_canonical_bar_set_id(content_hash: str) -> str:
    return _typed_id("cbs_", content_hash)


def build_market_history_slice_id(content_hash: str) -> str:
    return _typed_id("mhs_", content_hash)


def build_import_run_id(import_batch_id: str) -> str:
    return _typed_id("irun_", _sha256_text(import_batch_id))


def build_rejected_raw_row_log_id(
    *,
    import_batch_id: str,
    content_hash: str,
) -> str:
    return _typed_id(
        "rrl_",
        _sha256_json(
            {
                "import_batch_id": import_batch_id,
                "content_hash": content_hash,
            }
        ),
    )


def raw_market_data_batch_content_hash_from_id(raw_market_data_batch_id: str) -> str:
    return _content_hash_from_prefixed_id(raw_market_data_batch_id, "rmb_")


def canonical_bar_set_content_hash_from_id(canonical_bar_set_id: str) -> str:
    return _content_hash_from_prefixed_id(canonical_bar_set_id, "cbs_")


def market_history_slice_content_hash_from_id(market_history_slice_id: str) -> str:
    return _content_hash_from_prefixed_id(market_history_slice_id, "mhs_")


def _typed_id(prefix: str, payload_hash: str) -> str:
    return f"{prefix}{payload_hash}"


def _content_hash_from_prefixed_id(typed_id: str, prefix: str) -> str:
    if not isinstance(typed_id, str) or not typed_id.startswith(prefix):
        raise ValueError(f"expected typed id with prefix {prefix}")
    payload = typed_id[len(prefix):]
    if not payload:
        raise ValueError(f"expected typed id with prefix {prefix}")
    return payload


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _sha256_json(payload: dict[str, object]) -> str:
    return sha256_json(payload)


def sha256_json(payload: dict[str, object]) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()


__all__ = [
    "build_canonical_bar_set_id",
    "build_canonical_bar_spec_id",
    "build_import_run_id",
    "build_market_history_slice_id",
    "build_raw_market_data_batch_id",
    "build_rejected_raw_row_log_id",
    "canonical_bar_set_content_hash_from_id",
    "market_history_slice_content_hash_from_id",
    "raw_market_data_batch_content_hash_from_id",
    "sha256_json",
]
