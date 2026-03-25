from __future__ import annotations

import json
import shutil
from pathlib import Path

from app.dataset_builder import materialize_dataset_build
from app.dataset_builder.ids import dataset_build_content_hash_from_id
from app.feature_store import materialize_feature_set
from app.label_store import materialize_label_set
from app.lineage import (
    list_lineage_registry_entries,
    verify_lineage_graph,
    verify_lineage_registry_entry,
)
from app.market_data import get_import_run_summary, run_import
from app.predictions import run_prediction
from app.simulation import run_simulation
from app.training import run_training


def test_lineage_graph_verification_passes_on_full_implemented_chain(tmp_path: Path) -> None:
    db_path, ids = _build_full_graph(tmp_path)

    entries = list_lineage_registry_entries(str(db_path))
    object_classes = {entry["object_class"] for entry in entries}
    verification = verify_lineage_graph(str(db_path))

    assert {
        "raw_market_data_batch",
        "canonical_bar_spec",
        "canonical_bar_set",
        "import_run",
        "rejected_raw_row_log",
        "feature_spec",
        "feature_set",
        "label_spec",
        "label_set",
        "dataset_spec",
        "split_config",
        "dataset_build",
        "training_spec",
        "training_run",
        "model_artifact",
        "prediction_spec",
        "prediction_run",
        "prediction_artifact",
        "simulation_spec",
        "simulation_run",
    }.issubset(object_classes)
    assert verification.ok is True
    assert verification.entry_count_checked == len(entries)
    assert {item.typed_id for item in verification.verifications}.issuperset(
        {
            ids["full_import_run_id"],
            ids["feature_set_id"],
            ids["label_set_id"],
            ids["dataset_build_id"],
            ids["training_run_id"],
            ids["model_artifact_id"],
            ids["prediction_run_id"],
            ids["prediction_artifact_id"],
            ids["simulation_run_id"],
            ids["rejected_import_run_id"],
            ids["rejected_raw_row_log_id"],
        }
    )


def test_lineage_graph_verification_supports_root_scoped_traversal(tmp_path: Path) -> None:
    db_path, ids = _build_full_graph(tmp_path)

    verification = verify_lineage_graph(
        str(db_path),
        root_typed_id=ids["canonical_bar_set_id"],
    )

    assert verification.ok is True
    assert {item.object_class for item in verification.verifications} == {
        "canonical_bar_set",
        "feature_set",
        "label_set",
        "dataset_build",
        "training_run",
        "model_artifact",
        "prediction_run",
        "prediction_artifact",
        "simulation_run",
    }


def test_lineage_graph_verification_fails_for_missing_root_typed_id(tmp_path: Path) -> None:
    db_path, _ids = _build_full_graph(tmp_path)

    verification = verify_lineage_graph(
        str(db_path),
        root_typed_id="cbs_missingroot",
    )

    assert verification.ok is False
    assert verification.entry_count_checked == 1
    assert verification.verifications[0].typed_id == "cbs_missingroot"
    assert verification.verifications[0].issues == ("root_typed_id does not exist",)


def test_lineage_registry_entry_listing_supports_object_class_and_limit(tmp_path: Path) -> None:
    db_path, ids = _build_full_graph(tmp_path)

    prediction_entries = list_lineage_registry_entries(
        str(db_path),
        object_class="prediction_run",
    )
    import_run_entries = list_lineage_registry_entries(
        str(db_path),
        object_class="import_run",
    )
    limited_entries = list_lineage_registry_entries(
        str(db_path),
        limit=3,
    )

    assert [entry["typed_id"] for entry in prediction_entries] == [ids["prediction_run_id"]]
    assert {entry["typed_id"] for entry in import_run_entries} == {
        ids["full_import_run_id"],
        ids["rejected_import_run_id"],
    }
    assert len(limited_entries) == 3
    assert [entry["typed_id"] for entry in limited_entries] == sorted(
        entry["typed_id"] for entry in limited_entries
    )


