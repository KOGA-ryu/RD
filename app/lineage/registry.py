from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import TYPE_CHECKING, Any

from app.db.connection import get_connection

if TYPE_CHECKING:
    from app.market_data.canonical_bar_spec import CanonicalBarSpec


def register_raw_market_data_batch(
    conn: sqlite3.Connection,
    *,
    manifest: dict[str, Any],
    materialized_at: str,
    manifest_path: str,
    source_objects_path: str,
) -> None:
    typed_id = manifest["raw_market_data_batch_id"]
    _upsert_registry_entry(
        conn,
        typed_id=typed_id,
        object_class="raw_market_data_batch",
        id_family="deterministic_artifact",
        lifecycle_state="complete",
        direct_parent_map={},
        manifest_version="v1",
        fingerprint_map={"content_hash": manifest["content_hash"]},
        summary={
            "source_object_count": manifest["source_object_count"],
            "byte_count_total": manifest["byte_count_total"],
        },
        runtime={},
        timestamp=materialized_at,
    )
    _replace_parent_edges(conn, typed_id=typed_id, direct_parent_map={})
    _insert_materialization_record(
        conn,
        typed_id=typed_id,
        materialization_state="materialized",
        storage_references={
            "manifest_path": manifest_path,
            "source_objects_path": source_objects_path,
        },
        materialized_at=materialized_at,
        producer_run_id=None,
        code_version=None,
        environment_reference=None,
    )


def register_canonical_bar_spec(
    conn: sqlite3.Connection,
    *,
    canonical_bar_spec: CanonicalBarSpec,
    registered_at: str,
) -> None:
    _upsert_registry_entry(
        conn,
        typed_id=canonical_bar_spec.canonical_bar_spec_id,
        object_class="canonical_bar_spec",
        id_family="definition_or_config",
        lifecycle_state="complete",
        direct_parent_map={},
        manifest_version=canonical_bar_spec.version,
        fingerprint_map={"content_hash": canonical_bar_spec.content_hash},
        summary={},
        runtime={},
        timestamp=registered_at,
    )
    _replace_parent_edges(conn, typed_id=canonical_bar_spec.canonical_bar_spec_id, direct_parent_map={})


def register_import_run_started(
    conn: sqlite3.Connection,
    *,
    import_batch_id: str,
    raw_market_data_batch_id: str,
    canonical_bar_spec: CanonicalBarSpec,
    source_object_count_total: int,
    started_at: str,
) -> None:
    _upsert_registry_entry(
        conn,
        typed_id=_build_import_run_id(import_batch_id),
        object_class="import_run",
        id_family="execution_run",
        lifecycle_state="running",
        direct_parent_map={
            "raw_market_data_batch_id": raw_market_data_batch_id,
            "canonical_bar_spec_id": canonical_bar_spec.canonical_bar_spec_id,
        },
        manifest_version="v1",
        fingerprint_map={},
        summary={
            "source_object_count_total": source_object_count_total,
            "source_object_count_processed": 0,
            "rows_parsed": 0,
            "rows_valid": 0,
            "rows_invalid": 0,
            "rows_inserted": 0,
            "rows_duplicates_skipped": 0,
            "rejected_row_count_total": 0,
            "duplicate_identical_count": 0,
            "duplicate_precedence_discard_count": 0,
            "duplicate_conflict_count": 0,
            "canonical_bar_set_id": None,
            "rejected_raw_row_log_id": None,
        },
        runtime={
            "failure_class": None,
            "failure_message": None,
            "code_version": None,
            "environment_reference": None,
            "started_at": started_at,
            "completed_at": None,
        },
        timestamp=started_at,
    )
    _replace_parent_edges(
        conn,
        typed_id=_build_import_run_id(import_batch_id),
        direct_parent_map={
            "raw_market_data_batch_id": raw_market_data_batch_id,
            "canonical_bar_spec_id": canonical_bar_spec.canonical_bar_spec_id,
        },
    )


def register_canonical_bar_set(
    conn: sqlite3.Connection,
    *,
    manifest: dict[str, Any],
    materialized_at: str,
    manifest_path: str,
    rows_path: str,
    producer_run_id: str,
) -> None:
    typed_id = manifest["canonical_bar_set_id"]
    _upsert_registry_entry(
        conn,
        typed_id=typed_id,
        object_class="canonical_bar_set",
        id_family="deterministic_artifact",
        lifecycle_state="complete",
        direct_parent_map={
            "raw_market_data_batch_id": manifest["raw_market_data_batch_id"],
            "canonical_bar_spec_id": manifest["canonical_bar_spec_id"],
        },
        manifest_version=manifest["canonical_bar_spec_version"],
        fingerprint_map={"content_hash": manifest["content_hash"]},
        summary={
            "emitted_row_count": manifest["emitted_row_count"],
            "source_observation_count": manifest["source_observation_count"],
            "rejected_row_count_total": manifest["rejected_row_count_total"],
            "duplicate_identical_count": manifest["duplicate_identical_count"],
            "duplicate_conflict_count": manifest["duplicate_conflict_count"],
        },
        runtime={},
        timestamp=materialized_at,
    )
    _replace_parent_edges(
        conn,
        typed_id=typed_id,
        direct_parent_map={
            "raw_market_data_batch_id": manifest["raw_market_data_batch_id"],
            "canonical_bar_spec_id": manifest["canonical_bar_spec_id"],
        },
    )
    _insert_materialization_record(
        conn,
        typed_id=typed_id,
        materialization_state="materialized",
        storage_references={
            "manifest_path": manifest_path,
            "rows_path": rows_path,
        },
        materialized_at=materialized_at,
        producer_run_id=producer_run_id,
        code_version=None,
        environment_reference=None,
    )


