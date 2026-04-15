from __future__ import annotations

import hashlib
import json
import shutil
import uuid
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.artifact_paths import get_artifact_root as get_shared_artifact_root
from app.market_data.artifact_models import (
    CanonicalBarSetSummary,
    ImportRunArtifactSummary,
    RawMarketDataBatchSummary,
    RawMarketDataSourceObject,
    RejectedRawRowLogEntry,
    RejectedRawRowLogSummary,
)
from app.market_data.market_parent import (
    MarketHistorySliceSummary,
    classify_market_data_parent_id,
    market_data_parent_sort_key,
)
from app.market_data.canonical_bar_spec import CanonicalBarSpec, canonical_bar_spec_from_payload
from app.market_data.ids import (
    build_canonical_bar_set_id,
    build_import_run_id,
    build_market_history_slice_id,
    build_raw_market_data_batch_id,
    build_rejected_raw_row_log_id,
    canonical_bar_set_content_hash_from_id,
    market_history_slice_content_hash_from_id,
    raw_market_data_batch_content_hash_from_id,
    sha256_json,
)
from app.models.price_bar import PriceBar


def get_artifact_root(db_path: str) -> Path:
    return _artifact_root(db_path)


def get_market_data_artifact_root(db_path: str) -> Path:
    return _artifact_root(db_path)


def get_raw_market_data_batch_manifest(
    db_path: str,
    content_hash: str,
) -> dict[str, Any]:
    return _read_json(_artifact_root(db_path) / "raw_market_data_batches" / content_hash / "manifest.json")


def get_raw_market_data_batch_manifest_by_id(
    db_path: str,
    raw_market_data_batch_id: str,
) -> dict[str, Any]:
    return get_raw_market_data_batch_manifest(
        db_path,
        raw_market_data_batch_content_hash_from_id(raw_market_data_batch_id),
    )


def get_raw_market_data_batch_summary(
    db_path: str,
    content_hash: str,
) -> RawMarketDataBatchSummary:
    manifest = get_raw_market_data_batch_manifest(db_path, content_hash)
    return RawMarketDataBatchSummary(
        raw_market_data_batch_id=manifest["raw_market_data_batch_id"],
        content_hash=manifest["content_hash"],
        source_object_count=manifest["source_object_count"],
        byte_count_total=manifest["byte_count_total"],
        source_provider_family=manifest["source_provider_family"],
    )


def get_raw_market_data_batch_summary_by_id(
    db_path: str,
    raw_market_data_batch_id: str,
) -> RawMarketDataBatchSummary:
    return get_raw_market_data_batch_summary(
        db_path,
        raw_market_data_batch_content_hash_from_id(raw_market_data_batch_id),
    )


def list_raw_market_data_source_objects(
    db_path: str,
    content_hash: str,
) -> list[RawMarketDataSourceObject]:
    manifest = get_raw_market_data_batch_manifest(db_path, content_hash)
    source_objects_dir = _artifact_root(db_path) / "raw_market_data_batches" / content_hash / "source_objects"
    source_objects: list[RawMarketDataSourceObject] = []

    for descriptor in manifest["source_object_descriptor_list"]:
        source_object_path = source_objects_dir / f"{descriptor['source_object_index']:04d}_{descriptor['source_object_name']}"
        source_objects.append(
            RawMarketDataSourceObject(
                source_object_index=descriptor["source_object_index"],
                source_object_name=descriptor["source_object_name"],
                source_object_path=str(source_object_path),
                content_hash=descriptor["content_hash"],
                byte_count=descriptor["byte_count"],
            )
        )

    return source_objects


def get_raw_market_data_source_object_bytes(
    db_path: str,
    content_hash: str,
    source_object_index: int,
) -> bytes:
    source_objects = list_raw_market_data_source_objects(db_path, content_hash)
    for source_object in source_objects:
        if source_object.source_object_index == source_object_index:
            return Path(source_object.source_object_path).read_bytes()
    raise KeyError(f"source_object_index not found: {source_object_index}")


def get_canonical_bar_set_manifest(
    db_path: str,
    content_hash: str,
) -> dict[str, Any]:
    return _read_json(_artifact_root(db_path) / "canonical_bar_sets" / content_hash / "manifest.json")


def get_canonical_bar_set_manifest_by_id(
    db_path: str,
    canonical_bar_set_id: str,
) -> dict[str, Any]:
    return get_canonical_bar_set_manifest(
        db_path,
        canonical_bar_set_content_hash_from_id(canonical_bar_set_id),
    )


def get_canonical_bar_set_summary(
    db_path: str,
    content_hash: str,
) -> CanonicalBarSetSummary:
    manifest = get_canonical_bar_set_manifest(db_path, content_hash)
    return CanonicalBarSetSummary(
        canonical_bar_set_id=manifest["canonical_bar_set_id"],
        raw_market_data_batch_id=manifest["raw_market_data_batch_id"],
        canonical_bar_spec_id=manifest["canonical_bar_spec_id"],
        canonical_bar_spec=canonical_bar_spec_from_payload(
            manifest["canonical_bar_spec"],
            version=manifest["canonical_bar_spec_version"],
        ),
        content_hash=manifest["content_hash"],
        emitted_row_count=manifest["emitted_row_count"],
        source_observation_count=manifest["source_observation_count"],
        rejected_row_count_total=manifest["rejected_row_count_total"],
        duplicate_identical_count=manifest["duplicate_identical_count"],
        duplicate_conflict_count=manifest["duplicate_conflict_count"],
        ts_timezone=manifest["ts_timezone"],
        ts_convention=manifest["ts_convention"],
        price_basis=manifest["price_basis"],
        adjustment_input_field=manifest.get("adjustment_input_field", "none"),
        adjustment_source_semantics=manifest.get("adjustment_source_semantics", "none_raw"),
        volume_adjustment_rule=manifest.get("volume_adjustment_rule", "none"),
    )


