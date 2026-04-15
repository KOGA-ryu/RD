from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from app.backtesting import run_rule_baseline_pipeline
from app.db.init_db import init_db
from app.db.prediction_schema_compat import ensure_prediction_schema_compat, load_expected_prediction_schema
from tests.backtesting.test_rule_baseline import _build_rule_baseline_parent


OLD_PREDICTION_SCHEMA_SQL = """
CREATE TABLE prediction_runs (
    prediction_run_id TEXT PRIMARY KEY,
    model_artifact_id TEXT NOT NULL,
    dataset_build_id TEXT NOT NULL,
    prediction_spec_id TEXT NOT NULL,
    prediction_spec_version TEXT NOT NULL,
    selected_fold_list_json TEXT NOT NULL,
    selected_split_list_json TEXT NOT NULL,
    feature_column_list_json TEXT NOT NULL,
    output_column_list_json TEXT NOT NULL,
    row_count_by_fold_and_split_json TEXT NOT NULL,
    excluded_membership_count_total INTEGER NOT NULL,
    excluded_membership_count_by_reason_json TEXT NOT NULL,
    prediction_artifact_ids_json TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    code_version TEXT,
    environment_reference TEXT,
    run_started_at TEXT NOT NULL,
    run_completed_at TEXT NOT NULL
);
CREATE TABLE prediction_artifacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prediction_artifact_id TEXT NOT NULL,
    prediction_run_id TEXT NOT NULL,
    model_artifact_id TEXT NOT NULL,
    training_run_id TEXT NOT NULL,
    dataset_build_id TEXT NOT NULL,
    prediction_spec_id TEXT NOT NULL,
    prediction_spec_version TEXT NOT NULL,
    model_role TEXT NOT NULL,
    input_membership_selector_json TEXT NOT NULL,
    feature_column_list_json TEXT NOT NULL,
    output_column_list_json TEXT NOT NULL,
    class_ordering TEXT,
    missing_input_policy TEXT NOT NULL,
    deployability_policy TEXT NOT NULL,
    determinism_mode TEXT NOT NULL,
    row_count_total INTEGER NOT NULL,
    row_count_by_fold_and_split_json TEXT NOT NULL,
    excluded_membership_count_total INTEGER NOT NULL,
    excluded_membership_count_by_reason_json TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE prediction_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prediction_artifact_id TEXT NOT NULL,
    prediction_run_id TEXT NOT NULL,
    model_artifact_id TEXT NOT NULL,
    training_run_id TEXT NOT NULL,
    dataset_build_id TEXT NOT NULL,
    observation_id TEXT NOT NULL,
    fold_id TEXT NOT NULL,
    split_name TEXT NOT NULL,
    ticker TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    as_of_ts TEXT NOT NULL,
    prediction_available_ts TEXT,
    pred__forward_return_5 REAL NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE INDEX idx_prediction_runs_model_artifact_run_completed_at
ON prediction_runs (model_artifact_id, run_completed_at DESC, prediction_run_id DESC);
CREATE INDEX idx_prediction_runs_prediction_spec_run_completed_at
ON prediction_runs (prediction_spec_id, run_completed_at DESC, prediction_run_id DESC);
CREATE UNIQUE INDEX idx_prediction_artifacts_prediction_artifact_id
ON prediction_artifacts (prediction_artifact_id);
CREATE INDEX idx_prediction_artifacts_prediction_run_id
ON prediction_artifacts (prediction_run_id, created_at DESC, prediction_artifact_id DESC);
CREATE UNIQUE INDEX idx_prediction_rows_artifact_membership_key
ON prediction_rows (prediction_artifact_id, observation_id, fold_id, split_name);
CREATE INDEX idx_prediction_rows_artifact_fold_split_as_of_ts
ON prediction_rows (prediction_artifact_id, fold_id, split_name, as_of_ts ASC, ticker ASC, observation_id ASC);
"""