def register_market_history_slice(
    conn: sqlite3.Connection,
    *,
    manifest: dict[str, Any],
    materialized_at: str,
    manifest_path: str,
    rows_path: str,
) -> None:
    typed_id = manifest["market_history_slice_id"]
    direct_parent_map = {
        "canonical_bar_spec_id": manifest["canonical_bar_spec_id"],
        **{
            f"canonical_bar_set_id__{index:03d}": canonical_bar_set_id
            for index, canonical_bar_set_id in enumerate(manifest["canonical_bar_set_ids"])
        },
    }
    _upsert_registry_entry(
        conn,
        typed_id=typed_id,
        object_class="market_history_slice",
        id_family="deterministic_artifact",
        lifecycle_state="complete",
        direct_parent_map=direct_parent_map,
        manifest_version=manifest["canonical_bar_spec_version"],
        fingerprint_map={"content_hash": manifest["content_hash"]},
        summary={
            "canonical_parent_count": manifest["canonical_parent_count"],
            "emitted_row_count": manifest["emitted_row_count"],
            "unique_trading_date_count": manifest["unique_trading_date_count"],
            "duplicate_identical_count": manifest["duplicate_identical_count"],
            "duplicate_conflict_count": manifest["duplicate_conflict_count"],
        },
        runtime={},
        timestamp=materialized_at,
    )
    _replace_parent_edges(conn, typed_id=typed_id, direct_parent_map=direct_parent_map)
    _insert_materialization_record(
        conn,
        typed_id=typed_id,
        materialization_state="materialized",
        storage_references={
            "manifest_path": manifest_path,
            "rows_path": rows_path,
        },
        materialized_at=materialized_at,
        producer_run_id=None,
        code_version=manifest["code_version"],
        environment_reference=manifest["environment_reference"],
    )


def register_rejected_raw_row_log(
    conn: sqlite3.Connection,
    *,
    manifest: dict[str, Any],
    materialized_at: str,
    manifest_path: str,
    entries_path: str,
    producer_run_id: str,
) -> None:
    typed_id = manifest["rejected_raw_row_log_id"]
    _upsert_registry_entry(
        conn,
        typed_id=typed_id,
        object_class="rejected_raw_row_log",
        id_family="execution_derived_artifact",
        lifecycle_state="complete",
        direct_parent_map={"import_run_id": manifest["import_run_id"]},
        manifest_version="v1",
        fingerprint_map={"content_hash": manifest["content_hash"]},
        summary={
            "entry_count_total": manifest["entry_count_total"],
            "source_object_count_with_rejections": manifest["source_object_count_with_rejections"],
            "audit_completeness_status": manifest["audit_completeness_status"],
        },
        runtime={},
        timestamp=materialized_at,
    )
    _replace_parent_edges(
        conn,
        typed_id=typed_id,
        direct_parent_map={"import_run_id": manifest["import_run_id"]},
    )
    _insert_materialization_record(
        conn,
        typed_id=typed_id,
        materialization_state="materialized",
        storage_references={
            "manifest_path": manifest_path,
            "entries_path": entries_path,
        },
        materialized_at=materialized_at,
        producer_run_id=producer_run_id,
        code_version=None,
        environment_reference=None,
    )


def register_import_run_finished(
    conn: sqlite3.Connection,
    *,
    import_batch_id: str,
    raw_market_data_batch_id: str,
    canonical_bar_spec: CanonicalBarSpec,
    status: str,
    failure_class: str | None,
    failure_message: str | None,
    started_at: str,
    completed_at: str,
    source_object_count_total: int,
    source_object_count_processed: int,
    rows_parsed: int,
    rows_valid: int,
    rows_invalid: int,
    rows_inserted: int,
    rows_duplicates_skipped: int,
    rejected_row_count_total: int,
    rejected_row_count_by_reason: dict[str, int],
    duplicate_identical_count: int,
    duplicate_precedence_discard_count: int,
    duplicate_conflict_count: int,
    canonical_bar_set_id: str | None,
    rejected_raw_row_log_id: str | None,
    content_hash: str | None,
) -> None:
    _upsert_registry_entry(
        conn,
        typed_id=_build_import_run_id(import_batch_id),
        object_class="import_run",
        id_family="execution_run",
        lifecycle_state=status,
        direct_parent_map={
            "raw_market_data_batch_id": raw_market_data_batch_id,
            "canonical_bar_spec_id": canonical_bar_spec.canonical_bar_spec_id,
        },
        manifest_version="v1",
        fingerprint_map={} if content_hash is None else {"content_hash": content_hash},
        summary={
            "source_object_count_total": source_object_count_total,
            "source_object_count_processed": source_object_count_processed,
            "rows_parsed": rows_parsed,
            "rows_valid": rows_valid,
            "rows_invalid": rows_invalid,
            "rows_inserted": rows_inserted,
            "rows_duplicates_skipped": rows_duplicates_skipped,
            "rejected_row_count_total": rejected_row_count_total,
            "rejected_row_count_by_reason": rejected_row_count_by_reason,
            "duplicate_identical_count": duplicate_identical_count,
            "duplicate_precedence_discard_count": duplicate_precedence_discard_count,
            "duplicate_conflict_count": duplicate_conflict_count,
            "canonical_bar_set_id": canonical_bar_set_id,
            "rejected_raw_row_log_id": rejected_raw_row_log_id,
        },
        runtime={
            "failure_class": failure_class,
            "failure_message": failure_message,
            "code_version": None,
            "environment_reference": None,
            "started_at": started_at,
            "completed_at": completed_at,
        },
        timestamp=completed_at,
    )
    _replace_parent_edges(
        conn,
        typed_id=_build_import_run_id(import_batch_id),
        direct_parent_map={
            "raw_market_data_batch_id": raw_market_data_batch_id,
            "canonical_bar_spec_id": canonical_bar_spec.canonical_bar_spec_id,
        },
    )


