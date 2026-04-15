from __future__ import annotations

import json
from typing import Any

from app.dataset_builder import get_dataset_rows_for_split
from app.dataset_builder.artifact_models import DatasetRow
from app.db.connection import get_connection
from app.training.artifacts import (
    build_model_artifact_hash,
    build_training_run_content_hash,
    utc_now,
    write_model_artifact,
    write_training_run_artifact,
)
from app.training.diagnostics import build_training_diagnostics
from app.training.ids import build_model_artifact_id, build_training_run_id
from app.training.serialization import canonicalize_training_float
from app.training.training_spec import TrainingSpec, get_default_training_spec, get_training_spec
from app.lineage import (
    register_model_artifact,
    register_training_run,
    register_training_spec,
)


def run_training(
    *,
    db_path: str,
    dataset_build_id: str,
    training_spec_id: str | None = None,
    training_spec: TrainingSpec | None = None,
    fold_id: str | None = None,
) -> dict[str, Any]:
    if training_spec is not None and training_spec_id is not None:
        raise ValueError("training_spec and training_spec_id are mutually exclusive")
    training_spec = (
        training_spec
        if training_spec is not None
        else (get_default_training_spec() if training_spec_id is None else get_training_spec(training_spec_id))
    )
    training_run_id = build_training_run_id()
    run_started_at = utc_now()
    fit_split_names = list(training_spec.payload["fit_split_names"])
    report_split_names = list(training_spec.payload["report_split_names"])
    resolved_fold_id = "fold_000" if fold_id is None else fold_id

    train_rows = _load_dataset_rows(db_path=db_path, dataset_build_id=dataset_build_id, fold_id=resolved_fold_id, split_name="train")
    test_rows = _load_dataset_rows(db_path=db_path, dataset_build_id=dataset_build_id, fold_id=resolved_fold_id, split_name="test")
    if not train_rows:
        raise ValueError("training run requires at least one train row")
    if not test_rows:
        raise ValueError("training run requires at least one test row")

    feature_column_list = list(training_spec.feature_column_list)
    target_column_list = list(training_spec.target_column_list)
    _validate_required_columns(train_rows + test_rows, feature_column_list + target_column_list)

    model_state = _fit_ols_closed_form(train_rows, feature_column_list, target_column_list[0], fit_intercept=True)
    diagnostics_payload = build_training_diagnostics(
        rows=train_rows,
        feature_column_list=feature_column_list,
        target_column=target_column_list[0],
    )
    metrics_payload = _build_metrics_payload(
        training_run_id=training_run_id,
        fold_id=resolved_fold_id,
        feature_column_list=feature_column_list,
        target_column=target_column_list[0],
        train_rows=train_rows,
        test_rows=test_rows,
        model_state=model_state,
    )
    row_count_by_fold_and_split = {
        resolved_fold_id: {
            "train": len(train_rows),
            "test": len(test_rows),
        }
    }
    dropped_row_count_by_fold_and_reason = {resolved_fold_id: {}}

    model_payload = {
        "model_family": training_spec.payload["model_family"],
        "implementation_library": training_spec.payload["implementation_library"],
        "estimator_class": training_spec.payload["estimator_class"],
        "fit_intercept": True,
        "intercept": canonicalize_training_float(model_state["intercept"]),
        "coefficients": [canonicalize_training_float(value) for value in model_state["coefficients"]],
        "feature_column_list": feature_column_list,
        "target_column_list": target_column_list,
    }
    artifact_hash = build_model_artifact_hash(model_payload)
    model_artifact_id = build_model_artifact_id(
        training_run_id=training_run_id,
        fold_id=resolved_fold_id,
        model_role="fold_model",
        artifact_hash=artifact_hash,
    )
    created_at = utc_now()
    model_manifest = {
        "artifact_type": "model_artifact",
        "model_artifact_id": model_artifact_id,
        "training_run_id": training_run_id,
        "dataset_build_id": dataset_build_id,
        "training_spec_id": training_spec.training_spec_id,
        "fold_id": resolved_fold_id,
        "model_role": "fold_model",
        "target_column_list": target_column_list,
        "feature_column_list": feature_column_list,
        "artifact_format": training_spec.payload["required_model_artifact_format"],
        "artifact_hash": artifact_hash,
        "fitted_transform_chain": [],
        "selected_hyperparameters": {"fit_intercept": True},
        "fit_split_names": fit_split_names,
        "selection_metric_value": None,
        "created_at": created_at,
    }
    model_artifact = write_model_artifact(
        db_path=db_path,
        manifest=model_manifest,
        model_payload=model_payload,
    )

    run_completed_at = utc_now()
    run_manifest = {
        "artifact_type": "training_run",
        "training_run_id": training_run_id,
        "dataset_build_id": dataset_build_id,
        "training_spec_id": training_spec.training_spec_id,
        "training_spec_version": training_spec.version,
        "executed_fold_list": [resolved_fold_id],
        "target_column_list": target_column_list,
        "feature_column_list": feature_column_list,
        "sample_weight_column": training_spec.payload["sample_weight_column"],
        "group_column": training_spec.payload["group_id_column"],
        "algorithm_family": training_spec.payload["objective_family"],
        "implementation_library": training_spec.payload["implementation_library"],
        "implementation_version": "v1",
        "fold_execution_mode": training_spec.payload["fold_execution_mode"],
        "refit_policy": training_spec.payload["final_refit_policy"],
        "random_seed_policy": training_spec.payload["random_seed_policy"],
        "determinism_mode": training_spec.payload["determinism_mode"],
        "train_transform_chain": training_spec.payload["train_transform_chain"],
        "selection_metric": training_spec.payload["primary_selection_metric"],
        "metric_list": training_spec.payload["metric_list"],
        "row_count_by_fold_and_split": row_count_by_fold_and_split,
        "dropped_row_count_by_fold_and_reason": dropped_row_count_by_fold_and_reason,
        "model_artifact_ids": [model_artifact_id],
        "code_version": None,
        "environment_reference": None,
        "hardware_profile": None,
        "run_started_at": run_started_at,
        "run_completed_at": run_completed_at,
        "diagnostics_path": "diagnostics.json",
    }
    run_manifest["content_hash"] = build_training_run_content_hash(
        dataset_build_id=dataset_build_id,
        training_spec_id=training_spec.training_spec_id,
        executed_fold_list=run_manifest["executed_fold_list"],
        target_column_list=target_column_list,
        feature_column_list=feature_column_list,
        algorithm_family=run_manifest["algorithm_family"],
        implementation_library=run_manifest["implementation_library"],
        implementation_version=run_manifest["implementation_version"],
        fold_execution_mode=run_manifest["fold_execution_mode"],
        refit_policy=run_manifest["refit_policy"],
        random_seed_policy=run_manifest["random_seed_policy"],
        determinism_mode=run_manifest["determinism_mode"],
        train_transform_chain=run_manifest["train_transform_chain"],
        selection_metric=run_manifest["selection_metric"],
        metric_list=run_manifest["metric_list"],
        row_count_by_fold_and_split=row_count_by_fold_and_split,
        dropped_row_count_by_fold_and_reason=dropped_row_count_by_fold_and_reason,
        model_artifact_ids=[model_artifact_id],
        metrics_payload=metrics_payload,
        diagnostics_payload=diagnostics_payload,
    )
    training_run = write_training_run_artifact(
        db_path=db_path,
        manifest=run_manifest,
        metrics_payload=metrics_payload,
        diagnostics_payload=diagnostics_payload,
    )

    with get_connection(db_path) as conn:
        _persist_training_run(conn, training_run["manifest"])
        _persist_training_metrics(conn, metrics_payload)
        _persist_model_artifact(conn, model_artifact["manifest"])
        register_training_spec(
            conn,
            training_spec_id=training_spec.training_spec_id,
            version=training_spec.version,
            content_hash=training_spec.content_hash,
            registered_at=run_started_at,
        )
        register_training_run(
            conn,
            manifest=training_run["manifest"],
            materialized_at=run_completed_at,
            manifest_path=training_run["manifest_path"],
            metrics_path=training_run["metrics_path"],
            diagnostics_path=training_run["diagnostics_path"],
        )
        register_model_artifact(
            conn,
            manifest=model_artifact["manifest"],
            materialized_at=created_at,
            manifest_path=model_artifact["manifest_path"],
            model_path=model_artifact["model_path"],
        )
        conn.commit()

    return {
        "training_run_id": training_run_id,
        "training_spec_id": training_spec.training_spec_id,
        "model_artifact_id": model_artifact_id,
        "content_hash": training_run["manifest"]["content_hash"],
    }


