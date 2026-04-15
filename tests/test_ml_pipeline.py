from __future__ import annotations

import shutil
from pathlib import Path

from app.market_data import get_import_run_summary, run_import
from app.ml_pipeline import run_ml_pipeline


def test_ml_pipeline_runs_downstream_ml_graph_from_completed_import(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    shutil.copy(Path("tests/fixtures/dataset_daily_12.csv"), input_dir / "feature.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="ml-pipeline-import-001",
    )

    import_run_summary = get_import_run_summary(str(db_path), "ml-pipeline-import-001")
    assert import_run_summary.canonical_bar_set_id is not None

    result = run_ml_pipeline(
        db_path=str(db_path),
        import_batch_id="ml-pipeline-import-001",
    )

    assert result["import_batch_id"] == "ml-pipeline-import-001"
    assert result["canonical_bar_set_id"] == import_run_summary.canonical_bar_set_id
    assert result["feature_set"]["feature_set_id"].startswith("fset_")
    assert result["label_set"]["label_set_id"].startswith("lset_")
    assert result["dataset_build"]["dataset_build_id"].startswith("dbld_")
    assert result["training_run"]["training_run_id"].startswith("trun_")
    assert result["training_diagnostics"]["training_run_id"] == result["training_run"]["training_run_id"]
    assert result["training_diagnostics"]["payload"]["basis"] == "train_split_design_matrix"
    assert result["training_diagnostics"]["payload"]["rank_estimate"] == 1
    assert result["model_artifact"]["model_artifact_id"].startswith("mart_")
    assert result["prediction_artifact"]["prediction_artifact_id"].startswith("part_")
    assert result["simulation_run"]["simulation_run_id"].startswith("srun_")
    assert result["simulation_run"]["canonical_bar_set_id"] == import_run_summary.canonical_bar_set_id
    assert result["simulation_metrics"]["ending_equity"] > 10000.0