def get_canonical_bar_set_summary_by_id(
    db_path: str,
    canonical_bar_set_id: str,
) -> CanonicalBarSetSummary:
    return get_canonical_bar_set_summary(
        db_path,
        canonical_bar_set_content_hash_from_id(canonical_bar_set_id),
    )


def list_canonical_bar_set_rows(
    db_path: str,
    content_hash: str,
) -> list[dict[str, Any]]:
    rows_path = _artifact_root(db_path) / "canonical_bar_sets" / content_hash / "rows.jsonl"
    return _read_jsonl(rows_path)


def get_market_history_slice_manifest(
    db_path: str,
    content_hash: str,
) -> dict[str, Any]:
    return _read_json(_artifact_root(db_path) / "market_history_slices" / content_hash / "manifest.json")


def get_market_history_slice_manifest_by_id(
    db_path: str,
    market_history_slice_id: str,
) -> dict[str, Any]:
    return get_market_history_slice_manifest(
        db_path,
        market_history_slice_content_hash_from_id(market_history_slice_id),
    )


def get_market_history_slice_summary(
    db_path: str,
    content_hash: str,
) -> MarketHistorySliceSummary:
    manifest = get_market_history_slice_manifest(db_path, content_hash)
    return MarketHistorySliceSummary(
        market_history_slice_id=manifest["market_history_slice_id"],
        canonical_bar_spec_id=manifest["canonical_bar_spec_id"],
        canonical_bar_set_ids=tuple(manifest["canonical_bar_set_ids"]),
        content_hash=manifest["content_hash"],
        emitted_row_count=manifest["emitted_row_count"],
        unique_trading_date_count=manifest["unique_trading_date_count"],
        duplicate_identical_count=manifest["duplicate_identical_count"],
        duplicate_conflict_count=manifest["duplicate_conflict_count"],
        ts_timezone=manifest["ts_timezone"],
        ts_convention=manifest["ts_convention"],
        price_basis=manifest["price_basis"],
        timeframe=manifest["timeframe"],
    )


def get_market_history_slice_summary_by_id(
    db_path: str,
    market_history_slice_id: str,
) -> MarketHistorySliceSummary:
    return get_market_history_slice_summary(
        db_path,
        market_history_slice_content_hash_from_id(market_history_slice_id),
    )


def list_market_history_slice_rows(
    db_path: str,
    content_hash: str,
) -> list[dict[str, Any]]:
    rows_path = _artifact_root(db_path) / "market_history_slices" / content_hash / "rows.jsonl"
    return _read_jsonl(rows_path)


def get_market_data_parent_manifest_by_id(
    db_path: str,
    market_data_parent_id: str,
) -> dict[str, Any]:
    parent_class = classify_market_data_parent_id(market_data_parent_id)
    if parent_class == "canonical_bar_set":
        return get_canonical_bar_set_manifest_by_id(db_path, market_data_parent_id)
    return get_market_history_slice_manifest_by_id(db_path, market_data_parent_id)


def list_market_data_parent_rows_by_id(
    db_path: str,
    market_data_parent_id: str,
) -> list[dict[str, Any]]:
    parent_class = classify_market_data_parent_id(market_data_parent_id)
    if parent_class == "canonical_bar_set":
        return list_canonical_bar_set_rows(
            db_path,
            canonical_bar_set_content_hash_from_id(market_data_parent_id),
        )
    return list_market_history_slice_rows(
        db_path,
        market_history_slice_content_hash_from_id(market_data_parent_id),
    )


def get_import_run_manifest(
    db_path: str,
    import_batch_id: str,
) -> dict[str, Any]:
    return _read_json(_artifact_root(db_path) / "import_runs" / import_batch_id / "manifest.json")


def get_import_run_summary(
    db_path: str,
    import_batch_id: str,
) -> ImportRunArtifactSummary:
    manifest = get_import_run_manifest(db_path, import_batch_id)
    return ImportRunArtifactSummary(
        import_run_id=manifest["import_run_id"],
        raw_market_data_batch_id=manifest["raw_market_data_batch_id"],
        canonical_bar_spec_id=manifest["canonical_bar_spec_id"],
        canonical_bar_spec=canonical_bar_spec_from_payload(
            manifest["canonical_bar_spec"],
            version=manifest["canonical_bar_spec_version"],
        ),
        import_batch_id=manifest["import_batch_id"],
        status=manifest["status"],
        source_object_count_total=manifest["source_object_count_total"],
        source_object_count_processed=manifest["source_object_count_processed"],
        rows_parsed=manifest["rows_parsed"],
        rows_valid=manifest["rows_valid"],
        rows_invalid=manifest["rows_invalid"],
        rows_inserted=manifest["rows_inserted"],
        rows_duplicates_skipped=manifest["rows_duplicates_skipped"],
        rejected_row_count_total=manifest["rejected_row_count_total"],
        duplicate_identical_count=manifest["duplicate_identical_count"],
        duplicate_precedence_discard_count=manifest["duplicate_precedence_discard_count"],
        duplicate_conflict_count=manifest["duplicate_conflict_count"],
        canonical_bar_set_id=manifest["canonical_bar_set_id"],
        canonical_bar_set_content_hash=manifest["canonical_bar_set_content_hash"],
        rejected_raw_row_log_id=manifest["rejected_raw_row_log_id"],
        rejected_raw_row_log_content_hash=manifest["rejected_raw_row_log_content_hash"],
    )


