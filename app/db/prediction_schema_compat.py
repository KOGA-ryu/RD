from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.db.connection import get_connection


PREDICTION_SCHEMA_TABLES = ("prediction_runs", "prediction_artifacts", "prediction_rows")
LEGACY_REPAIR_PREFIX = "__prediction_schema_compat_legacy__"


@dataclass(frozen=True)
class ColumnSpec:
    name: str
    column_type: str
    notnull: int
    default_value: str | None
    primary_key: int


@dataclass(frozen=True)
class IndexSpec:
    name: str
    unique: int
    columns: tuple[str, ...]
    sql: str


@dataclass(frozen=True)
class TableSpec:
    name: str
    sql: str
    columns: tuple[ColumnSpec, ...]
    indexes: tuple[IndexSpec, ...]


@dataclass(frozen=True)
class PredictionSchemaCompatResult:
    status: str
    repaired: bool
    affected_tables: tuple[str, ...]
    backup_path: str | None
    backup_metadata_path: str | None
    repair_event_id: str | None
    canonical_schema_hash: str
    source_row_counts: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def ensure_prediction_schema_compat(
    db_path: str,
    schema_path: str = "app/db/schema.sql",
) -> PredictionSchemaCompatResult:
    """Reconcile legacy prediction tables with the current canonical schema."""

    expected_schema = load_expected_prediction_schema(schema_path)
    canonical_schema_hash = _canonical_schema_hash(expected_schema)
    with get_connection(db_path) as conn:
        affected_tables = _drifted_tables(conn, expected_schema)
        source_row_counts = _row_counts(conn)
    if not affected_tables:
        return PredictionSchemaCompatResult(
            status="current",
            repaired=False,
            affected_tables=(),
            backup_path=None,
            backup_metadata_path=None,
            repair_event_id=None,
            canonical_schema_hash=canonical_schema_hash,
            source_row_counts=source_row_counts,
        )

    repair_event_id = _build_repair_event_id()
    backup_path = None
    backup_metadata_path = None
    if any(source_row_counts.get(table_name, 0) > 0 for table_name in affected_tables):
        backup_path, backup_metadata_path = _write_backup(
            db_path=db_path,
            repair_event_id=repair_event_id,
            canonical_schema_hash=canonical_schema_hash,
            affected_tables=affected_tables,
            source_row_counts=source_row_counts,
        )

    with get_connection(db_path) as conn:
        _repair_prediction_tables_transactional(
            conn=conn,
            expected_schema=expected_schema,
            affected_tables=affected_tables,
            source_row_counts=source_row_counts,
        )

    with get_connection(db_path) as conn:
        final_affected_tables = _drifted_tables(conn, expected_schema)
        final_row_counts = _row_counts(conn)
    if final_affected_tables:
        raise RuntimeError(f"prediction schema repair did not reach canonical schema: {final_affected_tables}")

    return PredictionSchemaCompatResult(
        status="repaired",
        repaired=True,
        affected_tables=tuple(affected_tables),
        backup_path=backup_path,
        backup_metadata_path=backup_metadata_path,
        repair_event_id=repair_event_id,
        canonical_schema_hash=canonical_schema_hash,
        source_row_counts=final_row_counts,
    )


def load_expected_prediction_schema(schema_path: str) -> dict[str, TableSpec]:
    schema_sql = Path(schema_path).read_text(encoding="utf-8")
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(schema_sql)
        return {table_name: _read_table_spec(conn, table_name) for table_name in PREDICTION_SCHEMA_TABLES}
    finally:
        conn.close()


