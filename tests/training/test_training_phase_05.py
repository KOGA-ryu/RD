from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from app.dataset_builder import materialize_dataset_build
from app.feature_store import materialize_feature_set
from app.label_store import materialize_label_set
from app.market_data import get_import_run_summary, run_import
from app.training import (
    get_model_artifact,
    get_training_run,
    get_training_run_diagnostics_summary,
    get_training_run_metrics,
    get_training_spec,
    list_lineage_children,
    list_lineage_materializations,
    list_lineage_parents,
    list_model_artifacts_for_training_run,
    list_training_runs_for_dataset_build,
    list_training_runs_for_training_spec,
    run_training,
    verify_training_run,
)


def test_training_materializes_expected_run_artifact_and_metrics(tmp_path: Path) -> None:
    db_path, dataset_build_id = _build_dataset_parent(tmp_path)
    artifact = run_training(db_path=str(db_path), dataset_build_id=dataset_build_id)

    training_run = get_training_run(str(db_path), artifact["training_run_id"])
    model_artifact = get_model_artifact(str(db_path), artifact["model_artifact_id"])
    diagnostics = get_training_run_diagnostics_summary(str(db_path), artifact["training_run_id"])
    metrics = get_training_run_metrics(str(db_path), artifact["training_run_id"])

    assert training_run is not None
    assert model_artifact is not None
    assert diagnostics is not None
    assert training_run.training_spec_id == get_training_spec(training_run.training_spec_id).training_spec_id
    assert training_run.dataset_build_id == dataset_build_id
    assert training_run.executed_fold_list == ("fold_000",)
    assert training_run.selection_metric == "none"
    assert training_run.feature_column_list == (
        "f__close_lag_1",
        "f__close_lag_5",
        "f__return_1",
        "f__return_5",
        "f__rolling_mean_5",
        "f__rolling_std_5",
    )
    assert training_run.target_column_list == ("y__forward_return_5",)
    assert training_run.row_count_by_fold_and_split == {"fold_000": {"train": 1, "test": 1}}
    assert diagnostics.payload["basis"] == "train_split_design_matrix"
    assert diagnostics.payload["feature_matrix_shape"] == [1, 6]
    assert diagnostics.payload["target_vector_shape"] == [1]
    assert diagnostics.payload["rank_estimate"] == 1
    assert diagnostics.payload["low_rank_summary"] == {"rank_1": 1.0}
    assert len(diagnostics.payload["singular_values"]) == 1
    assert diagnostics.payload["gram_matrix_diagnostics"]["is_symmetric"] is True
    assert [metric.metric_name for metric in metrics] == ["mae", "mse", "mae", "mse"]
    assert [metric.split_name for metric in metrics] == ["test", "test", "train", "train"] or [metric.split_name for metric in metrics] == ["train", "train", "test", "test"]
    train_metrics = {(metric.split_name, metric.metric_name): metric.metric_value for metric in metrics}
    assert train_metrics[("train", "mae")] == 0.0
    assert train_metrics[("train", "mse")] == 0.0
    assert model_artifact.training_run_id == artifact["training_run_id"]
    assert model_artifact.dataset_build_id == dataset_build_id
    assert model_artifact.model_role == "fold_model"
    assert model_artifact.fit_split_names == ("train",)
    assert model_artifact.selection_metric_value is None


def test_training_rebuild_uses_distinct_run_identity_and_same_artifact_hash(tmp_path: Path) -> None:
    db_path, dataset_build_id = _build_dataset_parent(tmp_path)

    first = run_training(db_path=str(db_path), dataset_build_id=dataset_build_id)
    second = run_training(db_path=str(db_path), dataset_build_id=dataset_build_id)

    assert first["training_run_id"] != second["training_run_id"]
    first_model = get_model_artifact(str(db_path), first["model_artifact_id"])
    second_model = get_model_artifact(str(db_path), second["model_artifact_id"])
    assert first_model is not None
    assert second_model is not None
    assert first_model.artifact_hash == second_model.artifact_hash
    assert first_model.model_artifact_id != second_model.model_artifact_id


def test_training_registry_and_retrieval_surface_are_correct(tmp_path: Path) -> None:
    db_path, dataset_build_id = _build_dataset_parent(tmp_path)
    artifact = run_training(db_path=str(db_path), dataset_build_id=dataset_build_id)
    training_run = get_training_run(str(db_path), artifact["training_run_id"])
    assert training_run is not None

    parents = list_lineage_parents(str(db_path), artifact["training_run_id"])
    children = list_lineage_children(
        str(db_path),
        training_run.training_spec_id,
        child_object_class="training_run",
    )
    materializations = list_lineage_materializations(str(db_path), artifact["model_artifact_id"])
    by_dataset = list_training_runs_for_dataset_build(str(db_path), dataset_build_id)
    by_spec = list_training_runs_for_training_spec(str(db_path), training_run.training_spec_id)
    model_artifacts = list_model_artifacts_for_training_run(str(db_path), artifact["training_run_id"])

    assert parents == [
        {
            "child_typed_id": artifact["training_run_id"],
            "parent_role": "dataset_build_id",
            "parent_typed_id": dataset_build_id,
        },
        {
            "child_typed_id": artifact["training_run_id"],
            "parent_role": "training_spec_id",
            "parent_typed_id": training_run.training_spec_id,
        },
    ]
    assert children == [
        {
            "child_typed_id": artifact["training_run_id"],
            "parent_role": "training_spec_id",
            "parent_typed_id": training_run.training_spec_id,
        }
    ]
    assert len(materializations) == 1
    assert materializations[0]["typed_id"] == artifact["model_artifact_id"]
    assert len(by_dataset) == 1
    assert len(by_spec) == 1
    assert len(model_artifacts) == 1