def get_rejected_raw_row_log_manifest(
    db_path: str,
    import_batch_id: str,
) -> dict[str, Any]:
    return _read_json(_artifact_root(db_path) / "rejected_raw_row_logs" / import_batch_id / "manifest.json")


def get_rejected_raw_row_log_summary(
    db_path: str,
    import_batch_id: str,
) -> RejectedRawRowLogSummary:
    manifest = get_rejected_raw_row_log_manifest(db_path, import_batch_id)
    return RejectedRawRowLogSummary(
        rejected_raw_row_log_id=manifest["rejected_raw_row_log_id"],
        import_run_id=manifest["import_run_id"],
        raw_market_data_batch_id=manifest["raw_market_data_batch_id"],
        canonical_bar_spec_id=manifest["canonical_bar_spec_id"],
        canonical_bar_spec=canonical_bar_spec_from_payload(
            manifest["canonical_bar_spec"],
            version=manifest.get("canonical_bar_spec_version", "v1"),
        ),
        import_batch_id=manifest["import_batch_id"],
        parent_import_run_status=manifest["parent_import_run_status"],
        audit_completeness_status=manifest["audit_completeness_status"],
        entry_count_total=manifest["entry_count_total"],
        source_object_count_with_rejections=manifest["source_object_count_with_rejections"],
        content_hash=manifest["content_hash"],
    )


def list_rejected_raw_row_log_entries(
    db_path: str,
    import_batch_id: str,
) -> list[RejectedRawRowLogEntry]:
    entries_path = _artifact_root(db_path) / "rejected_raw_row_logs" / import_batch_id / "entries.jsonl"
    return [
        RejectedRawRowLogEntry(
            source_object_index=entry["source_object_index"],
            source_object_label=entry["source_object_label"],
            source_record_index=entry["source_record_index"],
            source_record_locator=entry["source_record_locator"],
            rejection_stage=entry["rejection_stage"],
            rejection_reason_primary=entry["rejection_reason_primary"],
            rejection_reason_list=tuple(entry["rejection_reason_list"]),
        )
        for entry in _read_jsonl(entries_path)
    ]


def filter_rejected_raw_row_log_entries(
    db_path: str,
    import_batch_id: str,
    *,
    source_object_index: int | None = None,
    rejection_stage: str | None = None,
    rejection_reason_primary: str | None = None,
) -> list[RejectedRawRowLogEntry]:
    entries = list_rejected_raw_row_log_entries(db_path, import_batch_id)

    if source_object_index is not None:
        entries = [
            entry
            for entry in entries
            if entry.source_object_index == source_object_index
        ]
    if rejection_stage is not None:
        entries = [
            entry
            for entry in entries
            if entry.rejection_stage == rejection_stage
        ]
    if rejection_reason_primary is not None:
        entries = [
            entry
            for entry in entries
            if entry.rejection_reason_primary == rejection_reason_primary
        ]

    return entries


def materialize_raw_market_data_batch(
    *,
    db_path: str,
    input_dir: str,
    source_provider: str,
    source_objects: tuple[str, ...],
) -> dict[str, Any]:
    artifact_root = _artifact_root(db_path)
    source_descriptors: list[dict[str, Any]] = []
    acquisition_reference_list: list[str] = []

    for source_object_index, source_object_path in enumerate(source_objects):
        source_path = Path(source_object_path)
        payload = source_path.read_bytes()
        acquisition_reference_list.append(str(source_path))
        source_descriptors.append(
            {
                "source_object_index": source_object_index,
                "source_object_name": source_path.name,
                "source_provider": source_provider,
                "content_hash": _sha256_bytes(payload),
                "byte_count": len(payload),
                "compression_descriptor": "none",
                "encoding_descriptor": "utf-8",
                "schema_variant_hint": "csv_dict_reader_v1",
                "timeframe_hint": "none",
                "symbol_namespace_hint": "none",
                "source_timezone_hint": "none",
            }
        )

    manifest = {
        "artifact_type": "raw_market_data_batch",
        "input_dir": input_dir,
        "source_provider_family": source_provider,
        "source_object_count": len(source_descriptors),
        "source_object_descriptor_list": source_descriptors,
        "byte_count_total": sum(descriptor["byte_count"] for descriptor in source_descriptors),
        "encoding_descriptor_set": sorted(
            {descriptor["encoding_descriptor"] for descriptor in source_descriptors}
        ),
        "compression_descriptor_set": sorted(
            {descriptor["compression_descriptor"] for descriptor in source_descriptors}
        ),
        "schema_variant_hint_set": sorted(
            {descriptor["schema_variant_hint"] for descriptor in source_descriptors}
        ),
        "timeframe_hint_set": sorted(
            {descriptor["timeframe_hint"] for descriptor in source_descriptors}
        ),
        "symbol_namespace_hint_set": sorted(
            {descriptor["symbol_namespace_hint"] for descriptor in source_descriptors}
        ),
        "source_timezone_hint_set": sorted(
            {descriptor["source_timezone_hint"] for descriptor in source_descriptors}
        ),
        "acquisition_reference_list": acquisition_reference_list,
        "row_count_hint_total": None,
        "created_at": _utc_now(),
    }
    manifest["content_hash"] = _sha256_json(
        {
            "artifact_type": manifest["artifact_type"],
            "source_provider_family": manifest["source_provider_family"],
            "source_object_descriptor_list": [
                {
                    key: value
                    for key, value in descriptor.items()
                    if key != "source_object_name"
                }
                for descriptor in source_descriptors
            ],
        }
    )
    manifest["raw_market_data_batch_id"] = build_raw_market_data_batch_id(manifest["content_hash"])

    artifact_dir = artifact_root / "raw_market_data_batches" / manifest["content_hash"]
    manifest_path = artifact_dir / "manifest.json"
    payload_dir = artifact_dir / "source_objects"

    if not manifest_path.exists():
        temp_artifact_dir = artifact_root / "raw_market_data_batches" / f".tmp-{uuid.uuid4().hex}"
        temp_payload_dir = temp_artifact_dir / "source_objects"
        temp_payload_dir.mkdir(parents=True, exist_ok=True)

        try:
            for descriptor, source_object_path in zip(source_descriptors, source_objects, strict=True):
                source_path = Path(source_object_path)
                destination = temp_payload_dir / f"{descriptor['source_object_index']:04d}_{source_path.name}"
                shutil.copy2(source_path, destination)
            _write_json(temp_artifact_dir / "manifest.json", manifest)
            temp_artifact_dir.replace(artifact_dir)
        except Exception:
            shutil.rmtree(temp_artifact_dir, ignore_errors=True)
            raise

    return {
        "manifest": manifest,
        "raw_market_data_batch_id": manifest["raw_market_data_batch_id"],
        "content_hash": manifest["content_hash"],
        "artifact_dir": str(artifact_dir),
        "manifest_path": str(manifest_path),
        "source_objects_path": str(payload_dir),
        "source_object_descriptor_list": source_descriptors,
    }