def register_import_run_materialization(
    conn: sqlite3.Connection,
    *,
    import_run_id: str,
    manifest_path: str,
    materialized_at: str,
) -> None:
    _insert_materialization_record(
        conn,
        typed_id=import_run_id,
        materialization_state="materialized",
        storage_references={"manifest_path": manifest_path},
        materialized_at=materialized_at,
        producer_run_id=import_run_id,
        code_version=None,
        environment_reference=None,
    )


def register_feature_spec(
    conn: sqlite3.Connection,
    *,
    feature_spec_id: str,
    version: str,
    content_hash: str,
    registered_at: str,
) -> None:
    _upsert_registry_entry(
        conn,
        typed_id=feature_spec_id,
        object_class="feature_spec",
        id_family="definition_or_config",
        lifecycle_state="complete",
        direct_parent_map={},
        manifest_version=version,
        fingerprint_map={"content_hash": content_hash},
        summary={},
        runtime={},
        timestamp=registered_at,
    )
    _replace_parent_edges(conn, typed_id=feature_spec_id, direct_parent_map={})


def register_feature_set(
    conn: sqlite3.Connection,
    *,
    manifest: dict[str, Any],
    materialized_at: str,
    manifest_path: str,
    rows_path: str,
) -> None:
    typed_id = manifest["feature_set_id"]
    parent_role = "canonical_bar_set_id" if manifest.get("canonical_bar_set_id") is not None else "market_data_parent_id"
    direct_parent_map = {
        parent_role: manifest["market_data_parent_id"],
        "feature_spec_id": manifest["feature_spec_id"],
    }
    _upsert_registry_entry(
        conn,
        typed_id=typed_id,
        object_class="feature_set",
        id_family="deterministic_artifact",
        lifecycle_state="complete",
        direct_parent_map=direct_parent_map,
        manifest_version=manifest["feature_spec_version"],
        fingerprint_map={"content_hash": manifest["content_hash"]},
        summary={
            "timeframe": manifest["timeframe"],
            "feature_column_list": manifest["feature_column_list"],
            "source_observation_count": manifest["source_observation_count"],
            "emitted_row_count": manifest["emitted_row_count"],
            "excluded_row_count_total": manifest["excluded_row_count_total"],
            "excluded_row_count_by_reason": manifest["excluded_row_count_by_reason"],
        },
        runtime={
            "created_at": manifest["created_at"],
            "build_started_at": manifest["build_started_at"],
            "build_completed_at": manifest["build_completed_at"],
            "code_version": manifest["code_version"],
            "environment_reference": manifest["environment_reference"],
        },
        timestamp=materialized_at,
    )
    _replace_parent_edges(conn, typed_id=typed_id, direct_parent_map=direct_parent_map)
    _insert_materialization_record(
        conn,
        typed_id=typed_id,
        materialization_state="materialized",
        storage_references={
            "manifest_path": manifest_path,
            "rows_path": rows_path,
        },
        materialized_at=materialized_at,
        producer_run_id=None,
        code_version=manifest["code_version"],
        environment_reference=manifest["environment_reference"],
    )


def register_label_spec(
    conn: sqlite3.Connection,
    *,
    label_spec_id: str,
    version: str,
    content_hash: str,
    registered_at: str,
) -> None:
    _upsert_registry_entry(
        conn,
        typed_id=label_spec_id,
        object_class="label_spec",
        id_family="definition_or_config",
        lifecycle_state="complete",
        direct_parent_map={},
        manifest_version=version,
        fingerprint_map={"content_hash": content_hash},
        summary={},
        runtime={},
        timestamp=registered_at,
    )
    _replace_parent_edges(conn, typed_id=label_spec_id, direct_parent_map={})


def register_label_set(
    conn: sqlite3.Connection,
    *,
    manifest: dict[str, Any],
    materialized_at: str,
    manifest_path: str,
    rows_path: str,
) -> None:
    typed_id = manifest["label_set_id"]
    parent_role = "canonical_bar_set_id" if manifest.get("canonical_bar_set_id") is not None else "market_data_parent_id"
    direct_parent_map = {
        parent_role: manifest["market_data_parent_id"],
        "label_spec_id": manifest["label_spec_id"],
    }
    _upsert_registry_entry(
        conn,
        typed_id=typed_id,
        object_class="label_set",
        id_family="deterministic_artifact",
        lifecycle_state="complete",
        direct_parent_map=direct_parent_map,
        manifest_version=manifest["label_spec_version"],
        fingerprint_map={"content_hash": manifest["content_hash"]},
        summary={
            "timeframe": manifest["timeframe"],
            "label_column_list": manifest["label_column_list"],
            "source_observation_count": manifest["source_observation_count"],
            "emitted_row_count": manifest["emitted_row_count"],
            "excluded_row_count_total": manifest["excluded_row_count_total"],
            "excluded_row_count_by_reason": manifest["excluded_row_count_by_reason"],
        },
        runtime={
            "created_at": manifest["created_at"],
            "build_started_at": manifest["build_started_at"],
            "build_completed_at": manifest["build_completed_at"],
            "code_version": manifest["code_version"],
            "environment_reference": manifest["environment_reference"],
        },
        timestamp=materialized_at,
    )
    _replace_parent_edges(conn, typed_id=typed_id, direct_parent_map=direct_parent_map)
    _insert_materialization_record(
        conn,
        typed_id=typed_id,
        materialization_state="materialized",
        storage_references={
            "manifest_path": manifest_path,
            "rows_path": rows_path,
        },
        materialized_at=materialized_at,
        producer_run_id=None,
        code_version=manifest["code_version"],
        environment_reference=manifest["environment_reference"],
    )