def _load_dataset_rows(
    *,
    db_path: str,
    dataset_build_id: str,
    fold_id: str,
    split_name: str,
) -> list[DatasetRow]:
    return get_dataset_rows_for_split(
        db_path=db_path,
        dataset_build_id=dataset_build_id,
        fold_id=fold_id,
        split_name=split_name,
    )


def _validate_required_columns(rows: list[DatasetRow], required_columns: list[str]) -> None:
    for row in rows:
        for column_name in required_columns:
            if getattr(row, column_name) is None:
                raise ValueError(f"required training column is null: {column_name}")


def _fit_ols_closed_form(
    rows: list[DatasetRow],
    feature_column_list: list[str],
    target_column: str,
    *,
    fit_intercept: bool,
) -> dict[str, object]:
    if len(rows) == 1:
        x_values = [float(getattr(rows[0], column_name)) for column_name in feature_column_list]
        y_value = float(getattr(rows[0], target_column))
        augmented = ([1.0] + x_values) if fit_intercept else list(x_values)
        norm_squared = sum(value * value for value in augmented)
        if norm_squared == 0:
            raise ValueError("training design row cannot be all zeros")
        beta = [(y_value * value) / norm_squared for value in augmented]
        intercept = beta[0] if fit_intercept else 0.0
        coefficients = beta[1:] if fit_intercept else beta
        return {"intercept": intercept, "coefficients": coefficients}

    x_matrix = [[float(getattr(row, column_name)) for column_name in feature_column_list] for row in rows]
    if fit_intercept:
        x_matrix = [[1.0] + values for values in x_matrix]
    y_vector = [float(getattr(row, target_column)) for row in rows]
    beta = _solve_normal_equations(x_matrix, y_vector)
    intercept = beta[0] if fit_intercept else 0.0
    coefficients = beta[1:] if fit_intercept else beta
    return {"intercept": intercept, "coefficients": coefficients}