def materialize_canonical_bar_set(
    *,
    db_path: str,
    raw_market_data_batch_content_hash: str,
    canonical_bar_spec: CanonicalBarSpec,
    committed_valid_records: list[PriceBar],
    rejected_entries: list[dict[str, Any]],
    source_reference_list: list[str],
    source_observation_count: int,
    rejected_row_count_total: int,
) -> dict[str, Any]:
    deduped_rows = _dedupe_canonical_rows(committed_valid_records)
    row_payloads = [_price_bar_payload(row, canonical_bar_spec=canonical_bar_spec) for row in deduped_rows]
    adjusted_verification = _build_adjusted_verification_for_canonical_rows(
        deduped_rows=deduped_rows,
        row_payloads=row_payloads,
        canonical_bar_spec=canonical_bar_spec,
    )
    duplicate_identical_count = max(len(committed_valid_records) - len(deduped_rows), 0)
    rejected_row_count_by_reason = dict(
        sorted(Counter(entry["rejection_reason_primary"] for entry in rejected_entries).items())
    )

    manifest = {
        "artifact_type": "canonical_bar_set",
        "canonical_bar_spec_id": canonical_bar_spec.canonical_bar_spec_id,
        "canonical_bar_spec_version": canonical_bar_spec.version,
        "raw_market_data_batch_id": build_raw_market_data_batch_id(raw_market_data_batch_content_hash),
        "raw_market_data_batch_content_hash": raw_market_data_batch_content_hash,
        "canonical_bar_spec": canonical_bar_spec.payload,
        "canonical_bar_spec_content_hash": canonical_bar_spec.content_hash,
        "symbol_namespace": "upper_ticker_v1",
        "timeframe_list": sorted({row["timeframe"] for row in row_payloads}),
        "ts_timezone": "UTC",
        "ts_convention": "bar_end",
        "price_basis": canonical_bar_spec.canonical_price_basis,
        "adjustment_input_field": canonical_bar_spec.adjustment_input_field,
        "adjustment_source_semantics": canonical_bar_spec.adjustment_source_semantics,
        "volume_adjustment_rule": canonical_bar_spec.volume_adjustment_rule,
        **adjusted_verification,
        "source_reference_list": sorted(source_reference_list),
        "source_precedence_policy": "none",
        "source_observation_count": source_observation_count,
        "emitted_row_count": len(row_payloads),
        "rejected_row_count_total": rejected_row_count_total,
        "rejected_row_count_by_reason": rejected_row_count_by_reason,
        "duplicate_identical_count": duplicate_identical_count,
        "duplicate_conflict_count": 0,
        "created_at": _utc_now(),
        "code_version": None,
        "environment_reference": None,
    }
    manifest["content_hash"] = _sha256_json(
        {
            "artifact_type": manifest["artifact_type"],
            "raw_market_data_batch_content_hash": raw_market_data_batch_content_hash,
            "canonical_bar_spec_content_hash": canonical_bar_spec.content_hash,
            "source_observation_count": source_observation_count,
            "rejected_row_count_by_reason": rejected_row_count_by_reason,
            "duplicate_identical_count": duplicate_identical_count,
            "duplicate_conflict_count": 0,
            "rows": row_payloads,
        }
    )
    manifest["canonical_bar_set_id"] = build_canonical_bar_set_id(manifest["content_hash"])

    artifact_dir = _artifact_root(db_path) / "canonical_bar_sets" / manifest["content_hash"]
    artifact_dir.mkdir(parents=True, exist_ok=True)
    rows_path = artifact_dir / "rows.jsonl"
    _write_jsonl(rows_path, row_payloads)
    manifest_path = artifact_dir / "manifest.json"
    _write_json(manifest_path, manifest)
    return {
        "manifest": manifest,
        "canonical_bar_set_id": manifest["canonical_bar_set_id"],
        "content_hash": manifest["content_hash"],
        "artifact_dir": str(artifact_dir),
        "manifest_path": str(manifest_path),
        "rows_path": str(rows_path),
    }