def register_dataset_spec(
    conn: sqlite3.Connection,
    *,
    dataset_spec_id: str,
    version: str,
    content_hash: str,
    registered_at: str,
) -> None:
    _upsert_registry_entry(
        conn,
        typed_id=dataset_spec_id,
        object_class="dataset_spec",
        id_family="definition_or_config",
        lifecycle_state="complete",
        direct_parent_map={},
        manifest_version=version,
        fingerprint_map={"content_hash": content_hash},
        summary={},
        runtime={},
        timestamp=registered_at,
    )
    _replace_parent_edges(conn, typed_id=dataset_spec_id, direct_parent_map={})


def register_split_config(
    conn: sqlite3.Connection,
    *,
    split_config_id: str,
    version: str,
    content_hash: str,
    registered_at: str,
) -> None:
    _upsert_registry_entry(
        conn,
        typed_id=split_config_id,
        object_class="split_config",
        id_family="definition_or_config",
        lifecycle_state="complete",
        direct_parent_map={},
        manifest_version=version,
        fingerprint_map={"content_hash": content_hash},
        summary={},
        runtime={},
        timestamp=registered_at,
    )
    _replace_parent_edges(conn, typed_id=split_config_id, direct_parent_map={})


def register_dataset_build(
    conn: sqlite3.Connection,
    *,
    manifest: dict[str, Any],
    materialized_at: str,
    manifest_path: str,
    primary_rows_path: str,
    fold_memberships_path: str,
) -> None:
    typed_id = manifest["dataset_build_id"]
    direct_parent_map = {
        "feature_set_id": manifest["feature_set_id"],
        "label_set_id": manifest["label_set_id"],
        "dataset_spec_id": manifest["dataset_spec_id"],
        "split_config_id": manifest["split_config_id"],
    }
    _upsert_registry_entry(
        conn,
        typed_id=typed_id,
        object_class="dataset_build",
        id_family="deterministic_artifact",
        lifecycle_state="complete",
        direct_parent_map=direct_parent_map,
        manifest_version=manifest["dataset_spec_version"],
        fingerprint_map={"content_hash": manifest["content_hash"]},
        summary={
            "timeframe": manifest["timeframe"],
            "feature_column_list": manifest["feature_column_list"],
            "label_column_list": manifest["label_column_list"],
            "row_count_total": manifest["row_count_total"],
            "membership_count_total": manifest["membership_count_total"],
            "membership_count_by_fold_and_split": manifest["membership_count_by_fold_and_split"],
            "excluded_row_count_total": manifest["excluded_row_count_total"],
            "excluded_row_count_by_reason": manifest["excluded_row_count_by_reason"],
            "excluded_membership_count_total": manifest["excluded_membership_count_total"],
            "excluded_membership_count_by_reason": manifest["excluded_membership_count_by_reason"],
        },
        runtime={
            "created_at": manifest["created_at"],
            "build_started_at": manifest["build_started_at"],
            "build_completed_at": manifest["build_completed_at"],
            "code_version": manifest["code_version"],
            "environment_reference": manifest["environment_reference"],
        },
        timestamp=materialized_at,
    )
    _replace_parent_edges(conn, typed_id=typed_id, direct_parent_map=direct_parent_map)
    _insert_materialization_record(
        conn,
        typed_id=typed_id,
        materialization_state="materialized",
        storage_references={
            "manifest_path": manifest_path,
            "primary_rows_path": primary_rows_path,
            "fold_memberships_path": fold_memberships_path,
        },
        materialized_at=materialized_at,
        producer_run_id=None,
        code_version=manifest["code_version"],
        environment_reference=manifest["environment_reference"],
    )


def register_training_spec(
    conn: sqlite3.Connection,
    *,
    training_spec_id: str,
    version: str,
    content_hash: str,
    registered_at: str,
) -> None:
    _upsert_registry_entry(
        conn,
        typed_id=training_spec_id,
        object_class="training_spec",
        id_family="definition_or_config",
        lifecycle_state="complete",
        direct_parent_map={},
        manifest_version=version,
        fingerprint_map={"content_hash": content_hash},
        summary={},
        runtime={},
        timestamp=registered_at,
    )
    _replace_parent_edges(conn, typed_id=training_spec_id, direct_parent_map={})


