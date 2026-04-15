from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb


DEFAULT_SQLITE_SCHEMA = "rudedude_sqlite"


def connect_rudedude_duckdb(
    *,
    db_path: str,
    catalog_path: str = ":memory:",
    sqlite_schema: str = DEFAULT_SQLITE_SCHEMA,
) -> duckdb.DuckDBPyConnection:
    connection = duckdb.connect(database=catalog_path)
    connection.execute("INSTALL sqlite")
    connection.execute("LOAD sqlite")
    escaped_db_path = _escape_sql_literal(str(Path(db_path).resolve()))
    connection.execute(f"ATTACH '{escaped_db_path}' AS {sqlite_schema} (TYPE sqlite)")
    return connection


def run_duckdb_sql(
    *,
    db_path: str,
    sql: str,
    catalog_path: str = ":memory:",
    sqlite_schema: str = DEFAULT_SQLITE_SCHEMA,
) -> list[dict[str, Any]]:
    connection = connect_rudedude_duckdb(
        db_path=db_path,
        catalog_path=catalog_path,
        sqlite_schema=sqlite_schema,
    )
    try:
        result = connection.execute(sql)
        columns = [description[0] for description in result.description]
        rows = result.fetchall()
    finally:
        connection.close()
    return [dict(zip(columns, row, strict=True)) for row in rows]


def render_query_rows(rows: list[dict[str, Any]]) -> str:
    return json.dumps(rows, indent=2, sort_keys=True, default=str)


def _escape_sql_literal(value: str) -> str:
    return value.replace("'", "''")


__all__ = [
    "DEFAULT_SQLITE_SCHEMA",
    "connect_rudedude_duckdb",
    "render_query_rows",
    "run_duckdb_sql",
]