def materialize_market_history_slice(
    *,
    db_path: str,
    parent_manifests: list[dict[str, Any]],
    canonical_bar_set_ids: list[str],
    semantic_row_payloads: list[dict[str, Any]],
    duplicate_identical_count: int,
    duplicate_conflict_count: int,
) -> dict[str, Any]:
    if not parent_manifests:
        raise ValueError("at least one canonical parent is required")
    if duplicate_conflict_count != 0:
        raise ValueError("market history slice cannot materialize with conflicting duplicate observation keys")

    first_manifest = parent_manifests[0]
    unique_trading_date_count = len({str(row["ts"])[:10] for row in semantic_row_payloads})
    adjusted_verification = _build_adjusted_verification_for_slice_parents(parent_manifests)
    manifest = {
        "artifact_type": "market_history_slice",
        "canonical_bar_spec_id": first_manifest["canonical_bar_spec_id"],
        "canonical_bar_spec_version": first_manifest["canonical_bar_spec_version"],
        "canonical_bar_set_ids": sorted(canonical_bar_set_ids),
        "canonical_parent_count": len(canonical_bar_set_ids),
        "symbol_namespace": first_manifest["symbol_namespace"],
        "timeframe": first_manifest["timeframe_list"][0],
        "timeframe_list": list(first_manifest["timeframe_list"]),
        "ts_timezone": first_manifest["ts_timezone"],
        "ts_convention": first_manifest["ts_convention"],
        "price_basis": first_manifest["price_basis"],
        "adjustment_input_field": first_manifest.get("adjustment_input_field", "none"),
        "adjustment_source_semantics": first_manifest.get("adjustment_source_semantics", "none_raw"),
        "volume_adjustment_rule": first_manifest.get("volume_adjustment_rule", "none"),
        **adjusted_verification,
        "source_observation_count": len(semantic_row_payloads) + duplicate_identical_count,
        "emitted_row_count": len(semantic_row_payloads),
        "duplicate_identical_count": duplicate_identical_count,
        "duplicate_conflict_count": duplicate_conflict_count,
        "unique_trading_date_count": unique_trading_date_count,
        "created_at": _utc_now(),
        "code_version": None,
        "environment_reference": None,
    }
    manifest["content_hash"] = _sha256_json(
        {
            "artifact_type": manifest["artifact_type"],
            "canonical_bar_spec_id": manifest["canonical_bar_spec_id"],
            "canonical_bar_set_ids": manifest["canonical_bar_set_ids"],
            "symbol_namespace": manifest["symbol_namespace"],
            "timeframe": manifest["timeframe"],
            "ts_timezone": manifest["ts_timezone"],
            "ts_convention": manifest["ts_convention"],
            "price_basis": manifest["price_basis"],
            "duplicate_identical_count": duplicate_identical_count,
            "duplicate_conflict_count": duplicate_conflict_count,
            "rows": semantic_row_payloads,
        }
    )
    manifest["market_history_slice_id"] = build_market_history_slice_id(manifest["content_hash"])

    artifact_dir = _artifact_root(db_path) / "market_history_slices" / manifest["content_hash"]
    artifact_dir.mkdir(parents=True, exist_ok=True)
    rows_path = artifact_dir / "rows.jsonl"
    manifest_path = artifact_dir / "manifest.json"
    if not rows_path.exists():
        _write_jsonl(rows_path, semantic_row_payloads)
    if not manifest_path.exists():
        _write_json(manifest_path, manifest)
    else:
        manifest = _read_json(manifest_path)
    return {
        "manifest": manifest,
        "market_history_slice_id": manifest["market_history_slice_id"],
        "content_hash": manifest["content_hash"],
        "artifact_dir": str(artifact_dir),
        "manifest_path": str(manifest_path),
        "rows_path": str(rows_path),
    }


def materialize_rejected_raw_row_log(
    *,
    db_path: str,
    import_batch_id: str,
    raw_market_data_batch_content_hash: str,
    canonical_bar_spec: CanonicalBarSpec,
    status: str,
    rejected_entries: list[dict[str, Any]],
) -> dict[str, Any] | None:
    if not rejected_entries:
        return None

    entry_count_by_primary_reason = Counter(
        entry["rejection_reason_primary"] for entry in rejected_entries
    )
    reason_occurrence_count = Counter()
    stage_count = Counter()
    for entry in rejected_entries:
        stage_count[entry["rejection_stage"]] += 1
        for reason in entry["rejection_reason_list"]:
            reason_occurrence_count[reason] += 1

    manifest = {
        "artifact_type": "rejected_raw_row_log",
        "import_run_id": build_import_run_id(import_batch_id),
        "raw_market_data_batch_id": build_raw_market_data_batch_id(raw_market_data_batch_content_hash),
        "canonical_bar_spec_id": canonical_bar_spec.canonical_bar_spec_id,
        "canonical_bar_spec_version": canonical_bar_spec.version,
        "import_batch_id": import_batch_id,
        "raw_market_data_batch_content_hash": raw_market_data_batch_content_hash,
        "canonical_bar_spec": canonical_bar_spec.payload,
        "canonical_bar_spec_content_hash": canonical_bar_spec.content_hash,
        "parent_import_run_status": status,
        "audit_completeness_status": "complete" if status == "completed" else "partial",
        "entry_count_total": len(rejected_entries),
        "entry_count_by_rejection_stage": dict(sorted(stage_count.items())),
        "entry_count_by_primary_reason": dict(sorted(entry_count_by_primary_reason.items())),
        "reason_occurrence_count_by_reason": dict(sorted(reason_occurrence_count.items())),
        "source_object_count_with_rejections": len(
            {entry["source_object_index"] for entry in rejected_entries}
        ),
        "created_at": _utc_now(),
        "code_version": None,
    }
    manifest["content_hash"] = _sha256_json(
        {
            "artifact_type": manifest["artifact_type"],
            "import_batch_id": import_batch_id,
            "entries": rejected_entries,
            "audit_completeness_status": manifest["audit_completeness_status"],
        }
    )
    manifest["rejected_raw_row_log_id"] = build_rejected_raw_row_log_id(
        import_batch_id=import_batch_id,
        content_hash=manifest["content_hash"],
    )

    artifact_dir = _artifact_root(db_path) / "rejected_raw_row_logs" / import_batch_id
    artifact_dir.mkdir(parents=True, exist_ok=True)
    entries_path = artifact_dir / "entries.jsonl"
    _write_jsonl(entries_path, rejected_entries)
    manifest_path = artifact_dir / "manifest.json"
    _write_json(manifest_path, manifest)
    return {
        "manifest": manifest,
        "rejected_raw_row_log_id": manifest["rejected_raw_row_log_id"],
        "content_hash": manifest["content_hash"],
        "artifact_dir": str(artifact_dir),
        "manifest_path": str(manifest_path),
        "entries_path": str(entries_path),
    }