def register_training_run(
    conn: sqlite3.Connection,
    *,
    manifest: dict[str, Any],
    materialized_at: str,
    manifest_path: str,
    metrics_path: str,
    diagnostics_path: str | None = None,
) -> None:
    typed_id = manifest["training_run_id"]
    direct_parent_map = {
        "dataset_build_id": manifest["dataset_build_id"],
        "training_spec_id": manifest["training_spec_id"],
    }
    _upsert_registry_entry(
        conn,
        typed_id=typed_id,
        object_class="training_run",
        id_family="execution_run",
        lifecycle_state="complete",
        direct_parent_map=direct_parent_map,
        manifest_version=manifest["training_spec_version"],
        fingerprint_map={"content_hash": manifest["content_hash"]},
        summary={
            "executed_fold_list": manifest["executed_fold_list"],
            "target_column_list": manifest["target_column_list"],
            "feature_column_list": manifest["feature_column_list"],
            "row_count_by_fold_and_split": manifest["row_count_by_fold_and_split"],
            "model_artifact_ids": manifest["model_artifact_ids"],
        },
        runtime={
            "code_version": manifest["code_version"],
            "environment_reference": manifest["environment_reference"],
            "hardware_profile": manifest["hardware_profile"],
            "run_started_at": manifest["run_started_at"],
            "run_completed_at": manifest["run_completed_at"],
        },
        timestamp=materialized_at,
    )
    _replace_parent_edges(conn, typed_id=typed_id, direct_parent_map=direct_parent_map)
    _insert_materialization_record(
        conn,
        typed_id=typed_id,
        materialization_state="materialized",
        storage_references={
            "manifest_path": manifest_path,
            "metrics_path": metrics_path,
            "diagnostics_path": diagnostics_path,
        },
        materialized_at=materialized_at,
        producer_run_id=typed_id,
        code_version=manifest["code_version"],
        environment_reference=manifest["environment_reference"],
    )


def register_model_artifact(
    conn: sqlite3.Connection,
    *,
    manifest: dict[str, Any],
    materialized_at: str,
    manifest_path: str,
    model_path: str,
) -> None:
    typed_id = manifest["model_artifact_id"]
    direct_parent_map = {"training_run_id": manifest["training_run_id"]}
    _upsert_registry_entry(
        conn,
        typed_id=typed_id,
        object_class="model_artifact",
        id_family="execution_derived_artifact",
        lifecycle_state="complete",
        direct_parent_map=direct_parent_map,
        manifest_version="v1",
        fingerprint_map={"artifact_hash": manifest["artifact_hash"]},
        summary={
            "fold_id": manifest["fold_id"],
            "model_role": manifest["model_role"],
            "artifact_format": manifest["artifact_format"],
            "target_column_list": manifest["target_column_list"],
            "feature_column_list": manifest["feature_column_list"],
        },
        runtime={"created_at": manifest["created_at"]},
        timestamp=materialized_at,
    )
    _replace_parent_edges(conn, typed_id=typed_id, direct_parent_map=direct_parent_map)
    _insert_materialization_record(
        conn,
        typed_id=typed_id,
        materialization_state="materialized",
        storage_references={
            "manifest_path": manifest_path,
            "model_path": model_path,
        },
        materialized_at=materialized_at,
        producer_run_id=manifest["training_run_id"],
        code_version=None,
        environment_reference=None,
    )


def register_prediction_spec(
    conn: sqlite3.Connection,
    *,
    prediction_spec_id: str,
    version: str,
    content_hash: str,
    registered_at: str,
) -> None:
    _upsert_registry_entry(
        conn,
        typed_id=prediction_spec_id,
        object_class="prediction_spec",
        id_family="definition_or_config",
        lifecycle_state="complete",
        direct_parent_map={},
        manifest_version=version,
        fingerprint_map={"content_hash": content_hash},
        summary={},
        runtime={},
        timestamp=registered_at,
    )
    _replace_parent_edges(conn, typed_id=prediction_spec_id, direct_parent_map={})


def register_prediction_run(
    conn: sqlite3.Connection,
    *,
    manifest: dict[str, Any],
    materialized_at: str,
    manifest_path: str,
) -> None:
    typed_id = manifest["prediction_run_id"]
    if manifest.get("source_prediction_artifact_ids") is not None:
        direct_parent_map = {
            **{
                f"source_prediction_artifact_id__{index:03d}": source_prediction_artifact_id
                for index, source_prediction_artifact_id in enumerate(manifest["source_prediction_artifact_ids"])
            },
            "prediction_spec_id": manifest["prediction_spec_id"],
            "market_data_parent_id": manifest["market_data_parent_id"],
        }
    elif manifest.get("source_prediction_artifact_id") is not None:
        direct_parent_map = {
            "source_prediction_artifact_id": manifest["source_prediction_artifact_id"],
            "prediction_spec_id": manifest["prediction_spec_id"],
            "market_data_parent_id": manifest["market_data_parent_id"],
        }
    elif manifest.get("market_data_parent_id") is not None:
        direct_parent_map = {
            "market_data_parent_id": manifest["market_data_parent_id"],
            "prediction_spec_id": manifest["prediction_spec_id"],
        }
    else:
        direct_parent_map = {
            "model_artifact_id": manifest["model_artifact_id"],
            "dataset_build_id": manifest["dataset_build_id"],
            "prediction_spec_id": manifest["prediction_spec_id"],
        }
    _upsert_registry_entry(
        conn,
        typed_id=typed_id,
        object_class="prediction_run",
        id_family="execution_run",
        lifecycle_state="complete",
        direct_parent_map=direct_parent_map,
        manifest_version=manifest["prediction_spec_version"],
        fingerprint_map={"content_hash": manifest["content_hash"]},
        summary={
            "selected_fold_list": manifest["selected_fold_list"],
            "selected_split_list": manifest["selected_split_list"],
            "feature_column_list": manifest["feature_column_list"],
            "output_column_list": manifest["output_column_list"],
            "row_count_by_fold_and_split": manifest["row_count_by_fold_and_split"],
            "prediction_artifact_ids": manifest["prediction_artifact_ids"],
        },
        runtime={
            "code_version": manifest["code_version"],
            "environment_reference": manifest["environment_reference"],
            "run_started_at": manifest["run_started_at"],
            "run_completed_at": manifest["run_completed_at"],
        },
        timestamp=materialized_at,
    )
    _replace_parent_edges(conn, typed_id=typed_id, direct_parent_map=direct_parent_map)
    _insert_materialization_record(
        conn,
        typed_id=typed_id,
        materialization_state="materialized",
        storage_references={"manifest_path": manifest_path},
        materialized_at=materialized_at,
        producer_run_id=typed_id,
        code_version=manifest["code_version"],
        environment_reference=manifest["environment_reference"],
    )