def test_lineage_registry_entry_verification_detects_missing_import_run_manifest_materialization(tmp_path: Path) -> None:
    db_path, ids = _build_full_graph(tmp_path)

    import_run_manifest_path = (
        Path(str(db_path)).resolve().parent
        / "market_data_artifacts"
        / "import_runs"
        / ids["full_import_batch_id"]
        / "manifest.json"
    )
    import_run_manifest_path.unlink()

    verification = verify_lineage_registry_entry(str(db_path), ids["full_import_run_id"])

    assert verification is not None
    assert verification.ok is False
    assert "materialization storage reference does not exist: manifest_path" in verification.issues


def test_lineage_graph_verification_detects_corrupted_parent_edge(tmp_path: Path) -> None:
    db_path, ids = _build_full_graph(tmp_path)

    from app.db.connection import get_connection

    with get_connection(str(db_path)) as conn:
        conn.execute(
            """
            UPDATE parent_edges
            SET parent_typed_id = ?
            WHERE child_typed_id = ? AND parent_role = 'prediction_artifact_id'
            """,
            ("part_wrongparent", ids["simulation_run_id"]),
        )
        conn.commit()

    verification = verify_lineage_graph(
        str(db_path),
        root_typed_id=ids["simulation_run_id"],
    )

    assert verification.ok is False
    simulation_verification = next(
        item for item in verification.verifications if item.typed_id == ids["simulation_run_id"]
    )
    assert "registry entry direct_parent_map does not match stored parent_edges" in simulation_verification.issues
    assert "simulation: simulation run lineage prediction_artifact_id does not match manifest" in simulation_verification.issues


def test_lineage_graph_verification_detects_dataset_build_phase_specific_failure(tmp_path: Path) -> None:
    db_path, ids = _build_full_graph(tmp_path)

    primary_rows_path = (
        Path(str(db_path)).resolve().parent
        / "dataset_builder_artifacts"
        / "dataset_builds"
        / dataset_build_content_hash_from_id(ids["dataset_build_id"])
        / "primary_rows.jsonl"
    )
    row_payloads = [json.loads(line) for line in primary_rows_path.read_text(encoding="utf-8").splitlines() if line]
    row_payloads[0]["y__forward_return_5"] = 999.0
    primary_rows_path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in row_payloads),
        encoding="utf-8",
    )

    verification = verify_lineage_graph(
        str(db_path),
        root_typed_id=ids["dataset_build_id"],
    )

    assert verification.ok is False
    dataset_verification = next(
        item for item in verification.verifications if item.typed_id == ids["dataset_build_id"]
    )
    assert (
        "dataset_builder: dataset_build manifest content_hash does not match computed payload hash"
        in dataset_verification.issues
    )
    assert (
        "dataset_builder: dataset build primary row payload does not match db dataset_primary_rows"
        in dataset_verification.issues
    )