def test_prediction_schema_compat_repairs_non_empty_legacy_tables_with_backup(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy.sqlite3"
    _create_old_prediction_schema(db_path)
    _insert_old_prediction_rows(db_path)

    result = ensure_prediction_schema_compat(str(db_path), schema_path="app/db/schema.sql")

    assert result.repaired is True
    assert result.status == "repaired"
    assert result.backup_path is not None
    assert result.backup_metadata_path is not None
    assert Path(result.backup_path).exists()
    metadata = json.loads(Path(result.backup_metadata_path).read_text(encoding="utf-8"))
    assert metadata["repair_event_id"] == result.repair_event_id
    assert metadata["affected_tables"] == ["prediction_runs", "prediction_artifacts", "prediction_rows"]

    expected_schema = load_expected_prediction_schema("app/db/schema.sql")
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        _assert_prediction_tables_match_expected(conn, expected_schema)
        run_row = conn.execute(
            "SELECT prediction_source_family, score_semantics FROM prediction_runs"
        ).fetchone()
        artifact_row = conn.execute(
            "SELECT prediction_source_family, score_semantics, market_data_parent_id FROM prediction_artifacts"
        ).fetchone()
        prediction_row = conn.execute(
            "SELECT decision_ts, rank__momentum_score, pred__forward_return_20 FROM prediction_rows"
        ).fetchone()

    assert dict(run_row) == {
        "prediction_source_family": "trained_model",
        "score_semantics": "regression_forward_return",
    }
    assert dict(artifact_row) == {
        "prediction_source_family": "trained_model",
        "score_semantics": "regression_forward_return",
        "market_data_parent_id": None,
    }
    assert prediction_row["decision_ts"] == "2026-01-31T21:00:00Z"
    assert prediction_row["rank__momentum_score"] is None
    assert prediction_row["pred__forward_return_20"] is None


def test_prediction_schema_compat_repairs_empty_legacy_tables_without_backup(tmp_path: Path) -> None:
    db_path = tmp_path / "empty_legacy.sqlite3"
    _create_old_prediction_schema(db_path)

    result = ensure_prediction_schema_compat(str(db_path), schema_path="app/db/schema.sql")

    assert result.repaired is True
    assert result.backup_path is None
    assert result.backup_metadata_path is None


def test_prediction_schema_compat_is_noop_for_current_schema(tmp_path: Path) -> None:
    db_path = tmp_path / "current.sqlite3"
    init_db(str(db_path), "app/db/schema.sql")

    result = ensure_prediction_schema_compat(str(db_path), schema_path="app/db/schema.sql")

    assert result.status == "current"
    assert result.repaired is False
    assert result.backup_path is None
    assert not list(tmp_path.glob("*.backup.prediction_schema_compat.*.sqlite3"))


def test_prediction_schema_compat_rolls_back_failed_repair(tmp_path: Path) -> None:
    db_path = tmp_path / "broken.sqlite3"
    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE prediction_runs (
                prediction_run_id TEXT PRIMARY KEY,
                model_artifact_id TEXT NOT NULL
            );
            CREATE TABLE prediction_artifacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                prediction_artifact_id TEXT NOT NULL
            );
            CREATE TABLE prediction_rows (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                prediction_artifact_id TEXT NOT NULL
            );
            INSERT INTO prediction_runs (prediction_run_id, model_artifact_id)
            VALUES ('prun_broken', 'mart_broken');
            """
        )

    with pytest.raises((RuntimeError, sqlite3.IntegrityError)):
        ensure_prediction_schema_compat(str(db_path), schema_path="app/db/schema.sql")

    with sqlite3.connect(db_path) as conn:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(prediction_runs)").fetchall()]
        assert columns == ["prediction_run_id", "model_artifact_id"]
        assert conn.execute("SELECT COUNT(*) FROM prediction_runs").fetchone()[0] == 1
        assert conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name LIKE '__prediction_schema_compat_legacy__%'"
        ).fetchone()[0] == 0


def test_rule_baseline_repairs_legacy_prediction_schema_before_artifact_write(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=8,
    )
    _replace_prediction_tables_with_old_schema(db_path)

    result = run_rule_baseline_pipeline(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )

    assert result["prediction_schema_compat"]["repaired"] is True
    prediction_artifact = result["prediction_artifact"]
    assert prediction_artifact["prediction_source_family"] == "rule_strategy"
    assert prediction_artifact["score_semantics"] == "ordinal_rank_long_only"
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """
            SELECT pred__forward_return_5, rank__momentum_score
            FROM prediction_rows
            WHERE prediction_artifact_id = ?
            ORDER BY rank__momentum_score DESC
            LIMIT 1
            """,
            (prediction_artifact["prediction_artifact_id"],),
        ).fetchone()
    assert row["pred__forward_return_5"] is None
    assert row["rank__momentum_score"] is not None


def _create_old_prediction_schema(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.executescript(OLD_PREDICTION_SCHEMA_SQL)


def _replace_prediction_tables_with_old_schema(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            DROP TABLE IF EXISTS prediction_runs;
            DROP TABLE IF EXISTS prediction_artifacts;
            DROP TABLE IF EXISTS prediction_rows;
            """
        )
        conn.executescript(OLD_PREDICTION_SCHEMA_SQL)