def register_prediction_artifact(
    conn: sqlite3.Connection,
    *,
    manifest: dict[str, Any],
    materialized_at: str,
    manifest_path: str,
    rows_path: str,
) -> None:
    typed_id = manifest["prediction_artifact_id"]
    direct_parent_map = {"prediction_run_id": manifest["prediction_run_id"]}
    _upsert_registry_entry(
        conn,
        typed_id=typed_id,
        object_class="prediction_artifact",
        id_family="execution_derived_artifact",
        lifecycle_state="complete",
        direct_parent_map=direct_parent_map,
        manifest_version=manifest["prediction_spec_version"],
        fingerprint_map={"content_hash": manifest["content_hash"]},
        summary={
            "model_role": manifest["model_role"],
            "feature_column_list": manifest["feature_column_list"],
            "output_column_list": manifest["output_column_list"],
            "row_count_total": manifest["row_count_total"],
            "row_count_by_fold_and_split": manifest["row_count_by_fold_and_split"],
        },
        runtime={"created_at": manifest["created_at"]},
        timestamp=materialized_at,
    )
    _replace_parent_edges(conn, typed_id=typed_id, direct_parent_map=direct_parent_map)
    _insert_materialization_record(
        conn,
        typed_id=typed_id,
        materialization_state="materialized",
        storage_references={
            "manifest_path": manifest_path,
            "rows_path": rows_path,
        },
        materialized_at=materialized_at,
        producer_run_id=manifest["prediction_run_id"],
        code_version=None,
        environment_reference=None,
    )


def register_simulation_spec(
    conn: sqlite3.Connection,
    *,
    simulation_spec_id: str,
    version: str,
    content_hash: str,
    registered_at: str,
) -> None:
    _upsert_registry_entry(
        conn,
        typed_id=simulation_spec_id,
        object_class="simulation_spec",
        id_family="definition_or_config",
        lifecycle_state="complete",
        direct_parent_map={},
        manifest_version=version,
        fingerprint_map={"content_hash": content_hash},
        summary={},
        runtime={},
        timestamp=registered_at,
    )
    _replace_parent_edges(conn, typed_id=simulation_spec_id, direct_parent_map={})


def register_simulation_run(
    conn: sqlite3.Connection,
    *,
    manifest: dict[str, Any],
    materialized_at: str,
    manifest_path: str,
    decision_path: str,
    order_path: str,
    fill_path: str,
    trade_path: str,
    position_path: str,
    portfolio_path: str,
    metrics_path: str,
) -> None:
    typed_id = manifest["simulation_run_id"]
    direct_parent_map = {
        "prediction_artifact_id": manifest["prediction_artifact_id"],
        "simulation_spec_id": manifest["simulation_spec_id"],
    }
    _upsert_registry_entry(
        conn,
        typed_id=typed_id,
        object_class="simulation_run",
        id_family="execution_run",
        lifecycle_state="complete",
        direct_parent_map=direct_parent_map,
        manifest_version=manifest["simulation_spec_version"],
        fingerprint_map={"content_hash": manifest["content_hash"]},
        summary={
            "canonical_bar_set_id": manifest["canonical_bar_set_id"],
            "row_count_input": manifest["row_count_input"],
            "row_count_selected": manifest["row_count_selected"],
            "decision_count_total": manifest["decision_count_total"],
            "fill_count_total": manifest["fill_count_total"],
            "trade_count_total": manifest["trade_count_total"],
        },
        runtime={
            "code_version": manifest["code_version"],
            "environment_reference": manifest["environment_reference"],
            "run_started_at": manifest["run_started_at"],
            "run_completed_at": manifest["run_completed_at"],
        },
        timestamp=materialized_at,
    )
    _replace_parent_edges(conn, typed_id=typed_id, direct_parent_map=direct_parent_map)
    _insert_materialization_record(
        conn,
        typed_id=typed_id,
        materialization_state="materialized",
        storage_references={
            "manifest_path": manifest_path,
            "decision_path": decision_path,
            "order_path": order_path,
            "fill_path": fill_path,
            "trade_path": trade_path,
            "position_path": position_path,
            "portfolio_path": portfolio_path,
            "metrics_path": metrics_path,
        },
        materialized_at=materialized_at,
        producer_run_id=typed_id,
        code_version=manifest["code_version"],
        environment_reference=manifest["environment_reference"],
    )


