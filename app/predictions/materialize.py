from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.dataset_builder import get_dataset_fold_memberships, get_dataset_row
from app.dataset_builder.artifact_models import DatasetFoldMembership, DatasetRow
from app.db.connection import get_connection
from app.market_data.lineage_registry import (
    register_prediction_artifact,
    register_prediction_run,
    register_prediction_spec,
)
from app.predictions.artifacts import (
    build_prediction_run_content_hash,
    write_prediction_artifact,
    write_prediction_run_artifact,
)
from app.predictions.ids import build_prediction_run_id
from app.predictions.prediction_spec import PredictionSpec, get_default_prediction_spec, get_prediction_spec
from app.predictions.serialization import canonicalize_prediction_float
from app.training import get_model_artifact


def run_prediction(
    *,
    db_path: str,
    model_artifact_id: str,
    dataset_build_id: str,
    prediction_spec_id: str | None = None,
) -> dict[str, Any]:
    prediction_spec = get_default_prediction_spec() if prediction_spec_id is None else get_prediction_spec(prediction_spec_id)
    model_artifact = get_model_artifact(db_path, model_artifact_id)
    if model_artifact is None:
        raise KeyError(f"unknown model_artifact_id: {model_artifact_id}")
    prediction_run_id = build_prediction_run_id()
    run_started_at = _utc_now()
    selector = prediction_spec.payload["input_row_selector"]
    selected_fold_list = list(selector["fold_ids"])
    selected_split_list = list(selector["split_names"])
    memberships = _load_selected_memberships(
        db_path=db_path,
        dataset_build_id=dataset_build_id,
        selected_fold_list=selected_fold_list,
        selected_split_list=selected_split_list,
    )
    feature_column_list = list(model_artifact.feature_column_list)
    _validate_feature_resolution(feature_column_list)

    semantic_row_payloads = [
        _score_membership(
            db_path=db_path,
            membership=membership,
            dataset_build_id=dataset_build_id,
            model_artifact=model_artifact,
            feature_column_list=feature_column_list,
        )
        for membership in memberships
    ]
    excluded_membership_count_total = 0
    excluded_membership_count_by_reason: dict[str, int] = {}
    prediction_artifact = write_prediction_artifact(
        db_path=db_path,
        prediction_run_id=prediction_run_id,
        model_artifact_id=model_artifact.model_artifact_id,
        training_run_id=model_artifact.training_run_id,
        dataset_build_id=dataset_build_id,
        prediction_spec_id=prediction_spec.prediction_spec_id,
        prediction_spec_version=prediction_spec.version,
        model_role=model_artifact.model_role,
        input_membership_selector=selector,
        feature_column_list=feature_column_list,
        output_column_list=list(prediction_spec.output_column_list),
        class_ordering=None,
        missing_input_policy=prediction_spec.payload["missing_input_policy"],
        deployability_policy=prediction_spec.payload["deployability_policy"],
        determinism_mode=prediction_spec.payload["determinism_mode"],
        excluded_membership_count_total=excluded_membership_count_total,
        excluded_membership_count_by_reason=excluded_membership_count_by_reason,
        semantic_row_payloads=semantic_row_payloads,
    )
    run_completed_at = _utc_now()
    run_manifest = {
        "artifact_type": "prediction_run",
        "prediction_run_id": prediction_run_id,
        "model_artifact_id": model_artifact.model_artifact_id,
        "dataset_build_id": dataset_build_id,
        "prediction_spec_id": prediction_spec.prediction_spec_id,
        "prediction_spec_version": prediction_spec.version,
        "selected_fold_list": selected_fold_list,
        "selected_split_list": selected_split_list,
        "feature_column_list": feature_column_list,
        "output_column_list": list(prediction_spec.output_column_list),
        "row_count_by_fold_and_split": prediction_artifact["manifest"]["row_count_by_fold_and_split"],
        "excluded_membership_count_total": excluded_membership_count_total,
        "excluded_membership_count_by_reason": excluded_membership_count_by_reason,
        "prediction_artifact_ids": [prediction_artifact["prediction_artifact_id"]],
        "content_hash": build_prediction_run_content_hash(
            model_artifact_id=model_artifact.model_artifact_id,
            dataset_build_id=dataset_build_id,
            prediction_spec_id=prediction_spec.prediction_spec_id,
            selected_fold_list=selected_fold_list,
            selected_split_list=selected_split_list,
            feature_column_list=feature_column_list,
            output_column_list=list(prediction_spec.output_column_list),
            row_count_by_fold_and_split=prediction_artifact["manifest"]["row_count_by_fold_and_split"],
            excluded_membership_count_total=excluded_membership_count_total,
            excluded_membership_count_by_reason=excluded_membership_count_by_reason,
            prediction_artifact_content_hashes=[prediction_artifact["content_hash"]],
        ),
        "code_version": None,
        "environment_reference": None,
        "run_started_at": run_started_at,
        "run_completed_at": run_completed_at,
    }
    prediction_run = write_prediction_run_artifact(db_path=db_path, manifest=run_manifest)

    with get_connection(db_path) as conn:
        _persist_prediction_run(conn, prediction_run["manifest"])
        _persist_prediction_artifact(conn, prediction_artifact["manifest"])
        _persist_prediction_rows(conn, prediction_artifact["stored_rows"])
        register_prediction_spec(
            conn,
            prediction_spec_id=prediction_spec.prediction_spec_id,
            version=prediction_spec.version,
            content_hash=prediction_spec.content_hash,
            registered_at=run_started_at,
        )
        register_prediction_run(
            conn,
            manifest=prediction_run["manifest"],
            materialized_at=run_completed_at,
            manifest_path=prediction_run["manifest_path"],
        )
        register_prediction_artifact(
            conn,
            manifest=prediction_artifact["manifest"],
            materialized_at=prediction_artifact["manifest"]["created_at"],
            manifest_path=prediction_artifact["manifest_path"],
            rows_path=prediction_artifact["rows_path"],
        )
        conn.commit()

    return {
        "prediction_run_id": prediction_run_id,
        "prediction_spec_id": prediction_spec.prediction_spec_id,
        "prediction_artifact_id": prediction_artifact["prediction_artifact_id"],
        "content_hash": prediction_artifact["content_hash"],
    }


