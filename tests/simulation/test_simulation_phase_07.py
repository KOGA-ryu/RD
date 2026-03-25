from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from app.dataset_builder import materialize_dataset_build
from app.feature_store import materialize_feature_set
from app.label_store import materialize_label_set
from app.market_data import get_import_run_summary, run_import
from app.predictions import run_prediction
from app.simulation import (
    get_default_simulation_spec,
    get_simulation_decision_rows,
    get_simulation_run_manifest,
    get_simulation_fill_rows,
    get_simulation_position_rows,
    get_simulation_run,
    get_simulation_summary_metrics_payload,
    get_simulation_summary_metrics,
    list_lineage_children,
    list_lineage_materializations,
    list_lineage_parents,
    list_simulation_order_payloads,
    list_simulation_portfolio_payloads,
    list_simulation_trade_payloads,
    list_simulation_runs_for_prediction_artifact,
    list_simulation_runs_for_simulation_spec,
    run_simulation,
    verify_simulation_run,
)
from app.training import run_training


def test_simulation_materializes_expected_run_and_payloads(tmp_path: Path) -> None:
    db_path, prediction_artifact_id = _build_prediction_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    artifact = run_simulation(db_path=str(db_path), prediction_artifact_id=prediction_artifact_id)

    simulation_run = get_simulation_run(str(db_path), artifact["simulation_run_id"])
    decisions = get_simulation_decision_rows(str(db_path), artifact["simulation_run_id"])
    fills = get_simulation_fill_rows(str(db_path), artifact["simulation_run_id"])
    positions = get_simulation_position_rows(str(db_path), artifact["simulation_run_id"])
    metrics = get_simulation_summary_metrics(str(db_path), artifact["simulation_run_id"])
    simulation_spec = get_default_simulation_spec()

    assert simulation_run is not None
    assert simulation_run.simulation_spec_id == simulation_spec.simulation_spec_id
    assert simulation_run.prediction_artifact_id == prediction_artifact_id
    assert simulation_run.row_count_input == 1
    assert simulation_run.row_count_selected == 1
    assert simulation_run.row_count_selected_by_fold_and_split == {"fold_000": {"test": 1}}
    assert simulation_run.decision_count_total == 2
    assert simulation_run.fill_count_total == 2
    assert simulation_run.trade_count_total == 2
    assert [decision.origin_type for decision in decisions] == ["prediction_row", "lifecycle_policy"]
    assert decisions[0].decision_ts == "2024-01-07T00:00:00Z"
    assert decisions[0].first_actionable_ts == "2024-01-08T00:00:00Z"
    assert fills[0].fill_ts == "2024-01-08T00:00:00Z"
    assert fills[0].fill_price == pytest.approx(16.5, abs=1e-12)
    assert fills[1].fill_ts == "2024-01-12T00:00:00Z"
    assert fills[1].fill_price == pytest.approx(21.0, abs=1e-12)
    assert positions[-1].equity == pytest.approx(10000.0 * 21.0 / 16.5, abs=1e-9)
    assert {metric.metric_name for metric in metrics} == {"ending_equity", "total_return"}


def test_simulation_registry_and_retrieval_surface_are_correct(tmp_path: Path) -> None:
    db_path, prediction_artifact_id = _build_prediction_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    artifact = run_simulation(db_path=str(db_path), prediction_artifact_id=prediction_artifact_id)
    simulation_run = get_simulation_run(str(db_path), artifact["simulation_run_id"])
    assert simulation_run is not None

    parents = list_lineage_parents(str(db_path), artifact["simulation_run_id"])
    spec_children = list_lineage_children(str(db_path), simulation_run.simulation_spec_id, child_object_class="simulation_run")
    materializations = list_lineage_materializations(str(db_path), artifact["simulation_run_id"])
    by_prediction = list_simulation_runs_for_prediction_artifact(str(db_path), prediction_artifact_id)
    by_spec = list_simulation_runs_for_simulation_spec(str(db_path), simulation_run.simulation_spec_id)

    assert parents == [
        {
            "child_typed_id": artifact["simulation_run_id"],
            "parent_role": "prediction_artifact_id",
            "parent_typed_id": prediction_artifact_id,
        },
        {
            "child_typed_id": artifact["simulation_run_id"],
            "parent_role": "simulation_spec_id",
            "parent_typed_id": simulation_run.simulation_spec_id,
        },
    ]
    assert spec_children == [
        {
            "child_typed_id": artifact["simulation_run_id"],
            "parent_role": "simulation_spec_id",
            "parent_typed_id": simulation_run.simulation_spec_id,
        }
    ]
    assert len(materializations) == 1
    assert materializations[0]["typed_id"] == artifact["simulation_run_id"]
    assert len(by_prediction) == 1
    assert len(by_spec) == 1