def register_execution_run(
    conn: sqlite3.Connection,
    *,
    manifest: dict[str, Any],
    materialized_at: str,
    manifest_path: str,
) -> None:
    typed_id = manifest["execution_run_id"]
    direct_parent_map = {
        "prediction_artifact_id": manifest["prediction_artifact_id"],
    }
    if manifest.get("simulation_run_id") is not None:
        direct_parent_map["simulation_run_id"] = manifest["simulation_run_id"]
    _upsert_registry_entry(
        conn,
        typed_id=typed_id,
        object_class="execution_run",
        id_family="execution_run",
        lifecycle_state="complete",
        direct_parent_map=direct_parent_map,
        manifest_version="v1",
        fingerprint_map={"content_hash": manifest["content_hash"]},
        summary={
            "account_alias": manifest["account_alias"],
            "broker": manifest["broker"],
            "execution_environment": manifest["execution_environment"],
            "decision_ts": manifest["decision_ts"],
            "action_ts": manifest["action_ts"],
            "strategy_family": manifest["strategy_family"],
            "strategy_variant": manifest["strategy_variant"],
            "intent_count_total": manifest["intent_count_total"],
            "blocked_intent_count_total": manifest["blocked_intent_count_total"],
        },
        runtime={
            "created_at": manifest["created_at"],
            "completed_at": manifest.get("completed_at"),
            "submission_status": manifest["submission_status"],
            "reconciliation_status": manifest["reconciliation_status"],
        },
        timestamp=materialized_at,
    )
    _replace_parent_edges(conn, typed_id=typed_id, direct_parent_map=direct_parent_map)
    _insert_materialization_record(
        conn,
        typed_id=typed_id,
        materialization_state="materialized",
        storage_references={"manifest_path": manifest_path},
        materialized_at=materialized_at,
        producer_run_id=typed_id,
        code_version=None,
        environment_reference=None,
    )


def get_registry_entry(conn: sqlite3.Connection, typed_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT
            typed_id,
            object_class,
            id_family,
            lifecycle_state,
            direct_parent_map_json,
            manifest_version,
            fingerprint_map_json,
            summary_json,
            runtime_json,
            entry_created_at,
            entry_updated_at
        FROM registry_entries
        WHERE typed_id = ?
        """,
        (typed_id,),
    ).fetchone()
    if row is None:
        return None
    return {
        "typed_id": row["typed_id"],
        "object_class": row["object_class"],
        "id_family": row["id_family"],
        "lifecycle_state": row["lifecycle_state"],
        "direct_parent_map": json.loads(row["direct_parent_map_json"]),
        "manifest_version": row["manifest_version"],
        "fingerprint_map": json.loads(row["fingerprint_map_json"]),
        "summary": json.loads(row["summary_json"]),
        "runtime": json.loads(row["runtime_json"]),
        "entry_created_at": row["entry_created_at"],
        "entry_updated_at": row["entry_updated_at"],
    }


def get_lineage_registry_entry(db_path: str, typed_id: str) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        return get_registry_entry(conn, typed_id)


def list_registry_entries(
    conn: sqlite3.Connection,
    *,
    object_class: str | None = None,
    lifecycle_state: str | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    query = """
    SELECT
        typed_id,
        object_class,
        id_family,
        lifecycle_state,
        direct_parent_map_json,
        manifest_version,
        fingerprint_map_json,
        summary_json,
        runtime_json,
        entry_created_at,
        entry_updated_at
    FROM registry_entries
    WHERE 1 = 1
    """
    params: list[Any] = []
    if object_class is not None:
        query += " AND object_class = ?"
        params.append(object_class)
    if lifecycle_state is not None:
        query += " AND lifecycle_state = ?"
        params.append(lifecycle_state)
    query += " ORDER BY typed_id ASC"
    if limit is not None:
        query += " LIMIT ?"
        params.append(limit)
    rows = conn.execute(query, tuple(params)).fetchall()
    return [
        {
            "typed_id": row["typed_id"],
            "object_class": row["object_class"],
            "id_family": row["id_family"],
            "lifecycle_state": row["lifecycle_state"],
            "direct_parent_map": json.loads(row["direct_parent_map_json"]),
            "manifest_version": row["manifest_version"],
            "fingerprint_map": json.loads(row["fingerprint_map_json"]),
            "summary": json.loads(row["summary_json"]),
            "runtime": json.loads(row["runtime_json"]),
            "entry_created_at": row["entry_created_at"],
            "entry_updated_at": row["entry_updated_at"],
        }
        for row in rows
    ]


def list_lineage_registry_entries(
    db_path: str,
    *,
    object_class: str | None = None,
    lifecycle_state: str | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        return list_registry_entries(
            conn,
            object_class=object_class,
            lifecycle_state=lifecycle_state,
            limit=limit,
        )


def list_parent_edges(conn: sqlite3.Connection, child_typed_id: str) -> list[dict[str, str]]:
    rows = conn.execute(
        """
        SELECT child_typed_id, parent_role, parent_typed_id
        FROM parent_edges
        WHERE child_typed_id = ?
        ORDER BY parent_role ASC
        """,
        (child_typed_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def list_lineage_parents(db_path: str, child_typed_id: str) -> list[dict[str, str]]:
    with get_connection(db_path) as conn:
        return list_parent_edges(conn, child_typed_id)


def list_lineage_children(
    db_path: str,
    parent_typed_id: str,
    *,
    child_object_class: str | None = None,
) -> list[dict[str, str]]:
    query = """
    SELECT parent_edges.child_typed_id, parent_edges.parent_role, parent_edges.parent_typed_id
    FROM parent_edges
    JOIN registry_entries
      ON registry_entries.typed_id = parent_edges.child_typed_id
    WHERE parent_edges.parent_typed_id = ?
    """
    params: list[str] = [parent_typed_id]
    if child_object_class is not None:
        query += " AND registry_entries.object_class = ?"
        params.append(child_object_class)
    query += " ORDER BY parent_edges.child_typed_id ASC, parent_edges.parent_role ASC"

    with get_connection(db_path) as conn:
        rows = conn.execute(query, tuple(params)).fetchall()
    return [dict(row) for row in rows]


def list_materialization_records(conn: sqlite3.Connection, typed_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT
            typed_id,
            materialization_state,
            storage_references_json,
            materialized_at,
            producer_run_id,
            code_version,
            environment_reference
        FROM materialization_records
        WHERE typed_id = ?
        ORDER BY materialized_at DESC, id DESC
        """,
        (typed_id,),
    ).fetchall()
    return [
        {
            "typed_id": row["typed_id"],
            "materialization_state": row["materialization_state"],
            "storage_references": json.loads(row["storage_references_json"]),
            "materialized_at": row["materialized_at"],
            "producer_run_id": row["producer_run_id"],
            "code_version": row["code_version"],
            "environment_reference": row["environment_reference"],
        }
        for row in rows
    ]