def materialize_import_run_manifest(
    *,
    db_path: str,
    import_batch_id: str,
    raw_market_data_batch_content_hash: str,
    canonical_bar_spec: CanonicalBarSpec,
    input_dir: str,
    status: str,
    stage_failed: str | None,
    failure_reason: str | None,
    failure_class: str | None,
    started_at: str,
    completed_at: str,
    source_object_count_total: int,
    source_object_count_processed: int,
    rows_parsed: int,
    rows_valid: int,
    rows_invalid: int,
    rows_inserted: int,
    rows_duplicates_skipped: int,
    rejected_entries: list[dict[str, Any]],
    canonical_bar_set_content_hash: str | None,
    rejected_raw_row_log_content_hash: str | None,
) -> dict[str, Any]:
    rejected_row_count_by_reason = dict(
        sorted(Counter(entry["rejection_reason_primary"] for entry in rejected_entries).items())
    )
    manifest = {
        "artifact_type": "import_run",
        "import_run_id": build_import_run_id(import_batch_id),
        "raw_market_data_batch_id": build_raw_market_data_batch_id(raw_market_data_batch_content_hash),
        "canonical_bar_spec_id": canonical_bar_spec.canonical_bar_spec_id,
        "canonical_bar_spec_version": canonical_bar_spec.version,
        "import_batch_id": import_batch_id,
        "raw_market_data_batch_content_hash": raw_market_data_batch_content_hash,
        "canonical_bar_spec": canonical_bar_spec.payload,
        "canonical_bar_spec_content_hash": canonical_bar_spec.content_hash,
        "input_dir": input_dir,
        "status": status,
        "stage_failed": stage_failed,
        "failure_class": failure_class,
        "failure_message": failure_reason,
        "failure_reason": failure_reason,
        "source_object_count_total": source_object_count_total,
        "source_object_count_processed": source_object_count_processed,
        "rows_parsed": rows_parsed,
        "rows_valid": rows_valid,
        "rows_invalid": rows_invalid,
        "rows_inserted": rows_inserted,
        "rows_duplicates_skipped": rows_duplicates_skipped,
        "rejected_row_count_total": rows_invalid,
        "rejected_row_count_by_reason": rejected_row_count_by_reason,
        "duplicate_identical_count": rows_duplicates_skipped,
        "duplicate_precedence_discard_count": 0,
        "duplicate_conflict_count": 0,
        "canonical_bar_set_id": None
        if canonical_bar_set_content_hash is None
        else build_canonical_bar_set_id(canonical_bar_set_content_hash),
        "canonical_bar_set_content_hash": canonical_bar_set_content_hash,
        "rejected_raw_row_log_id": None
        if rejected_raw_row_log_content_hash is None
        else build_rejected_raw_row_log_id(
            import_batch_id=import_batch_id,
            content_hash=rejected_raw_row_log_content_hash,
        ),
        "rejected_raw_row_log_content_hash": rejected_raw_row_log_content_hash,
        "code_version": None,
        "environment_reference": None,
        "started_at": started_at,
        "completed_at": completed_at,
    }
    manifest["content_hash"] = _sha256_json(
        {
            "artifact_type": manifest["artifact_type"],
            "raw_market_data_batch_content_hash": raw_market_data_batch_content_hash,
            "canonical_bar_spec_content_hash": manifest["canonical_bar_spec_content_hash"],
            "status": status,
            "stage_failed": stage_failed,
            "failure_class": failure_class,
            "failure_reason": failure_reason,
            "source_object_count_total": source_object_count_total,
            "source_object_count_processed": source_object_count_processed,
            "rows_parsed": rows_parsed,
            "rows_valid": rows_valid,
            "rows_invalid": rows_invalid,
            "rows_inserted": rows_inserted,
            "rows_duplicates_skipped": rows_duplicates_skipped,
            "rejected_row_count_total": rows_invalid,
            "rejected_row_count_by_reason": rejected_row_count_by_reason,
            "duplicate_identical_count": rows_duplicates_skipped,
            "duplicate_precedence_discard_count": 0,
            "duplicate_conflict_count": 0,
            "canonical_bar_set_id": manifest["canonical_bar_set_id"],
            "canonical_bar_set_content_hash": canonical_bar_set_content_hash,
            "rejected_raw_row_log_id": manifest["rejected_raw_row_log_id"],
            "rejected_raw_row_log_content_hash": rejected_raw_row_log_content_hash,
        }
    )

    artifact_dir = _artifact_root(db_path) / "import_runs" / import_batch_id
    artifact_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = artifact_dir / "manifest.json"
    _write_json(manifest_path, manifest)
    return {
        "manifest": manifest,
        "import_run_id": manifest["import_run_id"],
        "content_hash": manifest["content_hash"],
        "artifact_dir": str(artifact_dir),
        "manifest_path": str(manifest_path),
    }


def _artifact_root(db_path: str) -> Path:
    return get_shared_artifact_root(db_path, "market_data_artifacts")


