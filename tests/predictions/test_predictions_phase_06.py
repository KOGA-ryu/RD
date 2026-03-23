from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from app.dataset_builder import materialize_dataset_build
from app.feature_store import materialize_feature_set
from app.label_store import materialize_label_set
from app.market_data import get_import_run_summary, run_import
from app.predictions import (
    get_prediction_artifact,
    get_prediction_row,
    get_prediction_rows,
    get_prediction_run,
    get_prediction_spec,
    list_lineage_children,
    list_lineage_materializations,
    list_lineage_parents,
    list_prediction_artifact_rows,
    list_prediction_runs_for_model_artifact,
    list_prediction_runs_for_prediction_spec,
    run_prediction,
    verify_prediction_run,
)
from app.training import get_model_artifact, run_training


def test_prediction_materializes_expected_run_artifact_and_rows(tmp_path: Path) -> None:
    db_path, dataset_build_id, model_artifact_id = _build_prediction_parent(tmp_path)
    artifact = run_prediction(
        db_path=str(db_path),
        model_artifact_id=model_artifact_id,
        dataset_build_id=dataset_build_id,
    )

    prediction_run = get_prediction_run(str(db_path), artifact["prediction_run_id"])
    prediction_artifact = get_prediction_artifact(str(db_path), artifact["prediction_artifact_id"])
    rows = get_prediction_rows(str(db_path), artifact["prediction_artifact_id"], "fold_000", "test")
    exact_row = get_prediction_row(
        str(db_path),
        artifact["prediction_artifact_id"],
        rows[0].observation_id,
        "fold_000",
        "test",
    )
    model_artifact = get_model_artifact(str(db_path), model_artifact_id)

    assert prediction_run is not None
    assert prediction_artifact is not None
    assert model_artifact is not None
    assert prediction_run.prediction_spec_id == get_prediction_spec(prediction_run.prediction_spec_id).prediction_spec_id
    assert prediction_run.model_artifact_id == model_artifact_id
    assert prediction_run.dataset_build_id == dataset_build_id
    assert prediction_run.selected_fold_list == ("fold_000",)
    assert prediction_run.selected_split_list == ("test",)
    assert prediction_run.feature_column_list == model_artifact.feature_column_list
    assert prediction_run.output_column_list == ("pred__forward_return_5",)
    assert prediction_artifact.model_role == "fold_model"
    assert prediction_artifact.row_count_total == 1
    assert prediction_artifact.row_count_by_fold_and_split == {"fold_000": {"test": 1}}
    assert len(rows) == 1
    assert exact_row is not None
    assert exact_row.prediction_available_ts == exact_row.as_of_ts
    assert exact_row == rows[0]

    expected_prediction = _compute_expected_prediction(db_path, model_artifact_id, dataset_build_id, rows[0].observation_id)
    assert rows[0].pred__forward_return_5 == pytest.approx(expected_prediction)


def test_prediction_registry_and_retrieval_surface_are_correct(tmp_path: Path) -> None:
    db_path, dataset_build_id, model_artifact_id = _build_prediction_parent(tmp_path)
    artifact = run_prediction(
        db_path=str(db_path),
        model_artifact_id=model_artifact_id,
        dataset_build_id=dataset_build_id,
    )
    prediction_run = get_prediction_run(str(db_path), artifact["prediction_run_id"])
    assert prediction_run is not None

    parents = list_lineage_parents(str(db_path), artifact["prediction_run_id"])
    children = list_lineage_children(
        str(db_path),
        prediction_run.prediction_spec_id,
        child_object_class="prediction_run",
    )
    materializations = list_lineage_materializations(str(db_path), artifact["prediction_artifact_id"])
    by_model = list_prediction_runs_for_model_artifact(str(db_path), model_artifact_id)
    by_spec = list_prediction_runs_for_prediction_spec(str(db_path), prediction_run.prediction_spec_id)
    artifact_rows = list_prediction_artifact_rows(str(db_path), artifact["prediction_artifact_id"])

    assert parents == [
        {
            "child_typed_id": artifact["prediction_run_id"],
            "parent_role": "dataset_build_id",
            "parent_typed_id": dataset_build_id,
        },
        {
            "child_typed_id": artifact["prediction_run_id"],
            "parent_role": "model_artifact_id",
            "parent_typed_id": model_artifact_id,
        },
        {
            "child_typed_id": artifact["prediction_run_id"],
            "parent_role": "prediction_spec_id",
            "parent_typed_id": prediction_run.prediction_spec_id,
        },
    ]
    assert children == [
        {
            "child_typed_id": artifact["prediction_run_id"],
            "parent_role": "prediction_spec_id",
            "parent_typed_id": prediction_run.prediction_spec_id,
        }
    ]
    assert len(materializations) == 1
    assert materializations[0]["typed_id"] == artifact["prediction_artifact_id"]
    assert len(by_model) == 1
    assert len(by_spec) == 1
    assert len(artifact_rows) == 1