def _load_selected_memberships(
    *,
    db_path: str,
    dataset_build_id: str,
    selected_fold_list: list[str],
    selected_split_list: list[str],
) -> list[DatasetFoldMembership]:
    memberships: list[DatasetFoldMembership] = []
    for fold_id in selected_fold_list:
        for split_name in selected_split_list:
            memberships.extend(
                get_dataset_fold_memberships(
                    db_path,
                    dataset_build_id,
                    fold_id=fold_id,
                    split_name=split_name,
                )
            )
    memberships.sort(key=lambda membership: (membership.fold_id, membership.split_name, membership.as_of_ts, membership.ticker, membership.observation_id))
    return memberships


def _validate_feature_resolution(feature_column_list: list[str]) -> None:
    if not feature_column_list:
        raise ValueError("prediction requires at least one feature column")
    if any(not column_name.startswith("f__") for column_name in feature_column_list):
        raise ValueError("prediction feature resolution may not include non-feature columns")
    if any(column_name.startswith("y__") for column_name in feature_column_list):
        raise ValueError("prediction feature resolution may not include label columns")


def _score_membership(
    *,
    db_path: str,
    membership: DatasetFoldMembership,
    dataset_build_id: str,
    model_artifact,
    feature_column_list: list[str],
) -> dict[str, object]:
    dataset_row = get_dataset_row(db_path, dataset_build_id, membership.observation_id)
    if dataset_row is None:
        raise ValueError(f"missing dataset row for selected observation_id: {membership.observation_id}")
    model_payload = _read_model_payload(db_path, model_artifact.model_artifact_id)
    if tuple(model_payload["feature_column_list"]) != tuple(feature_column_list):
        raise ValueError("model payload feature_column_list does not match manifest feature_column_list")
    prediction_value = _predict(dataset_row, feature_column_list, model_payload)
    return {
        "model_artifact_id": model_artifact.model_artifact_id,
        "training_run_id": model_artifact.training_run_id,
        "dataset_build_id": dataset_build_id,
        "observation_id": membership.observation_id,
        "fold_id": membership.fold_id,
        "split_name": membership.split_name,
        "ticker": membership.ticker,
        "timeframe": membership.timeframe,
        "as_of_ts": membership.as_of_ts,
        "prediction_available_ts": membership.as_of_ts,
        "pred__forward_return_5": canonicalize_prediction_float(prediction_value),
    }


def _predict(dataset_row: DatasetRow, feature_column_list: list[str], model_payload: dict[str, object]) -> float:
    prediction = float(model_payload["intercept"])
    for coefficient, column_name in zip(model_payload["coefficients"], feature_column_list, strict=True):
        prediction += float(coefficient) * float(getattr(dataset_row, column_name))
    return prediction