def _dedupe_canonical_rows(rows: list[PriceBar]) -> list[PriceBar]:
    deduped: dict[tuple[str, str, str], PriceBar] = {}
    for row in sorted(rows, key=lambda value: (value.symbol if hasattr(value, "symbol") else value.ticker, value.timeframe, value.ts)):
        key = (row.ticker, row.timeframe, row.ts)
        deduped.setdefault(key, row)
    return list(deduped.values())


def _price_bar_payload(row: PriceBar, *, canonical_bar_spec: CanonicalBarSpec) -> dict[str, Any]:
    if canonical_bar_spec.canonical_price_basis == "split_adjusted":
        if canonical_bar_spec.adjustment_source_semantics != "vendor_declared_split_adjusted":
            raise ValueError("split_adjusted canonical rows require vendor_declared_split_adjusted semantics")
        if row.adj_close is None:
            raise ValueError("split_adjusted canonical rows require adj_close on every source record")
        if row.close <= 0:
            raise ValueError("split_adjusted canonical rows require positive raw close")
        adjustment_ratio = float(row.adj_close) / float(row.close)
        if adjustment_ratio <= 0:
            raise ValueError("split_adjusted canonical rows require positive adjustment ratio")
        return {
            "ticker": row.ticker,
            "timeframe": row.timeframe,
            "ts": row.ts,
            "open": row.open * adjustment_ratio,
            "high": row.high * adjustment_ratio,
            "low": row.low * adjustment_ratio,
            "close": row.close * adjustment_ratio,
            "volume": float(row.volume) / adjustment_ratio,
            "source": row.source,
            "raw_close": row.close,
            "adj_close": row.adj_close,
            "adjustment_ratio": adjustment_ratio,
        }
    return {
        "ticker": row.ticker,
        "timeframe": row.timeframe,
        "ts": row.ts,
        "open": row.open,
        "high": row.high,
        "low": row.low,
        "close": row.close,
        "volume": row.volume,
        "source": row.source,
    }


def _build_adjusted_verification_for_canonical_rows(
    *,
    deduped_rows: list[PriceBar],
    row_payloads: list[dict[str, Any]],
    canonical_bar_spec: CanonicalBarSpec,
) -> dict[str, Any]:
    if canonical_bar_spec.canonical_price_basis != "split_adjusted":
        return {
            "adjusted_metadata_status": "blocked",
            "adjusted_observed_consistency_status": "not_checked",
            "adjusted_observed_check_row_count": 0,
            "adjusted_observed_check_failure_count": 0,
            "adjusted_verification_status": "blocked",
            "adjusted_verification_reason": "raw_price_basis",
            "adjusted_open_provenance_status": "blocked",
            "adjusted_open_provenance_reason": "raw_price_basis",
        }
    if canonical_bar_spec.adjustment_input_field != "adj_close":
        return {
            "adjusted_metadata_status": "blocked",
            "adjusted_observed_consistency_status": "not_checked",
            "adjusted_observed_check_row_count": 0,
            "adjusted_observed_check_failure_count": 0,
            "adjusted_verification_status": "blocked",
            "adjusted_verification_reason": "missing_adj_close_input",
            "adjusted_open_provenance_status": "blocked",
            "adjusted_open_provenance_reason": "missing_adj_close_input",
        }
    if canonical_bar_spec.adjustment_source_semantics != "vendor_declared_split_adjusted":
        return {
            "adjusted_metadata_status": "blocked",
            "adjusted_observed_consistency_status": "not_checked",
            "adjusted_observed_check_row_count": 0,
            "adjusted_observed_check_failure_count": 0,
            "adjusted_verification_status": "blocked",
            "adjusted_verification_reason": "unsupported_adjustment_source_semantics",
            "adjusted_open_provenance_status": "blocked",
            "adjusted_open_provenance_reason": "unsupported_adjustment_source_semantics",
        }
    if canonical_bar_spec.volume_adjustment_rule != "inverse_price_adjustment_ratio":
        return {
            "adjusted_metadata_status": "blocked",
            "adjusted_observed_consistency_status": "not_checked",
            "adjusted_observed_check_row_count": 0,
            "adjusted_observed_check_failure_count": 0,
            "adjusted_verification_status": "blocked",
            "adjusted_verification_reason": "unsupported_volume_adjustment_rule",
            "adjusted_open_provenance_status": "blocked",
            "adjusted_open_provenance_reason": "unsupported_volume_adjustment_rule",
        }
    failure_count = 0
    first_failure_reason: str | None = None
    open_failure_count = 0
    first_open_failure_reason: str | None = None
    for source_row, emitted_row in zip(deduped_rows, row_payloads, strict=True):
        if source_row.adj_close is None or source_row.close <= 0:
            failure_count += 1
            first_failure_reason = first_failure_reason or "missing_adj_close_input"
            continue
        adjustment_ratio = float(source_row.adj_close) / float(source_row.close)
        if not _float_within_tolerance(float(emitted_row["adjustment_ratio"]), adjustment_ratio):
            failure_count += 1
            first_failure_reason = first_failure_reason or "adjustment_ratio_observed_mismatch"
        if not _float_within_tolerance(float(emitted_row["close"]), float(source_row.adj_close)):
            failure_count += 1
            first_failure_reason = first_failure_reason or "adjusted_close_observed_mismatch"
        if not _float_within_tolerance(float(emitted_row["open"]), float(source_row.open) * adjustment_ratio):
            failure_count += 1
            open_failure_count += 1
            first_failure_reason = first_failure_reason or "adjusted_open_observed_mismatch"
            first_open_failure_reason = first_open_failure_reason or "adjusted_open_observed_mismatch"
        if not _float_within_tolerance(float(emitted_row["volume"]) * adjustment_ratio, float(source_row.volume)):
            failure_count += 1
            first_failure_reason = first_failure_reason or "inverse_volume_adjustment_observed_mismatch"
    return {
        "adjusted_metadata_status": "metadata_valid",
        "adjusted_observed_consistency_status": (
            "observed_consistent" if failure_count == 0 else "observed_inconsistent"
        ),
        "adjusted_observed_check_row_count": len(row_payloads),
        "adjusted_observed_check_failure_count": failure_count,
        "adjusted_verification_status": "verified" if failure_count == 0 else "blocked",
        "adjusted_verification_reason": None if failure_count == 0 else first_failure_reason,
        "adjusted_open_provenance_status": "verified" if open_failure_count == 0 else "blocked",
        "adjusted_open_provenance_reason": None if open_failure_count == 0 else first_open_failure_reason,
    }