def _solve_normal_equations(x_matrix: list[list[float]], y_vector: list[float]) -> list[float]:
    dimension = len(x_matrix[0])
    xtx = [[0.0 for _ in range(dimension)] for _ in range(dimension)]
    xty = [0.0 for _ in range(dimension)]
    for row, y_value in zip(x_matrix, y_vector, strict=True):
        for i in range(dimension):
            xty[i] += row[i] * y_value
            for j in range(dimension):
                xtx[i][j] += row[i] * row[j]

    augmented = [xtx_row + [xty_value] for xtx_row, xty_value in zip(xtx, xty, strict=True)]
    for pivot_index in range(dimension):
        pivot_row = max(range(pivot_index, dimension), key=lambda row_index: abs(augmented[row_index][pivot_index]))
        if abs(augmented[pivot_row][pivot_index]) <= 1e-12:
            raise ValueError("training design matrix is singular for ols_closed_form_v1")
        augmented[pivot_index], augmented[pivot_row] = augmented[pivot_row], augmented[pivot_index]
        pivot_value = augmented[pivot_index][pivot_index]
        for column_index in range(pivot_index, dimension + 1):
            augmented[pivot_index][column_index] /= pivot_value
        for row_index in range(dimension):
            if row_index == pivot_index:
                continue
            factor = augmented[row_index][pivot_index]
            for column_index in range(pivot_index, dimension + 1):
                augmented[row_index][column_index] -= factor * augmented[pivot_index][column_index]
    return [augmented[row_index][dimension] for row_index in range(dimension)]


def _predict(row: DatasetRow, feature_column_list: list[str], model_state: dict[str, object]) -> float:
    prediction = float(model_state["intercept"])
    for coefficient, column_name in zip(model_state["coefficients"], feature_column_list, strict=True):
        prediction += float(coefficient) * float(getattr(row, column_name))
    return prediction


def _build_metrics_payload(
    *,
    training_run_id: str,
    fold_id: str,
    feature_column_list: list[str],
    target_column: str,
    train_rows: list[DatasetRow],
    test_rows: list[DatasetRow],
    model_state: dict[str, object],
) -> list[dict[str, object]]:
    payload: list[dict[str, object]] = []
    for split_name, rows in (("train", train_rows), ("test", test_rows)):
        targets = [float(getattr(row, target_column)) for row in rows]
        predictions = [_predict(row, feature_column_list, model_state) for row in rows]
        metrics = {
            "mae": sum(abs(target - prediction) for target, prediction in zip(targets, predictions, strict=True)) / len(rows),
            "mse": sum((target - prediction) ** 2 for target, prediction in zip(targets, predictions, strict=True)) / len(rows),
        }
        for metric_name, metric_value in metrics.items():
            normalized_metric_value = 0.0 if abs(metric_value) <= 1e-15 else float(metric_value)
            payload.append(
                {
                    "training_run_id": training_run_id,
                    "fold_id": fold_id,
                    "split_name": split_name,
                    "metric_name": metric_name,
                    "metric_value": normalized_metric_value,
                }
            )
    return payload