def _read_model_payload(db_path: str, model_artifact_id: str) -> dict[str, Any]:
    path = Path(db_path).resolve().parent / "training_artifacts" / "model_artifacts" / model_artifact_id / "model.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _persist_prediction_run(conn, manifest: dict[str, object]) -> None:
    conn.execute(
        """
        INSERT INTO prediction_runs (
            prediction_run_id,
            model_artifact_id,
            dataset_build_id,
            prediction_spec_id,
            prediction_spec_version,
            selected_fold_list_json,
            selected_split_list_json,
            feature_column_list_json,
            output_column_list_json,
            row_count_by_fold_and_split_json,
            excluded_membership_count_total,
            excluded_membership_count_by_reason_json,
            prediction_artifact_ids_json,
            content_hash,
            code_version,
            environment_reference,
            run_started_at,
            run_completed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            manifest["prediction_run_id"],
            manifest["model_artifact_id"],
            manifest["dataset_build_id"],
            manifest["prediction_spec_id"],
            manifest["prediction_spec_version"],
            json.dumps(manifest["selected_fold_list"], sort_keys=True),
            json.dumps(manifest["selected_split_list"], sort_keys=True),
            json.dumps(manifest["feature_column_list"], sort_keys=True),
            json.dumps(manifest["output_column_list"], sort_keys=True),
            json.dumps(manifest["row_count_by_fold_and_split"], sort_keys=True),
            manifest["excluded_membership_count_total"],
            json.dumps(manifest["excluded_membership_count_by_reason"], sort_keys=True),
            json.dumps(manifest["prediction_artifact_ids"], sort_keys=True),
            manifest["content_hash"],
            manifest["code_version"],
            manifest["environment_reference"],
            manifest["run_started_at"],
            manifest["run_completed_at"],
        ),
    )


def _persist_prediction_artifact(conn, manifest: dict[str, object]) -> None:
    conn.execute(
        """
        INSERT INTO prediction_artifacts (
            prediction_artifact_id,
            prediction_run_id,
            model_artifact_id,
            training_run_id,
            dataset_build_id,
            prediction_spec_id,
            prediction_spec_version,
            model_role,
            input_membership_selector_json,
            feature_column_list_json,
            output_column_list_json,
            class_ordering,
            missing_input_policy,
            deployability_policy,
            determinism_mode,
            row_count_total,
            row_count_by_fold_and_split_json,
            excluded_membership_count_total,
            excluded_membership_count_by_reason_json,
            content_hash,
            created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            manifest["prediction_artifact_id"],
            manifest["prediction_run_id"],
            manifest["model_artifact_id"],
            manifest["training_run_id"],
            manifest["dataset_build_id"],
            manifest["prediction_spec_id"],
            manifest["prediction_spec_version"],
            manifest["model_role"],
            json.dumps(manifest["input_membership_selector"], sort_keys=True),
            json.dumps(manifest["feature_column_list"], sort_keys=True),
            json.dumps(manifest["output_column_list"], sort_keys=True),
            manifest["class_ordering"],
            manifest["missing_input_policy"],
            manifest["deployability_policy"],
            manifest["determinism_mode"],
            manifest["row_count_total"],
            json.dumps(manifest["row_count_by_fold_and_split"], sort_keys=True),
            manifest["excluded_membership_count_total"],
            json.dumps(manifest["excluded_membership_count_by_reason"], sort_keys=True),
            manifest["content_hash"],
            manifest["created_at"],
        ),
    )


def _persist_prediction_rows(conn, stored_rows: list[dict[str, object]]) -> None:
    for row in stored_rows:
        conn.execute(
            """
            INSERT INTO prediction_rows (
                prediction_artifact_id,
                prediction_run_id,
                model_artifact_id,
                training_run_id,
                dataset_build_id,
                observation_id,
                fold_id,
                split_name,
                ticker,
                timeframe,
                as_of_ts,
                prediction_available_ts,
                pred__forward_return_5
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["prediction_artifact_id"],
                row["prediction_run_id"],
                row["model_artifact_id"],
                row["training_run_id"],
                row["dataset_build_id"],
                row["observation_id"],
                row["fold_id"],
                row["split_name"],
                row["ticker"],
                row["timeframe"],
                row["as_of_ts"],
                row["prediction_available_ts"],
                float(row["pred__forward_return_5"]),
            ),
        )


def _utc_now() -> str:
    from app.training.artifacts import utc_now

    return utc_now()


__all__ = ["run_prediction"]
