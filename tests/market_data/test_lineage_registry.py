from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.market_data import import_runner
from app.market_data.artifacts import get_import_run_summary
from app.market_data.ids import build_import_run_id
from app.market_data.import_runner import run_import
from app.market_data.lineage_registry import (
    get_lineage_registry_entry,
    get_registry_entry,
    list_lineage_children,
    list_lineage_materializations,
    list_lineage_parents,
    list_materialization_records,
    list_parent_edges,
)


def test_completed_market_data_run_registers_registry_entries_parent_edges_and_materializations(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    valid_fixture = Path("tests/fixtures/valid_daily.csv")
    invalid_fixture = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(valid_fixture, input_dir / "a_valid_daily.csv")
    shutil.copy(invalid_fixture, input_dir / "b_invalid_ohlc.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-lineage-registry-001",
    )

    import_run_summary = get_import_run_summary(str(db_path), "test-lineage-registry-001")

    with get_connection(str(db_path)) as conn:
        raw_batch_entry = get_registry_entry(conn, import_run_summary.raw_market_data_batch_id)
        spec_entry = get_registry_entry(conn, import_run_summary.canonical_bar_spec_id)
        import_run_entry = get_registry_entry(conn, import_run_summary.import_run_id)
        canonical_entry = get_registry_entry(conn, import_run_summary.canonical_bar_set_id)
        rejected_entry = get_registry_entry(conn, import_run_summary.rejected_raw_row_log_id)

        assert raw_batch_entry is not None
        assert raw_batch_entry["object_class"] == "raw_market_data_batch"
        assert raw_batch_entry["id_family"] == "deterministic_artifact"
        assert raw_batch_entry["lifecycle_state"] == "complete"
        assert raw_batch_entry["direct_parent_map"] == {}

        assert spec_entry is not None
        assert spec_entry["object_class"] == "canonical_bar_spec"
        assert spec_entry["id_family"] == "definition_or_config"
        assert spec_entry["lifecycle_state"] == "complete"
        assert spec_entry["direct_parent_map"] == {}

        assert import_run_entry is not None
        assert import_run_entry["object_class"] == "import_run"
        assert import_run_entry["id_family"] == "execution_run"
        assert import_run_entry["lifecycle_state"] == "completed"
        assert import_run_entry["direct_parent_map"] == {
            "canonical_bar_spec_id": import_run_summary.canonical_bar_spec_id,
            "raw_market_data_batch_id": import_run_summary.raw_market_data_batch_id,
        }
        assert import_run_entry["summary"]["canonical_bar_set_id"] == import_run_summary.canonical_bar_set_id
        assert import_run_entry["summary"]["rejected_raw_row_log_id"] == import_run_summary.rejected_raw_row_log_id

        assert canonical_entry is not None
        assert canonical_entry["object_class"] == "canonical_bar_set"
        assert canonical_entry["direct_parent_map"] == {
            "canonical_bar_spec_id": import_run_summary.canonical_bar_spec_id,
            "raw_market_data_batch_id": import_run_summary.raw_market_data_batch_id,
        }

        assert rejected_entry is not None
        assert rejected_entry["object_class"] == "rejected_raw_row_log"
        assert rejected_entry["direct_parent_map"] == {
            "import_run_id": import_run_summary.import_run_id,
        }

        import_run_edges = list_parent_edges(conn, import_run_summary.import_run_id)
        canonical_edges = list_parent_edges(conn, import_run_summary.canonical_bar_set_id)
        rejected_edges = list_parent_edges(conn, import_run_summary.rejected_raw_row_log_id)

        assert import_run_edges == [
            {
                "child_typed_id": import_run_summary.import_run_id,
                "parent_role": "canonical_bar_spec_id",
                "parent_typed_id": import_run_summary.canonical_bar_spec_id,
            },
            {
                "child_typed_id": import_run_summary.import_run_id,
                "parent_role": "raw_market_data_batch_id",
                "parent_typed_id": import_run_summary.raw_market_data_batch_id,
            },
        ]
        assert canonical_edges == [
            {
                "child_typed_id": import_run_summary.canonical_bar_set_id,
                "parent_role": "canonical_bar_spec_id",
                "parent_typed_id": import_run_summary.canonical_bar_spec_id,
            },
            {
                "child_typed_id": import_run_summary.canonical_bar_set_id,
                "parent_role": "raw_market_data_batch_id",
                "parent_typed_id": import_run_summary.raw_market_data_batch_id,
            },
        ]
        assert rejected_edges == [
            {
                "child_typed_id": import_run_summary.rejected_raw_row_log_id,
                "parent_role": "import_run_id",
                "parent_typed_id": import_run_summary.import_run_id,
            },
        ]

        raw_batch_materializations = list_materialization_records(conn, import_run_summary.raw_market_data_batch_id)
        import_run_materializations = list_materialization_records(conn, import_run_summary.import_run_id)
        canonical_materializations = list_materialization_records(conn, import_run_summary.canonical_bar_set_id)
        rejected_materializations = list_materialization_records(conn, import_run_summary.rejected_raw_row_log_id)

        assert len(raw_batch_materializations) == 1
        assert raw_batch_materializations[0]["producer_run_id"] is None
        assert raw_batch_materializations[0]["storage_references"]["manifest_path"].endswith("manifest.json")

        assert len(import_run_materializations) == 1
        assert import_run_materializations[0]["producer_run_id"] == import_run_summary.import_run_id
        assert import_run_materializations[0]["storage_references"]["manifest_path"].endswith("manifest.json")

        assert len(canonical_materializations) == 1
        assert canonical_materializations[0]["producer_run_id"] == import_run_summary.import_run_id
        assert canonical_materializations[0]["storage_references"]["rows_path"].endswith("rows.jsonl")

        assert len(rejected_materializations) == 1
        assert rejected_materializations[0]["producer_run_id"] == import_run_summary.import_run_id
        assert rejected_materializations[0]["storage_references"]["entries_path"].endswith("entries.jsonl")


def test_lineage_registry_public_read_helpers_support_forward_and_reverse_queries(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    valid_fixture = Path("tests/fixtures/valid_daily.csv")
    invalid_fixture = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(valid_fixture, input_dir / "a_valid_daily.csv")
    shutil.copy(invalid_fixture, input_dir / "b_invalid_ohlc.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-lineage-registry-reads-001",
    )

    import_run_summary = get_import_run_summary(str(db_path), "test-lineage-registry-reads-001")

    import_run_entry = get_lineage_registry_entry(str(db_path), import_run_summary.import_run_id)
    import_run_parents = list_lineage_parents(str(db_path), import_run_summary.import_run_id)
    spec_children = list_lineage_children(
        str(db_path),
        import_run_summary.canonical_bar_spec_id,
    )
    spec_import_run_children = list_lineage_children(
        str(db_path),
        import_run_summary.canonical_bar_spec_id,
        child_object_class="import_run",
    )
    import_run_children = list_lineage_children(
        str(db_path),
        import_run_summary.import_run_id,
    )
    canonical_materializations = list_lineage_materializations(
        str(db_path),
        import_run_summary.canonical_bar_set_id,
    )

    assert import_run_entry is not None
    assert import_run_entry["typed_id"] == import_run_summary.import_run_id
    assert import_run_entry["object_class"] == "import_run"
    assert import_run_parents == [
        {
            "child_typed_id": import_run_summary.import_run_id,
            "parent_role": "canonical_bar_spec_id",
            "parent_typed_id": import_run_summary.canonical_bar_spec_id,
        },
        {
            "child_typed_id": import_run_summary.import_run_id,
            "parent_role": "raw_market_data_batch_id",
            "parent_typed_id": import_run_summary.raw_market_data_batch_id,
        },
    ]
    assert any(child["child_typed_id"] == import_run_summary.import_run_id for child in spec_children)
    assert spec_import_run_children == [
        {
            "child_typed_id": import_run_summary.import_run_id,
            "parent_role": "canonical_bar_spec_id",
            "parent_typed_id": import_run_summary.canonical_bar_spec_id,
        },
    ]
    assert import_run_children == [
        {
            "child_typed_id": import_run_summary.rejected_raw_row_log_id,
            "parent_role": "import_run_id",
            "parent_typed_id": import_run_summary.import_run_id,
        },
    ]
    assert len(canonical_materializations) == 1
    assert canonical_materializations[0]["typed_id"] == import_run_summary.canonical_bar_set_id


def test_failed_run_after_raw_batch_materialization_registers_failed_import_run_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    valid_fixture = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(valid_fixture, input_dir / "a_valid_daily.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    original_parse_csv_file = import_runner.parse_csv_file
    seen_paths: list[str] = []

    def fail_parse_after_raw_batch(source_object_path: str) -> list[dict[str, str]]:
        seen_paths.append(source_object_path)
        raise RuntimeError("forced parse failure after raw batch materialization")

    monkeypatch.setattr(import_runner, "parse_csv_file", fail_parse_after_raw_batch)

    with pytest.raises(RuntimeError, match="forced parse failure after raw batch materialization"):
        run_import(
            input_dir=str(input_dir),
            db_path=str(db_path),
            schema_path="app/db/schema.sql",
            import_batch_id="test-lineage-registry-failed-001",
        )

    assert seen_paths == [str(input_dir / "a_valid_daily.csv")]

    monkeypatch.setattr(import_runner, "parse_csv_file", original_parse_csv_file)

    raw_batch_dirs = list((tmp_path / "market_data_artifacts" / "raw_market_data_batches").iterdir())
    assert len(raw_batch_dirs) == 1
    raw_batch_manifest = (raw_batch_dirs[0] / "manifest.json").read_text(encoding="utf-8")
    assert raw_batch_manifest

    with get_connection(str(db_path)) as conn:
        run_row = conn.execute(
            """
            SELECT status, stage_failed, rows_parsed, rows_valid, rows_invalid, rows_inserted
            FROM import_runs
            WHERE import_batch_id = ?
            """,
            ("test-lineage-registry-failed-001",),
        ).fetchone()

        assert dict(run_row) == {
            "status": "failed",
            "stage_failed": "parse",
            "rows_parsed": 0,
            "rows_valid": 0,
            "rows_invalid": 0,
            "rows_inserted": 0,
        }

        import_run_id = build_import_run_id("test-lineage-registry-failed-001")
        import_run_entry = get_registry_entry(conn, import_run_id)
        assert import_run_entry is not None
        assert import_run_entry["object_class"] == "import_run"
        assert import_run_entry["lifecycle_state"] == "failed"
        assert import_run_entry["summary"]["canonical_bar_set_id"] is None
        assert import_run_entry["summary"]["rejected_raw_row_log_id"] is None
        assert import_run_entry["runtime"]["failure_class"] == "RuntimeError"
        assert import_run_entry["runtime"]["failure_message"] == "forced parse failure after raw batch materialization"

        parent_edges = list_parent_edges(conn, import_run_id)
        assert len(parent_edges) == 2

        canonical_children = list_lineage_children(
            str(db_path),
            import_run_entry["direct_parent_map"]["raw_market_data_batch_id"],
            child_object_class="canonical_bar_set",
        )
        assert canonical_children == []