def test_prediction_retrieval_is_strict_about_identity(tmp_path: Path) -> None:
    db_path, dataset_build_id, model_artifact_id = _build_prediction_parent(tmp_path)
    artifact = run_prediction(
        db_path=str(db_path),
        model_artifact_id=model_artifact_id,
        dataset_build_id=dataset_build_id,
    )

    with pytest.raises(ValueError, match="prediction_run_id is required"):
        get_prediction_run(str(db_path), "wrong")
    with pytest.raises(ValueError, match="prediction_artifact_id is required"):
        get_prediction_artifact(str(db_path), "wrong")
    with pytest.raises(ValueError, match="model_artifact_id is required"):
        list_prediction_runs_for_model_artifact(str(db_path), "wrong")
    with pytest.raises(ValueError, match="prediction_spec_id is required"):
        list_prediction_runs_for_prediction_spec(str(db_path), "wrong")

    assert artifact["prediction_run_id"].startswith("prun_")
    assert artifact["prediction_artifact_id"].startswith("part_")


def test_prediction_verification_detects_corrupted_rows_payload(tmp_path: Path) -> None:
    db_path, dataset_build_id, model_artifact_id = _build_prediction_parent(tmp_path)
    artifact = run_prediction(
        db_path=str(db_path),
        model_artifact_id=model_artifact_id,
        dataset_build_id=dataset_build_id,
    )

    rows_path = (
        Path(str(db_path)).resolve().parent
        / "prediction_artifacts"
        / "prediction_artifacts"
        / artifact["prediction_artifact_id"]
        / "rows.jsonl"
    )
    row = json.loads(rows_path.read_text(encoding="utf-8").splitlines()[0])
    row["pred__forward_return_5"] = "999.000000000000"
    rows_path.write_text(json.dumps(row, sort_keys=True) + "\n", encoding="utf-8")

    verification = verify_prediction_run(str(db_path), artifact["prediction_run_id"])

    assert verification is not None
    assert verification.ok is False
    assert "prediction artifact payload does not match manifest content_hash" in verification.issues
    assert "prediction rows payload does not match db prediction_rows" in verification.issues


def test_prediction_verification_detects_lineage_parent_mismatch(tmp_path: Path) -> None:
    db_path, dataset_build_id, model_artifact_id = _build_prediction_parent(tmp_path)
    artifact = run_prediction(
        db_path=str(db_path),
        model_artifact_id=model_artifact_id,
        dataset_build_id=dataset_build_id,
    )

    from app.db.connection import get_connection

    with get_connection(str(db_path)) as conn:
        conn.execute(
            """
            UPDATE parent_edges
            SET parent_typed_id = ?
            WHERE child_typed_id = ? AND parent_role = 'dataset_build_id'
            """,
            ("dbld_wrongparent", artifact["prediction_run_id"]),
        )
        conn.commit()

    verification = verify_prediction_run(str(db_path), artifact["prediction_run_id"])

    assert verification is not None
    assert verification.ok is False
    assert "prediction run lineage dataset_build_id does not match manifest" in verification.issues


def test_prediction_fails_if_model_feature_resolution_includes_label_column(tmp_path: Path) -> None:
    db_path, dataset_build_id, model_artifact_id = _build_prediction_parent(tmp_path)
    manifest_path = (
        Path(str(db_path)).resolve().parent
        / "training_artifacts"
        / "model_artifacts"
        / model_artifact_id
        / "manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["feature_column_list"] = ["f__close_lag_1", "y__forward_return_5"]
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="prediction feature resolution may not include non-feature columns|label columns"):
        run_prediction(
            db_path=str(db_path),
            model_artifact_id=model_artifact_id,
            dataset_build_id=dataset_build_id,
        )