def test_lineage_graph_verification_detects_training_run_phase_specific_failure(tmp_path: Path) -> None:
    db_path, ids = _build_full_graph(tmp_path)

    metrics_path = (
        Path(str(db_path)).resolve().parent
        / "training_artifacts"
        / "training_runs"
        / ids["training_run_id"]
        / "metrics.json"
    )
    metrics_payload = json.loads(metrics_path.read_text(encoding="utf-8"))
    metrics_payload["metrics"][0]["metric_value"] = 999.0
    metrics_path.write_text(json.dumps(metrics_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    verification = verify_lineage_graph(
        str(db_path),
        root_typed_id=ids["training_run_id"],
    )

    assert verification.ok is False
    training_verification = next(
        item for item in verification.verifications if item.typed_id == ids["training_run_id"]
    )
    assert "training: training_run manifest content_hash does not match computed payload hash" in training_verification.issues
    assert "training: training run metrics payload does not match db training_metrics" in training_verification.issues


def test_lineage_registry_entry_verification_detects_wrong_parent_object_class(tmp_path: Path) -> None:
    db_path, ids = _build_full_graph(tmp_path)

    from app.db.connection import get_connection

    with get_connection(str(db_path)) as conn:
        conn.execute(
            """
            UPDATE registry_entries
            SET direct_parent_map_json = json_set(direct_parent_map_json, '$.prediction_artifact_id', ?)
            WHERE typed_id = ?
            """,
            (ids["model_artifact_id"], ids["simulation_run_id"]),
        )
        conn.execute(
            """
            UPDATE parent_edges
            SET parent_typed_id = ?
            WHERE child_typed_id = ? AND parent_role = 'prediction_artifact_id'
            """,
            (ids["model_artifact_id"], ids["simulation_run_id"]),
        )
        conn.commit()

    verification = verify_lineage_registry_entry(str(db_path), ids["simulation_run_id"])

    assert verification is not None
    assert verification.ok is False
    assert (
        "registry entry parent object_class does not match parent-role contract: prediction_artifact_id"
        in verification.issues
    )


def _build_full_graph(tmp_path: Path) -> tuple[Path, dict[str, str]]:
    db_path = tmp_path / "stock_data.sqlite3"

    clean_input_dir = tmp_path / "clean_input"
    clean_input_dir.mkdir(parents=True)
    shutil.copy(Path("tests/fixtures") / "dataset_daily_12.csv", clean_input_dir / "dataset.csv")
    run_import(
        input_dir=str(clean_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="phase08-full-clean",
    )
    clean_summary = get_import_run_summary(str(db_path), "phase08-full-clean")
    assert clean_summary.canonical_bar_set_id is not None

    feature_artifact = materialize_feature_set(
        db_path=str(db_path),
        canonical_bar_set_id=clean_summary.canonical_bar_set_id,
    )
    label_artifact = materialize_label_set(
        db_path=str(db_path),
        canonical_bar_set_id=clean_summary.canonical_bar_set_id,
    )
    dataset_artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
    )
    training_artifact = run_training(
        db_path=str(db_path),
        dataset_build_id=dataset_artifact["dataset_build_id"],
    )
    prediction_artifact = run_prediction(
        db_path=str(db_path),
        model_artifact_id=training_artifact["model_artifact_id"],
        dataset_build_id=dataset_artifact["dataset_build_id"],
    )
    simulation_artifact = run_simulation(
        db_path=str(db_path),
        prediction_artifact_id=prediction_artifact["prediction_artifact_id"],
    )

    rejected_input_dir = tmp_path / "rejected_input"
    rejected_input_dir.mkdir(parents=True)
    shutil.copy(Path("tests/fixtures") / "valid_daily.csv", rejected_input_dir / "a_valid_daily.csv")
    shutil.copy(Path("tests/fixtures") / "invalid_ohlc.csv", rejected_input_dir / "b_invalid_ohlc.csv")
    run_import(
        input_dir=str(rejected_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="phase08-rejected-import",
    )
    rejected_summary = get_import_run_summary(str(db_path), "phase08-rejected-import")
    assert rejected_summary.rejected_raw_row_log_id is not None

    return db_path, {
        "full_import_batch_id": "phase08-full-clean",
        "full_import_run_id": clean_summary.import_run_id,
        "canonical_bar_set_id": clean_summary.canonical_bar_set_id,
        "feature_set_id": feature_artifact["feature_set_id"],
        "label_set_id": label_artifact["label_set_id"],
        "dataset_build_id": dataset_artifact["dataset_build_id"],
        "training_run_id": training_artifact["training_run_id"],
        "model_artifact_id": training_artifact["model_artifact_id"],
        "prediction_run_id": prediction_artifact["prediction_run_id"],
        "prediction_artifact_id": prediction_artifact["prediction_artifact_id"],
        "simulation_run_id": simulation_artifact["simulation_run_id"],
        "rejected_import_run_id": rejected_summary.import_run_id,
        "rejected_raw_row_log_id": rejected_summary.rejected_raw_row_log_id,
    }