def test_simulation_verification_detects_corrupted_fill_payload(tmp_path: Path) -> None:
    db_path, prediction_artifact_id = _build_prediction_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    artifact = run_simulation(db_path=str(db_path), prediction_artifact_id=prediction_artifact_id)

    fill_path = (
        Path(str(db_path)).resolve().parent
        / "simulation_artifacts"
        / "simulation_runs"
        / artifact["simulation_run_id"]
        / "fill_log.jsonl"
    )
    payloads = [json.loads(line) for line in fill_path.read_text(encoding="utf-8").splitlines() if line]
    payloads[0]["fill_price"] = "999.000000000000"
    fill_path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in payloads), encoding="utf-8")

    verification = verify_simulation_run(str(db_path), artifact["simulation_run_id"])

    assert verification is not None
    assert verification.ok is False
    assert "simulation run payload does not match manifest content_hash" in verification.issues
    assert "simulation fill payload does not match db simulation_fill_rows" in verification.issues


def test_simulation_verification_passes_for_clean_fill_row_parity(tmp_path: Path) -> None:
    db_path, prediction_artifact_id = _build_prediction_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    artifact = run_simulation(db_path=str(db_path), prediction_artifact_id=prediction_artifact_id)

    verification = verify_simulation_run(str(db_path), artifact["simulation_run_id"])

    assert verification is not None
    assert verification.ok is True
    assert "simulation fill payload does not match db simulation_fill_rows" not in verification.issues


def test_simulation_verification_detects_corrupted_decision_payload(tmp_path: Path) -> None:
    db_path, prediction_artifact_id = _build_prediction_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    artifact = run_simulation(db_path=str(db_path), prediction_artifact_id=prediction_artifact_id)

    decision_path = (
        Path(str(db_path)).resolve().parent
        / "simulation_artifacts"
        / "simulation_runs"
        / artifact["simulation_run_id"]
        / "decision_log.jsonl"
    )
    payloads = [json.loads(line) for line in decision_path.read_text(encoding="utf-8").splitlines() if line]
    payloads[0]["intended_quantity"] = "999.000000000000"
    decision_path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in payloads), encoding="utf-8")

    verification = verify_simulation_run(str(db_path), artifact["simulation_run_id"])

    assert verification is not None
    assert verification.ok is False
    assert "simulation run payload does not match manifest content_hash" in verification.issues
    assert "simulation decision payload does not match db simulation_decision_rows" in verification.issues


def test_simulation_verification_detects_corrupted_position_payload(tmp_path: Path) -> None:
    db_path, prediction_artifact_id = _build_prediction_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    artifact = run_simulation(db_path=str(db_path), prediction_artifact_id=prediction_artifact_id)

    position_path = (
        Path(str(db_path)).resolve().parent
        / "simulation_artifacts"
        / "simulation_runs"
        / artifact["simulation_run_id"]
        / "position_timeseries.jsonl"
    )
    payloads = [json.loads(line) for line in position_path.read_text(encoding="utf-8").splitlines() if line]
    payloads[-1]["equity"] = "999.000000000000"
    position_path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in payloads), encoding="utf-8")

    verification = verify_simulation_run(str(db_path), artifact["simulation_run_id"])

    assert verification is not None
    assert verification.ok is False
    assert "simulation run payload does not match manifest content_hash" in verification.issues
    assert "simulation position payload does not match db simulation_position_rows" in verification.issues