def _build_adjusted_verification_for_slice_parents(parent_manifests: list[dict[str, Any]]) -> dict[str, Any]:
    if any(parent.get("adjusted_verification_status") != "verified" for parent in parent_manifests):
        reason = next(
            (
                str(parent.get("adjusted_verification_reason"))
                for parent in parent_manifests
                if parent.get("adjusted_verification_status") != "verified"
            ),
            "parent_adjusted_verification_blocked",
        )
        failure_count = sum(int(parent.get("adjusted_observed_check_failure_count", 0)) for parent in parent_manifests)
        check_row_count = sum(int(parent.get("adjusted_observed_check_row_count", 0)) for parent in parent_manifests)
        return {
            "adjusted_metadata_status": "blocked",
            "adjusted_observed_consistency_status": "not_checked" if check_row_count == 0 else "observed_inconsistent",
            "adjusted_observed_check_row_count": check_row_count,
            "adjusted_observed_check_failure_count": failure_count,
            "adjusted_verification_status": "blocked",
            "adjusted_verification_reason": reason,
            "adjusted_open_provenance_status": "blocked",
            "adjusted_open_provenance_reason": next(
                (
                    str(parent.get("adjusted_open_provenance_reason"))
                    for parent in parent_manifests
                    if parent.get("adjusted_open_provenance_status") != "verified"
                ),
                reason,
            ),
        }
    if any(parent.get("adjusted_open_provenance_status") != "verified" for parent in parent_manifests):
        reason = next(
            (
                str(parent.get("adjusted_open_provenance_reason"))
                for parent in parent_manifests
                if parent.get("adjusted_open_provenance_status") != "verified"
            ),
            "parent_adjusted_open_provenance_blocked",
        )
        return {
            "adjusted_metadata_status": "metadata_valid",
            "adjusted_observed_consistency_status": "observed_consistent",
            "adjusted_observed_check_row_count": sum(
                int(parent.get("adjusted_observed_check_row_count", 0)) for parent in parent_manifests
            ),
            "adjusted_observed_check_failure_count": sum(
                int(parent.get("adjusted_observed_check_failure_count", 0)) for parent in parent_manifests
            ),
            "adjusted_verification_status": "verified",
            "adjusted_verification_reason": None,
            "adjusted_open_provenance_status": "blocked",
            "adjusted_open_provenance_reason": reason,
        }
    return {
        "adjusted_metadata_status": "metadata_valid",
        "adjusted_observed_consistency_status": "observed_consistent",
        "adjusted_observed_check_row_count": sum(
            int(parent.get("adjusted_observed_check_row_count", 0)) for parent in parent_manifests
        ),
        "adjusted_observed_check_failure_count": 0,
        "adjusted_verification_status": "verified",
        "adjusted_verification_reason": None,
        "adjusted_open_provenance_status": "verified",
        "adjusted_open_provenance_reason": None,
    }


def _float_within_tolerance(left: float, right: float) -> bool:
    difference = abs(left - right)
    if difference <= 1e-8:
        return True
    largest = max(abs(left), abs(right), 1.0)
    return difference / largest <= 1e-8


def rows_conflict(left: dict[str, Any], right: dict[str, Any]) -> bool:
    return _canonical_json(left) != _canonical_json(right)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_canonical_json(payload) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(_canonical_json(row) + "\n" for row in rows),
        encoding="utf-8",
    )


def _canonical_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line
    ]


def _sha256_json(payload: dict[str, Any]) -> str:
    return sha256_json(payload)


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


__all__ = [
    "filter_rejected_raw_row_log_entries",
    "get_artifact_root",
    "get_canonical_bar_set_manifest",
    "get_canonical_bar_set_manifest_by_id",
    "get_canonical_bar_set_summary",
    "get_canonical_bar_set_summary_by_id",
    "get_import_run_manifest",
    "get_import_run_summary",
    "get_market_data_artifact_root",
    "get_market_data_parent_manifest_by_id",
    "get_market_history_slice_manifest",
    "get_market_history_slice_manifest_by_id",
    "get_market_history_slice_summary",
    "get_market_history_slice_summary_by_id",
    "get_raw_market_data_batch_manifest",
    "get_raw_market_data_batch_manifest_by_id",
    "get_raw_market_data_batch_summary",
    "get_raw_market_data_batch_summary_by_id",
    "get_raw_market_data_source_object_bytes",
    "get_rejected_raw_row_log_manifest",
    "get_rejected_raw_row_log_summary",
    "list_canonical_bar_set_rows",
    "list_market_data_parent_rows_by_id",
    "list_market_history_slice_rows",
    "materialize_canonical_bar_set",
    "materialize_import_run_manifest",
    "materialize_market_history_slice",
    "materialize_raw_market_data_batch",
    "materialize_rejected_raw_row_log",
    "rows_conflict",
    "list_raw_market_data_source_objects",
    "list_rejected_raw_row_log_entries",
]