def test_prediction_multi_run_listing_and_limit_behavior(tmp_path: Path) -> None:
    db_path, dataset_build_id, model_artifact_id = _build_prediction_parent(tmp_path)

    first = run_prediction(db_path=str(db_path), model_artifact_id=model_artifact_id, dataset_build_id=dataset_build_id)
    second = run_prediction(db_path=str(db_path), model_artifact_id=model_artifact_id, dataset_build_id=dataset_build_id)
    first_run = get_prediction_run(str(db_path), first["prediction_run_id"])
    assert first_run is not None

    by_model = list_prediction_runs_for_model_artifact(str(db_path), model_artifact_id)
    by_model_limited = list_prediction_runs_for_model_artifact(str(db_path), model_artifact_id, limit=1)
    by_spec = list_prediction_runs_for_prediction_spec(str(db_path), first_run.prediction_spec_id)
    by_spec_limited = list_prediction_runs_for_prediction_spec(str(db_path), first_run.prediction_spec_id, limit=1)

    assert {run.prediction_run_id for run in by_model} == {first["prediction_run_id"], second["prediction_run_id"]}
    assert {run.prediction_run_id for run in by_spec} == {first["prediction_run_id"], second["prediction_run_id"]}
    assert len(by_model_limited) == 1
    assert len(by_spec_limited) == 1
    assert by_model_limited[0].prediction_run_id == by_model[0].prediction_run_id
    assert by_spec_limited[0].prediction_run_id == by_spec[0].prediction_run_id


def test_prediction_multi_parent_listing_and_limit_behavior(tmp_path: Path) -> None:
    first_db_path, first_dataset_build_id, first_model_artifact_id = _build_prediction_parent(tmp_path / "first")
    second_db_path, second_dataset_build_id, second_model_artifact_id = _build_prediction_parent(
        tmp_path / "second",
        fixture_name="dataset_daily_12_alt.csv",
    )

    first = run_prediction(
        db_path=str(first_db_path),
        model_artifact_id=first_model_artifact_id,
        dataset_build_id=first_dataset_build_id,
    )
    second = run_prediction(
        db_path=str(second_db_path),
        model_artifact_id=second_model_artifact_id,
        dataset_build_id=second_dataset_build_id,
    )

    first_run = get_prediction_run(str(first_db_path), first["prediction_run_id"])
    second_run = get_prediction_run(str(second_db_path), second["prediction_run_id"])
    assert first_run is not None
    assert second_run is not None
    assert first_run.prediction_spec_id == second_run.prediction_spec_id

    first_by_spec = list_prediction_runs_for_prediction_spec(str(first_db_path), first_run.prediction_spec_id)
    second_by_spec = list_prediction_runs_for_prediction_spec(str(second_db_path), second_run.prediction_spec_id)
    first_by_spec_limited = list_prediction_runs_for_prediction_spec(str(first_db_path), first_run.prediction_spec_id, limit=1)
    second_by_spec_limited = list_prediction_runs_for_prediction_spec(str(second_db_path), second_run.prediction_spec_id, limit=1)

    assert [run.prediction_run_id for run in first_by_spec] == [first["prediction_run_id"]]
    assert [run.prediction_run_id for run in second_by_spec] == [second["prediction_run_id"]]
    assert [run.prediction_run_id for run in first_by_spec_limited] == [first_by_spec[0].prediction_run_id]
    assert [run.prediction_run_id for run in second_by_spec_limited] == [second_by_spec[0].prediction_run_id]

    assert verify_prediction_run(str(first_db_path), first["prediction_run_id"]).ok is True
    assert verify_prediction_run(str(second_db_path), second["prediction_run_id"]).ok is True


def _compute_expected_prediction(db_path: Path, model_artifact_id: str, dataset_build_id: str, observation_id: str) -> float:
    model_path = (
        db_path.resolve().parent / "training_artifacts" / "model_artifacts" / model_artifact_id / "model.json"
    )
    model_payload = json.loads(model_path.read_text(encoding="utf-8"))
    from app.dataset_builder import get_dataset_row

    dataset_row = get_dataset_row(str(db_path), dataset_build_id, observation_id)
    assert dataset_row is not None
    prediction = float(model_payload["intercept"])
    for coefficient, column_name in zip(model_payload["coefficients"], model_payload["feature_column_list"], strict=True):
        prediction += float(coefficient) * float(getattr(dataset_row, column_name))
    return prediction


def _build_prediction_parent(tmp_path: Path, *, fixture_name: str = "dataset_daily_12.csv") -> tuple[Path, str, str]:
    input_dir = tmp_path / "input"
    input_dir.mkdir(parents=True)
    shutil.copy(Path("tests/fixtures") / fixture_name, input_dir / "feature.csv")
    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="prediction-parent",
    )
    canonical_bar_set_id = get_import_run_summary(str(db_path), "prediction-parent").canonical_bar_set_id
    assert canonical_bar_set_id is not None
    feature_artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    label_artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    dataset_artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
    )
    training_artifact = run_training(db_path=str(db_path), dataset_build_id=dataset_artifact["dataset_build_id"])
    return db_path, dataset_artifact["dataset_build_id"], training_artifact["model_artifact_id"]