def _repair_prediction_tables_transactional(
    *,
    conn: sqlite3.Connection,
    expected_schema: dict[str, TableSpec],
    affected_tables: list[str],
    source_row_counts: dict[str, int],
) -> None:
    legacy_tables: dict[str, str] = {}
    live_index_names: dict[str, list[str]] = {}
    try:
        conn.execute("BEGIN IMMEDIATE")
        current_affected_tables = _drifted_tables(conn, expected_schema)
        if current_affected_tables != affected_tables:
            raise RuntimeError("prediction schema drift changed before repair transaction")
        current_row_counts = _row_counts(conn)
        for table_name in PREDICTION_SCHEMA_TABLES:
            if current_row_counts.get(table_name, 0) != source_row_counts.get(table_name, 0):
                raise RuntimeError(f"prediction row count changed before repair transaction: {table_name}")

        for table_name in affected_tables:
            legacy_table_name = f"{LEGACY_REPAIR_PREFIX}{table_name}"
            legacy_tables[table_name] = legacy_table_name
            if _table_exists(conn, legacy_table_name):
                raise RuntimeError(f"repair legacy table already exists: {legacy_table_name}")
            live_index_names[table_name] = _explicit_index_names(conn, table_name)
            if _table_exists(conn, table_name):
                conn.execute(f'ALTER TABLE "{table_name}" RENAME TO "{legacy_table_name}"')
                for index_name in live_index_names[table_name]:
                    conn.execute(f'DROP INDEX IF EXISTS "{index_name}"')

        for table_name in affected_tables:
            conn.execute(expected_schema[table_name].sql)
        for table_name in affected_tables:
            for index_spec in expected_schema[table_name].indexes:
                conn.execute(index_spec.sql)

        for table_name in affected_tables:
            legacy_table_name = legacy_tables[table_name]
            if _table_exists(conn, legacy_table_name):
                _copy_legacy_rows(conn, legacy_table_name, expected_schema[table_name])

        _verify_repaired_tables(
            conn=conn,
            expected_schema=expected_schema,
            affected_tables=affected_tables,
            source_row_counts=source_row_counts,
        )

        for legacy_table_name in legacy_tables.values():
            if _table_exists(conn, legacy_table_name):
                conn.execute(f'DROP TABLE "{legacy_table_name}"')
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def _copy_legacy_rows(conn: sqlite3.Connection, legacy_table_name: str, table_spec: TableSpec) -> None:
    legacy_columns = _table_column_map(conn, legacy_table_name)
    insert_columns: list[str] = []
    select_expressions: list[str] = []
    for column in table_spec.columns:
        if column.name == "id" and column.name not in legacy_columns:
            continue
        expression = _copy_expression_for_column(column.name, legacy_columns)
        if expression is None and column.notnull:
            raise RuntimeError(f"no legacy copy expression for required column: {table_spec.name}.{column.name}")
        if expression is None:
            continue
        insert_columns.append(column.name)
        select_expressions.append(expression)

    if not insert_columns:
        return
    quoted_insert_columns = ", ".join(f'"{column_name}"' for column_name in insert_columns)
    select_sql = ", ".join(select_expressions)
    conn.execute(
        f'INSERT INTO "{table_spec.name}" ({quoted_insert_columns}) SELECT {select_sql} FROM "{legacy_table_name}"'
    )


def _copy_expression_for_column(column_name: str, legacy_columns: dict[str, ColumnSpec]) -> str | None:
    if column_name in legacy_columns:
        return f'"{column_name}"'
    if column_name == "prediction_source_family":
        return "'trained_model'"
    if column_name == "score_semantics":
        return "'regression_forward_return'"
    if column_name == "decision_ts" and "as_of_ts" in legacy_columns:
        return '"as_of_ts"'
    return "NULL"


def _verify_repaired_tables(
    *,
    conn: sqlite3.Connection,
    expected_schema: dict[str, TableSpec],
    affected_tables: list[str],
    source_row_counts: dict[str, int],
) -> None:
    final_drifted_tables = _drifted_tables(conn, expected_schema)
    unexpected_drift = [table_name for table_name in affected_tables if table_name in final_drifted_tables]
    if unexpected_drift:
        raise RuntimeError(f"repaired prediction tables do not match canonical schema: {unexpected_drift}")
    for table_name in affected_tables:
        final_count = _table_row_count(conn, table_name)
        if final_count != source_row_counts.get(table_name, 0):
            raise RuntimeError(f"prediction row count mismatch after repair: {table_name}")
        _verify_required_columns(conn, expected_schema[table_name])


def _verify_required_columns(conn: sqlite3.Connection, table_spec: TableSpec) -> None:
    for column in table_spec.columns:
        if not column.notnull:
            continue
        null_count = conn.execute(
            f'SELECT COUNT(*) AS count_total FROM "{table_spec.name}" WHERE "{column.name}" IS NULL'
        ).fetchone()["count_total"]
        if int(null_count) != 0:
            raise RuntimeError(f"required prediction column contains NULL after repair: {table_spec.name}.{column.name}")


def _drifted_tables(conn: sqlite3.Connection, expected_schema: dict[str, TableSpec]) -> list[str]:
    drifted: list[str] = []
    for table_name, expected_table in expected_schema.items():
        if not _table_exists(conn, table_name) or _read_table_spec(conn, table_name) != expected_table:
            drifted.append(table_name)
    return drifted