def test_training_retrieval_is_strict_about_identity(tmp_path: Path) -> None:
    db_path, dataset_build_id = _build_dataset_parent(tmp_path)
    artifact = run_training(db_path=str(db_path), dataset_build_id=dataset_build_id)

    with pytest.raises(ValueError, match="training_run_id is required"):
        get_training_run(str(db_path), "wrong")
    with pytest.raises(ValueError, match="model_artifact_id is required"):
        get_model_artifact(str(db_path), "wrong")
    with pytest.raises(ValueError, match="dataset_build_id is required"):
        list_training_runs_for_dataset_build(str(db_path), "wrong")
    with pytest.raises(ValueError, match="training_spec_id is required"):
        list_training_runs_for_training_spec(str(db_path), "wrong")

    assert artifact["training_run_id"].startswith("trun_")
    assert artifact["model_artifact_id"].startswith("mart_")


def test_training_verification_detects_corrupted_model_artifact_payload(tmp_path: Path) -> None:
    db_path, dataset_build_id = _build_dataset_parent(tmp_path)
    artifact = run_training(db_path=str(db_path), dataset_build_id=dataset_build_id)

    model_path = (
        Path(str(db_path)).resolve().parent
        / "training_artifacts"
        / "model_artifacts"
        / artifact["model_artifact_id"]
        / "model.json"
    )
    payload = json.loads(model_path.read_text(encoding="utf-8"))
    payload["intercept"] = "999.000000000000"
    model_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    verification = verify_training_run(str(db_path), artifact["training_run_id"])

    assert verification is not None
    assert verification.ok is False
    assert "model artifact payload does not match manifest artifact_hash" in verification.issues


def test_training_verification_detects_missing_diagnostics_payload(tmp_path: Path) -> None:
    db_path, dataset_build_id = _build_dataset_parent(tmp_path)
    artifact = run_training(db_path=str(db_path), dataset_build_id=dataset_build_id)

    diagnostics_path = (
        Path(str(db_path)).resolve().parent
        / "training_artifacts"
        / "training_runs"
        / artifact["training_run_id"]
        / "diagnostics.json"
    )
    diagnostics_path.unlink()

    verification = verify_training_run(str(db_path), artifact["training_run_id"])

    assert verification is not None
    assert verification.ok is False
    assert "training run diagnostics payload is missing" in verification.issues


def test_training_verification_detects_lineage_parent_mismatch(tmp_path: Path) -> None:
    db_path, dataset_build_id = _build_dataset_parent(tmp_path)
    artifact = run_training(db_path=str(db_path), dataset_build_id=dataset_build_id)

    from app.db.connection import get_connection

    with get_connection(str(db_path)) as conn:
        conn.execute(
            """
            UPDATE parent_edges
            SET parent_typed_id = ?
            WHERE child_typed_id = ? AND parent_role = 'dataset_build_id'
            """,
            ("dbld_wrongparent", artifact["training_run_id"]),
        )
        conn.commit()

    verification = verify_training_run(str(db_path), artifact["training_run_id"])

    assert verification is not None
    assert verification.ok is False
    assert "training run lineage dataset_build_id does not match manifest" in verification.issues


def test_training_multi_run_listing_and_limit_behavior(tmp_path: Path) -> None:
    db_path, dataset_build_id = _build_dataset_parent(tmp_path)

    first = run_training(db_path=str(db_path), dataset_build_id=dataset_build_id)
    second = run_training(db_path=str(db_path), dataset_build_id=dataset_build_id)

    first_run = get_training_run(str(db_path), first["training_run_id"])
    second_run = get_training_run(str(db_path), second["training_run_id"])
    assert first_run is not None
    assert second_run is not None

    by_dataset = list_training_runs_for_dataset_build(str(db_path), dataset_build_id)
    by_dataset_limited = list_training_runs_for_dataset_build(str(db_path), dataset_build_id, limit=1)
    by_spec = list_training_runs_for_training_spec(str(db_path), first_run.training_spec_id)
    by_spec_limited = list_training_runs_for_training_spec(str(db_path), first_run.training_spec_id, limit=1)

    assert {run.training_run_id for run in by_dataset} == {
        first["training_run_id"],
        second["training_run_id"],
    }
    assert {run.training_run_id for run in by_spec} == {
        first["training_run_id"],
        second["training_run_id"],
    }
    assert len(by_dataset_limited) == 1
    assert len(by_spec_limited) == 1
    assert by_dataset_limited[0].training_run_id == by_dataset[0].training_run_id
    assert by_spec_limited[0].training_run_id == by_spec[0].training_run_id

    first_artifacts = list_model_artifacts_for_training_run(str(db_path), first["training_run_id"])
    second_artifacts = list_model_artifacts_for_training_run(str(db_path), second["training_run_id"])
    assert [artifact.model_artifact_id for artifact in first_artifacts] == [first["model_artifact_id"]]
    assert [artifact.model_artifact_id for artifact in second_artifacts] == [second["model_artifact_id"]]


def _build_dataset_parent(tmp_path: Path) -> tuple[Path, str]:
    input_dir = tmp_path / "input"
    input_dir.mkdir(parents=True)
    shutil.copy(Path("tests/fixtures") / "dataset_daily_12.csv", input_dir / "feature.csv")
    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="training-parent",
    )
    canonical_bar_set_id = get_import_run_summary(str(db_path), "training-parent").canonical_bar_set_id
    assert canonical_bar_set_id is not None
    feature_artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    label_artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    dataset_artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
    )
    return db_path, dataset_artifact["dataset_build_id"]