def test_simulation_verification_detects_corrupted_summary_metrics_payload(tmp_path: Path) -> None:
    db_path, prediction_artifact_id = _build_prediction_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    artifact = run_simulation(db_path=str(db_path), prediction_artifact_id=prediction_artifact_id)

    metrics_path = (
        Path(str(db_path)).resolve().parent
        / "simulation_artifacts"
        / "simulation_runs"
        / artifact["simulation_run_id"]
        / "summary_metrics.json"
    )
    metrics_payload = json.loads(metrics_path.read_text(encoding="utf-8"))
    metrics_payload["metrics"][0]["metric_value"] = "999.000000000000"
    metrics_path.write_text(json.dumps(metrics_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    verification = verify_simulation_run(str(db_path), artifact["simulation_run_id"])

    assert verification is not None
    assert verification.ok is False
    assert "simulation run payload does not match manifest content_hash" in verification.issues
    assert "simulation summary metrics payload does not match db simulation_summary_metrics" in verification.issues


def test_simulation_verification_detects_lineage_parent_mismatch(tmp_path: Path) -> None:
    db_path, prediction_artifact_id = _build_prediction_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    artifact = run_simulation(db_path=str(db_path), prediction_artifact_id=prediction_artifact_id)

    from app.db.connection import get_connection

    with get_connection(str(db_path)) as conn:
        conn.execute(
            """
            UPDATE parent_edges
            SET parent_typed_id = ?
            WHERE child_typed_id = ? AND parent_role = 'prediction_artifact_id'
            """,
            ("part_wrongparent", artifact["simulation_run_id"]),
        )
        conn.commit()

    verification = verify_simulation_run(str(db_path), artifact["simulation_run_id"])

    assert verification is not None
    assert verification.ok is False
    assert "simulation run lineage prediction_artifact_id does not match manifest" in verification.issues


def test_simulation_multi_run_listing_and_limit_behavior(tmp_path: Path) -> None:
    db_path, prediction_artifact_id = _build_prediction_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    first = run_simulation(db_path=str(db_path), prediction_artifact_id=prediction_artifact_id)
    second = run_simulation(db_path=str(db_path), prediction_artifact_id=prediction_artifact_id)
    first_run = get_simulation_run(str(db_path), first["simulation_run_id"])
    assert first_run is not None

    by_prediction = list_simulation_runs_for_prediction_artifact(str(db_path), prediction_artifact_id)
    by_prediction_limited = list_simulation_runs_for_prediction_artifact(str(db_path), prediction_artifact_id, limit=1)
    by_spec = list_simulation_runs_for_simulation_spec(str(db_path), first_run.simulation_spec_id)
    by_spec_limited = list_simulation_runs_for_simulation_spec(str(db_path), first_run.simulation_spec_id, limit=1)

    assert {run.simulation_run_id for run in by_prediction} == {first["simulation_run_id"], second["simulation_run_id"]}
    assert {run.simulation_run_id for run in by_spec} == {first["simulation_run_id"], second["simulation_run_id"]}
    assert len(by_prediction_limited) == 1
    assert len(by_spec_limited) == 1


def test_simulation_retrieval_is_strict_about_identity(tmp_path: Path) -> None:
    db_path, prediction_artifact_id = _build_prediction_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    artifact = run_simulation(db_path=str(db_path), prediction_artifact_id=prediction_artifact_id)
    simulation_run = get_simulation_run(str(db_path), artifact["simulation_run_id"])
    assert simulation_run is not None

    with pytest.raises(ValueError, match="simulation_run_id is required"):
        get_simulation_run(str(db_path), "wrong")
    with pytest.raises(ValueError, match="simulation_run_id is required"):
        get_simulation_summary_metrics(str(db_path), "wrong")
    with pytest.raises(ValueError, match="prediction_artifact_id is required"):
        list_simulation_runs_for_prediction_artifact(str(db_path), "wrong")
    with pytest.raises(ValueError, match="simulation_spec_id is required"):
        list_simulation_runs_for_simulation_spec(str(db_path), "wrong")
    with pytest.raises(ValueError, match="simulation_run_id is required"):
        get_simulation_run_manifest(str(db_path), "wrong")
    with pytest.raises(ValueError, match="simulation_run_id is required"):
        list_simulation_order_payloads(str(db_path), "wrong")
    with pytest.raises(ValueError, match="simulation_run_id is required"):
        list_simulation_trade_payloads(str(db_path), "wrong")
    with pytest.raises(ValueError, match="simulation_run_id is required"):
        list_simulation_portfolio_payloads(str(db_path), "wrong")
    with pytest.raises(ValueError, match="simulation_run_id is required"):
        get_simulation_summary_metrics_payload(str(db_path), "wrong")

    assert artifact["simulation_run_id"].startswith("srun_")
    assert simulation_run.simulation_spec_id.startswith("sspec_")


def test_simulation_multi_parent_listing_and_limit_behavior(tmp_path: Path) -> None:
    first_db_path, first_prediction_artifact_id = _build_prediction_parent(tmp_path / "first", fixture_name="dataset_daily_12.csv")
    second_db_path, second_prediction_artifact_id = _build_prediction_parent(tmp_path / "second", fixture_name="dataset_daily_12_alt.csv")

    first = run_simulation(db_path=str(first_db_path), prediction_artifact_id=first_prediction_artifact_id)
    second = run_simulation(db_path=str(second_db_path), prediction_artifact_id=second_prediction_artifact_id)
    first_run = get_simulation_run(str(first_db_path), first["simulation_run_id"])
    second_run = get_simulation_run(str(second_db_path), second["simulation_run_id"])
    assert first_run is not None
    assert second_run is not None

    first_by_prediction = list_simulation_runs_for_prediction_artifact(str(first_db_path), first_prediction_artifact_id)
    second_by_prediction = list_simulation_runs_for_prediction_artifact(str(second_db_path), second_prediction_artifact_id)
    first_by_spec = list_simulation_runs_for_simulation_spec(str(first_db_path), first_run.simulation_spec_id)
    second_by_spec = list_simulation_runs_for_simulation_spec(str(second_db_path), second_run.simulation_spec_id)
    first_by_spec_limited = list_simulation_runs_for_simulation_spec(str(first_db_path), first_run.simulation_spec_id, limit=1)
    second_by_spec_limited = list_simulation_runs_for_simulation_spec(str(second_db_path), second_run.simulation_spec_id, limit=1)

    assert [run.simulation_run_id for run in first_by_prediction] == [first["simulation_run_id"]]
    assert [run.simulation_run_id for run in second_by_prediction] == [second["simulation_run_id"]]
    assert [run.simulation_run_id for run in first_by_spec] == [first["simulation_run_id"]]
    assert [run.simulation_run_id for run in second_by_spec] == [second["simulation_run_id"]]
    assert [run.simulation_run_id for run in first_by_spec_limited] == [first["simulation_run_id"]]
    assert [run.simulation_run_id for run in second_by_spec_limited] == [second["simulation_run_id"]]

    first_verification = verify_simulation_run(str(first_db_path), first["simulation_run_id"])
    second_verification = verify_simulation_run(str(second_db_path), second["simulation_run_id"])
    assert first_verification is not None
    assert second_verification is not None
    assert first_verification.ok is True
    assert second_verification.ok is True


def _build_prediction_parent(tmp_path: Path, *, fixture_name: str) -> tuple[Path, str]:
    input_dir = tmp_path / "input"
    input_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(Path("tests/fixtures") / fixture_name, input_dir / "feature.csv")
    db_path = tmp_path / "stock_data.sqlite3"
    import_batch_id = f"simulation-parent-{fixture_name}"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id=import_batch_id,
    )
    import_run_summary = get_import_run_summary(str(db_path), import_batch_id)
    assert import_run_summary.canonical_bar_set_id is not None
    canonical_bar_set_id = import_run_summary.canonical_bar_set_id
    feature_artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    label_artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    dataset_artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
    )
    training_artifact = run_training(db_path=str(db_path), dataset_build_id=dataset_artifact["dataset_build_id"])
    prediction_artifact = run_prediction(
        db_path=str(db_path),
        model_artifact_id=training_artifact["model_artifact_id"],
        dataset_build_id=dataset_artifact["dataset_build_id"],
    )
    return db_path, prediction_artifact["prediction_artifact_id"]