def _insert_old_prediction_rows(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO prediction_runs (
                prediction_run_id, model_artifact_id, dataset_build_id, prediction_spec_id,
                prediction_spec_version, selected_fold_list_json, selected_split_list_json,
                feature_column_list_json, output_column_list_json, row_count_by_fold_and_split_json,
                excluded_membership_count_total, excluded_membership_count_by_reason_json,
                prediction_artifact_ids_json, content_hash, code_version, environment_reference,
                run_started_at, run_completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "prun_legacy",
                "mart_legacy",
                "dbld_legacy",
                "pspec_legacy",
                "1",
                '["fold_000"]',
                '["test"]',
                '["feature"]',
                '["pred__forward_return_5"]',
                '{"fold_000":{"test":1}}',
                0,
                "{}",
                '["part_legacy"]',
                "hash",
                None,
                None,
                "2026-01-31T21:00:00Z",
                "2026-01-31T21:01:00Z",
            ),
        )
        conn.execute(
            """
            INSERT INTO prediction_artifacts (
                prediction_artifact_id, prediction_run_id, model_artifact_id, training_run_id,
                dataset_build_id, prediction_spec_id, prediction_spec_version, model_role,
                input_membership_selector_json, feature_column_list_json, output_column_list_json,
                class_ordering, missing_input_policy, deployability_policy, determinism_mode,
                row_count_total, row_count_by_fold_and_split_json, excluded_membership_count_total,
                excluded_membership_count_by_reason_json, content_hash, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "part_legacy",
                "prun_legacy",
                "mart_legacy",
                "trun_legacy",
                "dbld_legacy",
                "pspec_legacy",
                "1",
                "fold_model",
                "{}",
                '["feature"]',
                '["pred__forward_return_5"]',
                None,
                "fail",
                "bar_close_available_at_as_of_ts",
                "deterministic",
                1,
                '{"fold_000":{"test":1}}',
                0,
                "{}",
                "hash",
                "2026-01-31T21:01:00Z",
            ),
        )
        conn.execute(
            """
            INSERT INTO prediction_rows (
                prediction_artifact_id, prediction_run_id, model_artifact_id, training_run_id,
                dataset_build_id, observation_id, fold_id, split_name, ticker, timeframe,
                as_of_ts, prediction_available_ts, pred__forward_return_5
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "part_legacy",
                "prun_legacy",
                "mart_legacy",
                "trun_legacy",
                "dbld_legacy",
                "obs_legacy",
                "fold_000",
                "test",
                "AAPL",
                "1d",
                "2026-01-31T21:00:00Z",
                "2026-01-31T21:00:00Z",
                0.01,
            ),
        )


def _assert_prediction_tables_match_expected(conn: sqlite3.Connection, expected_schema) -> None:
    for table_name, table_spec in expected_schema.items():
        observed_columns = [
            (row["name"], str(row["type"]).strip().upper(), int(row["notnull"]), row["dflt_value"], int(row["pk"]))
            for row in conn.execute(f'PRAGMA table_info("{table_name}")').fetchall()
        ]
        expected_columns = [
            (column.name, column.column_type, column.notnull, column.default_value, column.primary_key)
            for column in table_spec.columns
        ]
        assert observed_columns == expected_columns
