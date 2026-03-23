from __future__ import annotations

import json
from pathlib import Path

from app.db.connection import get_connection
from app.market_data.lineage_registry import list_lineage_parents
from app.predictions.artifact_models import PredictionRunVerification
from app.predictions.artifacts import (
    build_prediction_artifact_content_hash,
    build_prediction_run_content_hash,
    get_prediction_artifact_manifest,
    get_prediction_run_manifest,
)
from app.predictions.ids import _validate_prefixed_id


def verify_prediction_run(db_path: str, prediction_run_id: str) -> PredictionRunVerification | None:
    _validate_prefixed_id(prediction_run_id, "prun_", "prediction_run_id")
    try:
        run_manifest = get_prediction_run_manifest(db_path, prediction_run_id)
    except FileNotFoundError:
        return None
    issues: list[str] = []
    artifact_ids = list(run_manifest["prediction_artifact_ids"])
    artifact_manifests = [get_prediction_artifact_manifest(db_path, artifact_id) for artifact_id in artifact_ids]
    artifact_content_hashes = [manifest["content_hash"] for manifest in artifact_manifests]
    computed_run_hash = build_prediction_run_content_hash(
        model_artifact_id=run_manifest["model_artifact_id"],
        dataset_build_id=run_manifest["dataset_build_id"],
        prediction_spec_id=run_manifest["prediction_spec_id"],
        selected_fold_list=run_manifest["selected_fold_list"],
        selected_split_list=run_manifest["selected_split_list"],
        feature_column_list=run_manifest["feature_column_list"],
        output_column_list=run_manifest["output_column_list"],
        row_count_by_fold_and_split=run_manifest["row_count_by_fold_and_split"],
        excluded_membership_count_total=run_manifest["excluded_membership_count_total"],
        excluded_membership_count_by_reason=run_manifest["excluded_membership_count_by_reason"],
        prediction_artifact_content_hashes=artifact_content_hashes,
    )
    if computed_run_hash != run_manifest["content_hash"]:
        issues.append("prediction_run manifest content_hash does not match computed payload hash")

    run_parent_map = {item["parent_role"]: item["parent_typed_id"] for item in list_lineage_parents(db_path, prediction_run_id)}
    if run_parent_map.get("model_artifact_id") != run_manifest["model_artifact_id"]:
        issues.append("prediction run lineage model_artifact_id does not match manifest")
    if run_parent_map.get("dataset_build_id") != run_manifest["dataset_build_id"]:
        issues.append("prediction run lineage dataset_build_id does not match manifest")
    if run_parent_map.get("prediction_spec_id") != run_manifest["prediction_spec_id"]:
        issues.append("prediction run lineage prediction_spec_id does not match manifest")

    for artifact_manifest in artifact_manifests:
        if artifact_manifest["prediction_run_id"] != prediction_run_id:
            issues.append("prediction artifact prediction_run_id does not match requested prediction run")
            continue
        rows_payload = _read_rows_payload(db_path, artifact_manifest["prediction_artifact_id"])
        semantic_rows = [_to_semantic_row_payload(row) for row in rows_payload]
        computed_artifact_hash = build_prediction_artifact_content_hash(
            model_artifact_id=artifact_manifest["model_artifact_id"],
            training_run_id=artifact_manifest["training_run_id"],
            dataset_build_id=artifact_manifest["dataset_build_id"],
            prediction_spec_id=artifact_manifest["prediction_spec_id"],
            model_role=artifact_manifest["model_role"],
            input_membership_selector=artifact_manifest["input_membership_selector"],
            feature_column_list=artifact_manifest["feature_column_list"],
            output_column_list=artifact_manifest["output_column_list"],
            class_ordering=artifact_manifest["class_ordering"],
            missing_input_policy=artifact_manifest["missing_input_policy"],
            deployability_policy=artifact_manifest["deployability_policy"],
            determinism_mode=artifact_manifest["determinism_mode"],
            row_count_total=artifact_manifest["row_count_total"],
            row_count_by_fold_and_split=artifact_manifest["row_count_by_fold_and_split"],
            excluded_membership_count_total=artifact_manifest["excluded_membership_count_total"],
            excluded_membership_count_by_reason=artifact_manifest["excluded_membership_count_by_reason"],
            semantic_row_payloads=semantic_rows,
        )
        if computed_artifact_hash != artifact_manifest["content_hash"]:
            issues.append("prediction artifact payload does not match manifest content_hash")
        db_rows = _list_prediction_row_payloads_from_db(db_path, artifact_manifest["prediction_artifact_id"])
        if rows_payload != db_rows:
            issues.append("prediction rows payload does not match db prediction_rows")
        artifact_parent_map = {
            item["parent_role"]: item["parent_typed_id"]
            for item in list_lineage_parents(db_path, artifact_manifest["prediction_artifact_id"])
        }
        if artifact_parent_map.get("prediction_run_id") != prediction_run_id:
            issues.append("prediction artifact lineage prediction_run_id does not match manifest")

    return PredictionRunVerification(prediction_run_id=prediction_run_id, ok=not issues, issues=tuple(issues))


def _read_rows_payload(db_path: str, prediction_artifact_id: str) -> list[dict[str, object]]:
    path = (
        Path(db_path).resolve().parent
        / "prediction_artifacts"
        / "prediction_artifacts"
        / prediction_artifact_id
        / "rows.jsonl"
    )
    rows: list[dict[str, object]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line:
            rows.append(json.loads(line))
    return rows


def _list_prediction_row_payloads_from_db(db_path: str, prediction_artifact_id: str) -> list[dict[str, object]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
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
            FROM prediction_rows
            WHERE prediction_artifact_id = ?
            ORDER BY as_of_ts ASC, ticker ASC, observation_id ASC
            """,
            (prediction_artifact_id,),
        ).fetchall()
    payloads = []
    for row in rows:
        payload = dict(row)
        payload["pred__forward_return_5"] = f"{float(payload['pred__forward_return_5']):.12f}"
        payloads.append(payload)
    return payloads


def _to_semantic_row_payload(row: dict[str, object]) -> dict[str, object]:
    return {
        "model_artifact_id": row["model_artifact_id"],
        "training_run_id": row["training_run_id"],
        "dataset_build_id": row["dataset_build_id"],
        "observation_id": row["observation_id"],
        "fold_id": row["fold_id"],
        "split_name": row["split_name"],
        "ticker": row["ticker"],
        "timeframe": row["timeframe"],
        "as_of_ts": row["as_of_ts"],
        "prediction_available_ts": row["prediction_available_ts"],
        "pred__forward_return_5": row["pred__forward_return_5"],
    }


__all__ = ["verify_prediction_run"]