def list_lineage_materializations(db_path: str, typed_id: str) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        return list_materialization_records(conn, typed_id)


def _upsert_registry_entry(
    conn: sqlite3.Connection,
    *,
    typed_id: str,
    object_class: str,
    id_family: str,
    lifecycle_state: str,
    direct_parent_map: dict[str, str],
    manifest_version: str,
    fingerprint_map: dict[str, Any],
    summary: dict[str, Any],
    runtime: dict[str, Any],
    timestamp: str,
) -> None:
    existing = conn.execute(
        "SELECT typed_id FROM registry_entries WHERE typed_id = ?",
        (typed_id,),
    ).fetchone()
    if existing is None:
        conn.execute(
            """
            INSERT INTO registry_entries (
                typed_id,
                object_class,
                id_family,
                lifecycle_state,
                direct_parent_map_json,
                manifest_version,
                fingerprint_map_json,
                summary_json,
                runtime_json,
                entry_created_at,
                entry_updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                typed_id,
                object_class,
                id_family,
                lifecycle_state,
                _json(direct_parent_map),
                manifest_version,
                _json(fingerprint_map),
                _json(summary),
                _json(runtime),
                timestamp,
                timestamp,
            ),
        )
        return

    conn.execute(
        """
        UPDATE registry_entries
        SET
            object_class = ?,
            id_family = ?,
            lifecycle_state = ?,
            direct_parent_map_json = ?,
            manifest_version = ?,
            fingerprint_map_json = ?,
            summary_json = ?,
            runtime_json = ?,
            entry_updated_at = ?
        WHERE typed_id = ?
        """,
        (
            object_class,
            id_family,
            lifecycle_state,
            _json(direct_parent_map),
            manifest_version,
            _json(fingerprint_map),
            _json(summary),
            _json(runtime),
            timestamp,
            typed_id,
        ),
    )


def _replace_parent_edges(
    conn: sqlite3.Connection,
    *,
    typed_id: str,
    direct_parent_map: dict[str, str],
) -> None:
    conn.execute("DELETE FROM parent_edges WHERE child_typed_id = ?", (typed_id,))
    for parent_role, parent_typed_id in sorted(direct_parent_map.items()):
        conn.execute(
            """
            INSERT INTO parent_edges (child_typed_id, parent_role, parent_typed_id)
            VALUES (?, ?, ?)
            """,
            (typed_id, parent_role, parent_typed_id),
        )


def _insert_materialization_record(
    conn: sqlite3.Connection,
    *,
    typed_id: str,
    materialization_state: str,
    storage_references: dict[str, Any],
    materialized_at: str,
    producer_run_id: str | None,
    code_version: str | None,
    environment_reference: str | None,
) -> None:
    conn.execute(
        """
        INSERT INTO materialization_records (
            typed_id,
            materialization_state,
            storage_references_json,
            materialized_at,
            producer_run_id,
            code_version,
            environment_reference
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            typed_id,
            materialization_state,
            _json(storage_references),
            materialized_at,
            producer_run_id,
            code_version,
            environment_reference,
        ),
    )


def _build_import_run_id(import_batch_id: str) -> str:
    return f"irun_{hashlib.sha256(import_batch_id.encode('utf-8')).hexdigest()}"


def _json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


__all__ = [
    "get_registry_entry",
    "get_lineage_registry_entry",
    "list_registry_entries",
    "list_lineage_registry_entries",
    "list_materialization_records",
    "list_lineage_children",
    "list_lineage_materializations",
    "list_lineage_parents",
    "list_parent_edges",
    "register_canonical_bar_set",
    "register_canonical_bar_spec",
    "register_execution_run",
    "register_import_run_finished",
    "register_import_run_materialization",
    "register_import_run_started",
    "register_model_artifact",
    "register_prediction_artifact",
    "register_prediction_run",
    "register_prediction_spec",
    "register_raw_market_data_batch",
    "register_rejected_raw_row_log",
    "register_simulation_run",
    "register_simulation_spec",
    "register_training_run",
    "register_training_spec",
]