def _read_table_spec(conn: sqlite3.Connection, table_name: str) -> TableSpec:
    table_row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    ).fetchone()
    if table_row is None:
        raise RuntimeError(f"missing table: {table_name}")
    return TableSpec(
        name=table_name,
        sql=_normalize_sql(str(table_row["sql"])),
        columns=tuple(_read_columns(conn, table_name)),
        indexes=tuple(_read_indexes(conn, table_name)),
    )


def _read_columns(conn: sqlite3.Connection, table_name: str) -> list[ColumnSpec]:
    return [
        ColumnSpec(
            name=str(row["name"]),
            column_type=str(row["type"]).strip().upper(),
            notnull=int(row["notnull"]),
            default_value=None if row["dflt_value"] is None else str(row["dflt_value"]).strip(),
            primary_key=int(row["pk"]),
        )
        for row in conn.execute(f'PRAGMA table_info("{table_name}")').fetchall()
    ]


def _read_indexes(conn: sqlite3.Connection, table_name: str) -> list[IndexSpec]:
    index_specs: list[IndexSpec] = []
    for row in conn.execute(f'PRAGMA index_list("{table_name}")').fetchall():
        index_name = str(row["name"])
        if index_name.startswith("sqlite_autoindex_"):
            continue
        sql_row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'index' AND name = ?",
            (index_name,),
        ).fetchone()
        if sql_row is None or sql_row["sql"] is None:
            continue
        index_columns = tuple(
            str(index_row["name"])
            for index_row in conn.execute(f'PRAGMA index_info("{index_name}")').fetchall()
        )
        index_specs.append(
            IndexSpec(
                name=index_name,
                unique=int(row["unique"]),
                columns=index_columns,
                sql=_normalize_sql(str(sql_row["sql"])),
            )
        )
    return sorted(index_specs, key=lambda spec: spec.name)


def _table_column_map(conn: sqlite3.Connection, table_name: str) -> dict[str, ColumnSpec]:
    return {column.name: column for column in _read_columns(conn, table_name)}


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    ).fetchone()
    return row is not None


def _explicit_index_names(conn: sqlite3.Connection, table_name: str) -> list[str]:
    if not _table_exists(conn, table_name):
        return []
    return [
        str(row["name"])
        for row in conn.execute(f'PRAGMA index_list("{table_name}")').fetchall()
        if not str(row["name"]).startswith("sqlite_autoindex_")
    ]


def _row_counts(conn: sqlite3.Connection) -> dict[str, int]:
    return {
        table_name: _table_row_count(conn, table_name) if _table_exists(conn, table_name) else 0
        for table_name in PREDICTION_SCHEMA_TABLES
    }


def _table_row_count(conn: sqlite3.Connection, table_name: str) -> int:
    return int(conn.execute(f'SELECT COUNT(*) AS count_total FROM "{table_name}"').fetchone()["count_total"])


def _write_backup(
    *,
    db_path: str,
    repair_event_id: str,
    canonical_schema_hash: str,
    affected_tables: list[str],
    source_row_counts: dict[str, int],
) -> tuple[str, str]:
    source_path = Path(db_path)
    source_hash = _file_hash(source_path)[:8] if source_path.exists() else "missingdb"
    timestamp = _utc_timestamp()
    backup_path = source_path.with_name(
        f"{source_path.name}.backup.prediction_schema_compat.{timestamp}.{source_hash}.sqlite3"
    )
    metadata_path = Path(f"{backup_path}.json")
    backup_path.parent.mkdir(parents=True, exist_ok=True)

    source = sqlite3.connect(str(source_path))
    target = sqlite3.connect(str(backup_path))
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    if not backup_path.exists() or backup_path.stat().st_size == 0:
        raise RuntimeError(f"prediction schema backup was not created: {backup_path}")

    metadata = {
        "repair_event_id": repair_event_id,
        "source_db_path": str(source_path.resolve()),
        "backup_path": str(backup_path.resolve()),
        "canonical_schema_hash": canonical_schema_hash,
        "affected_tables": affected_tables,
        "source_row_counts": source_row_counts,
        "created_at": timestamp,
    }
    metadata_path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return str(backup_path), str(metadata_path)


def _canonical_schema_hash(expected_schema: dict[str, TableSpec]) -> str:
    payload = {
        table_name: asdict(table_spec)
        for table_name, table_spec in sorted(expected_schema.items(), key=lambda item: item[0])
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _build_repair_event_id() -> str:
    return f"pred_schema_repair_{_utc_timestamp()}"


def _utc_timestamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")


def _normalize_sql(sql: str) -> str:
    return " ".join(sql.strip().split())


__all__ = [
    "PredictionSchemaCompatResult",
    "ensure_prediction_schema_compat",
    "load_expected_prediction_schema",
]