def _persist_training_run(conn, manifest: dict[str, object]) -> None:
    conn.execute(
        """
        INSERT INTO training_runs (
            training_run_id,
            dataset_build_id,
            training_spec_id,
            training_spec_version,
            executed_fold_list_json,
            target_column_list_json,
            feature_column_list_json,
            sample_weight_column,
            group_column,
            algorithm_family,
            implementation_library,
            implementation_version,
            fold_execution_mode,
            refit_policy,
            random_seed_policy,
            determinism_mode,
            train_transform_chain_json,
            selection_metric,
            metric_list_json,
            row_count_by_fold_and_split_json,
            dropped_row_count_by_fold_and_reason_json,
            model_artifact_ids_json,
            content_hash,
            code_version,
            environment_reference,
            hardware_profile,
            run_started_at,
            run_completed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            manifest["training_run_id"],
            manifest["dataset_build_id"],
            manifest["training_spec_id"],
            manifest["training_spec_version"],
            json.dumps(manifest["executed_fold_list"], sort_keys=True),
            json.dumps(manifest["target_column_list"], sort_keys=True),
            json.dumps(manifest["feature_column_list"], sort_keys=True),
            manifest["sample_weight_column"],
            manifest["group_column"],
            manifest["algorithm_family"],
            manifest["implementation_library"],
            manifest["implementation_version"],
            manifest["fold_execution_mode"],
            manifest["refit_policy"],
            manifest["random_seed_policy"],
            manifest["determinism_mode"],
            json.dumps(manifest["train_transform_chain"], sort_keys=True),
            manifest["selection_metric"],
            json.dumps(manifest["metric_list"], sort_keys=True),
            json.dumps(manifest["row_count_by_fold_and_split"], sort_keys=True),
            json.dumps(manifest["dropped_row_count_by_fold_and_reason"], sort_keys=True),
            json.dumps(manifest["model_artifact_ids"], sort_keys=True),
            manifest["content_hash"],
            manifest["code_version"],
            manifest["environment_reference"],
            manifest["hardware_profile"],
            manifest["run_started_at"],
            manifest["run_completed_at"],
        ),
    )


def _persist_training_metrics(conn, metrics_payload: list[dict[str, object]]) -> None:
    for metric in metrics_payload:
        conn.execute(
            """
            INSERT INTO training_metrics (
                training_run_id,
                fold_id,
                split_name,
                metric_name,
                metric_value
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (
                metric["training_run_id"],
                metric["fold_id"],
                metric["split_name"],
                metric["metric_name"],
                metric["metric_value"],
            ),
        )


def _persist_model_artifact(conn, manifest: dict[str, object]) -> None:
    conn.execute(
        """
        INSERT INTO model_artifacts (
            model_artifact_id,
            training_run_id,
            dataset_build_id,
            training_spec_id,
            fold_id,
            model_role,
            target_column_list_json,
            feature_column_list_json,
            artifact_format,
            artifact_hash,
            fitted_transform_chain_json,
            selected_hyperparameters_json,
            fit_split_names_json,
            selection_metric_value,
            created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            manifest["model_artifact_id"],
            manifest["training_run_id"],
            manifest["dataset_build_id"],
            manifest["training_spec_id"],
            manifest["fold_id"],
            manifest["model_role"],
            json.dumps(manifest["target_column_list"], sort_keys=True),
            json.dumps(manifest["feature_column_list"], sort_keys=True),
            manifest["artifact_format"],
            manifest["artifact_hash"],
            json.dumps(manifest["fitted_transform_chain"], sort_keys=True),
            json.dumps(manifest["selected_hyperparameters"], sort_keys=True),
            json.dumps(manifest["fit_split_names"], sort_keys=True),
            manifest["selection_metric_value"],
            manifest["created_at"],
        ),
    )


__all__ = ["run_training"]
