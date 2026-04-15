from __future__ import annotations

import shutil
from pathlib import Path

from app.backtesting import run_backtest_pipeline


def test_backtest_pipeline_runs_end_to_end_for_csv_directory(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/dataset_daily_12.csv")
    shutil.copy(fixture_path, input_dir / "feature.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    result = run_backtest_pipeline(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="backtest-pipeline-test-001",
    )

    assert result["import_batch_id"] == "backtest-pipeline-test-001"
    assert result["import_counts"] == {
        "files_discovered": 1,
        "rows_parsed": 12,
        "rows_valid": 12,
        "rows_invalid": 0,
        "rows_inserted": 12,
        "rows_duplicates_skipped": 0,
    }
    assert result["import_run"]["canonical_bar_set_id"].startswith("cbs_")
    assert result["feature_set"]["feature_set_id"].startswith("fset_")
    assert result["label_set"]["label_set_id"].startswith("lset_")
    assert result["dataset_build"]["dataset_build_id"].startswith("dbld_")
    assert result["training_run"]["training_run_id"].startswith("trun_")
    assert result["model_artifact"]["model_artifact_id"].startswith("mart_")
    assert result["prediction_artifact"]["prediction_artifact_id"].startswith("part_")
    assert result["simulation_run"]["simulation_run_id"].startswith("srun_")
    assert result["simulation_run"]["row_count_selected"] == 1
    assert result["simulation_metrics"]["ending_equity"] > 10000.0
    assert result["simulation_metrics"]["total_return"] > 0.0
