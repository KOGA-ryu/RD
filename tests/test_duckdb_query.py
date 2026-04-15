from __future__ import annotations

from pathlib import Path
from shutil import copy

from app.backtesting import run_backtest_pipeline
from app.duckdb_support import connect_rudedude_duckdb, run_duckdb_sql
from app.market_data import run_import


def test_run_duckdb_sql_can_query_rudedude_sqlite_database(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    copy("tests/fixtures/dataset_daily_12.csv", input_dir / "feature.csv")
    db_path = tmp_path / "stock_data.sqlite3"
    run_backtest_pipeline(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="duckdb-query-test-001",
    )

    rows = run_duckdb_sql(
        db_path=str(db_path),
        sql=(
            "SELECT ticker, COUNT(*) AS row_count "
            "FROM rudedude_sqlite.price_bars "
            "GROUP BY ticker "
            "ORDER BY ticker"
        ),
    )

    assert rows == [{"ticker": "FEATURE", "row_count": 12}]


def test_connect_rudedude_duckdb_attaches_sqlite_schema(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    copy("tests/fixtures/valid_daily.csv", input_dir / "valid_daily.csv")
    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="duckdb-query-test-002",
    )

    connection = connect_rudedude_duckdb(db_path=str(db_path))
    try:
        counts = connection.execute("SELECT COUNT(*) FROM rudedude_sqlite.import_runs").fetchall()
        tables = connection.execute("SHOW ALL TABLES").fetchall()
    finally:
        connection.close()

    assert counts == [(1,)]
    assert any(row[0] == "rudedude_sqlite" and row[2] == "import_runs" for row in tables)
