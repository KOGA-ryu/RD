from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.label_store import (
    get_default_label_spec,
    get_label_row,
    get_label_rows,
    get_label_set_manifest,
    get_label_set_summary,
    get_label_spec,
    get_label_store_artifact_root,
    list_label_set_artifact_rows,
    list_label_set_summaries_for_canonical_bar_set,
    list_label_set_summaries_for_label_spec,
    list_lineage_children,
    list_lineage_materializations,
    list_lineage_parents,
    materialize_label_set,
    verify_label_set,
    verify_label_sets_for_canonical_bar_set,
    verify_label_sets_for_label_spec,
)
from app.market_data import get_import_run_summary, run_import


def test_label_store_materializes_expected_rows_and_manifest(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")

    artifact = materialize_label_set(
        db_path=str(db_path),
        canonical_bar_set_id=canonical_bar_set_id,
    )

    label_spec = get_default_label_spec()
    label_set_summary = get_label_set_summary(str(db_path), artifact["label_set_id"])
    label_set_manifest = get_label_set_manifest(str(db_path), artifact["label_set_id"])
    first_row = get_label_row(
        db_path=str(db_path),
        label_set_id=artifact["label_set_id"],
        ticker="FEATURE",
        timeframe="1d",
        as_of_ts="2024-01-01T00:00:00Z",
    )
    second_row = get_label_row(
        db_path=str(db_path),
        label_set_id=artifact["label_set_id"],
        ticker="FEATURE",
        timeframe="1d",
        as_of_ts="2024-01-02T00:00:00Z",
    )

    assert artifact["label_set_id"].startswith("lset_")
    assert label_set_manifest["label_spec_id"] == label_spec.label_spec_id
    assert label_set_manifest["canonical_bar_set_id"] == canonical_bar_set_id
    assert label_set_manifest["source_observation_count"] == 7
    assert label_set_manifest["emitted_row_count"] == 2
    assert label_set_manifest["excluded_row_count_total"] == 5
    assert label_set_manifest["excluded_row_count_by_reason"] == {"incomplete_horizon": 5}
    assert label_set_manifest["null_count_by_label"] == {"forward_return_5": 0}
    assert label_set_summary.label_spec_id == label_spec.label_spec_id
    assert label_set_summary.label_column_list == label_spec.label_column_list

    assert first_row is not None
    assert first_row.label_window_start_ts == "2024-01-02T00:00:00Z"
    assert first_row.label_window_end_ts == "2024-01-06T00:00:00Z"
    assert first_row.forward_return_5 == pytest.approx(15.0 / 10.0 - 1.0, abs=1e-12)

    assert second_row is not None
    assert second_row.label_window_start_ts == "2024-01-03T00:00:00Z"
    assert second_row.label_window_end_ts == "2024-01-07T00:00:00Z"
    assert second_row.forward_return_5 == pytest.approx(16.0 / 11.0 - 1.0, abs=1e-12)


def test_label_store_artifact_rows_use_canonical_float_serialization(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)

    artifact_rows = list_label_set_artifact_rows(str(db_path), artifact["label_set_id"])

    assert artifact_rows[0].label_set_id == artifact["label_set_id"]
    assert artifact_rows[0].forward_return_5 == pytest.approx(0.5, abs=1e-12)
    assert artifact_rows[1].forward_return_5 == pytest.approx(0.454545454545, abs=1e-12)


def test_label_store_range_retrieval_is_ordered_and_exact_keyed(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)

    rows = get_label_rows(
        db_path=str(db_path),
        label_set_id=artifact["label_set_id"],
        ticker="feature",
        timeframe="1d",
        start_ts="2024-01-01T00:00:00Z",
        end_ts="2024-01-02T00:00:00Z",
    )
    limited_rows = get_label_rows(
        db_path=str(db_path),
        label_set_id=artifact["label_set_id"],
        ticker="FEATURE",
        timeframe="1d",
        start_ts=None,
        end_ts=None,
        limit=1,
    )

    assert [row.as_of_ts for row in rows] == [
        "2024-01-01T00:00:00Z",
        "2024-01-02T00:00:00Z",
    ]
    assert [row.as_of_ts for row in limited_rows] == ["2024-01-01T00:00:00Z"]


def test_label_store_is_anchor_and_horizon_correct_for_first_emitted_row(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)

    first_row = get_label_row(
        db_path=str(db_path),
        label_set_id=artifact["label_set_id"],
        ticker="FEATURE",
        timeframe="1d",
        as_of_ts="2024-01-01T00:00:00Z",
    )

    assert first_row is not None
    assert first_row.label_window_start_ts == "2024-01-02T00:00:00Z"
    assert first_row.label_window_end_ts == "2024-01-06T00:00:00Z"
    assert first_row.forward_return_5 == pytest.approx(0.5, abs=1e-12)


def test_label_store_fails_deterministically_for_non_positive_close(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_zero_close.csv")

    with pytest.raises(ValueError, match="close must be > 0 for label materialization"):
        materialize_label_set(
            db_path=str(db_path),
            canonical_bar_set_id=canonical_bar_set_id,
        )


def test_label_store_fails_for_incompatible_canonical_parent_manifest(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    label_store_root = get_label_store_artifact_root(str(db_path))
    canonical_manifest_path = (
        label_store_root.parent
        / "market_data_artifacts"
        / "canonical_bar_sets"
        / canonical_bar_set_id.removeprefix("cbs_")
        / "manifest.json"
    )
    canonical_manifest = json.loads(canonical_manifest_path.read_text(encoding="utf-8"))
    canonical_manifest["ts_timezone"] = "America/New_York"
    canonical_manifest_path.write_text(json.dumps(canonical_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="canonical parent field ts_timezone must be UTC"):
        materialize_label_set(
            db_path=str(db_path),
            canonical_bar_set_id=canonical_bar_set_id,
        )


def test_label_store_fails_for_duplicate_parent_observation_key(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    label_store_root = get_label_store_artifact_root(str(db_path))
    canonical_rows_path = (
        label_store_root.parent
        / "market_data_artifacts"
        / "canonical_bar_sets"
        / canonical_bar_set_id.removeprefix("cbs_")
        / "rows.jsonl"
    )
    canonical_row_payloads = [
        json.loads(line)
        for line in canonical_rows_path.read_text(encoding="utf-8").splitlines()
        if line
    ]
    canonical_row_payloads.append(canonical_row_payloads[-1])
    canonical_rows_path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in canonical_row_payloads),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="duplicate parent rows make the observation key ambiguous"):
        materialize_label_set(
            db_path=str(db_path),
            canonical_bar_set_id=canonical_bar_set_id,
        )


def test_label_store_rebuild_is_deterministic_by_label_set_id(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")

    first_artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    second_artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)

    assert first_artifact["label_set_id"] == second_artifact["label_set_id"]
    assert first_artifact["content_hash"] == second_artifact["content_hash"]


def test_label_store_registry_and_parent_edges_are_correct(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    label_spec = get_default_label_spec()

    label_parents = list_lineage_parents(str(db_path), artifact["label_set_id"])
    spec_children = list_lineage_children(str(db_path), label_spec.label_spec_id, child_object_class="label_set")
    canonical_children = list_lineage_children(str(db_path), canonical_bar_set_id, child_object_class="label_set")
    materializations = list_lineage_materializations(str(db_path), artifact["label_set_id"])

    assert label_parents == [
        {
            "child_typed_id": artifact["label_set_id"],
            "parent_role": "canonical_bar_set_id",
            "parent_typed_id": canonical_bar_set_id,
        },
        {
            "child_typed_id": artifact["label_set_id"],
            "parent_role": "label_spec_id",
            "parent_typed_id": label_spec.label_spec_id,
        },
    ]
    assert spec_children == [
        {
            "child_typed_id": artifact["label_set_id"],
            "parent_role": "label_spec_id",
            "parent_typed_id": label_spec.label_spec_id,
        },
    ]
    assert canonical_children == [
        {
            "child_typed_id": artifact["label_set_id"],
            "parent_role": "canonical_bar_set_id",
            "parent_typed_id": canonical_bar_set_id,
        },
    ]
    assert len(materializations) == 1
    assert materializations[0]["typed_id"] == artifact["label_set_id"]
    assert materializations[0]["producer_run_id"] is None
    assert materializations[0]["storage_references"]["rows_path"].endswith("rows.jsonl")


def test_label_store_summary_filters_by_spec_and_canonical_parent(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    label_spec = get_default_label_spec()

    by_spec = list_label_set_summaries_for_label_spec(str(db_path), label_spec.label_spec_id)
    by_canonical = list_label_set_summaries_for_canonical_bar_set(str(db_path), canonical_bar_set_id)

    assert [summary.label_set_id for summary in by_spec] == [artifact["label_set_id"]]
    assert [summary.label_set_id for summary in by_canonical] == [artifact["label_set_id"]]
    assert get_label_spec(label_spec.label_spec_id).label_spec_id == label_spec.label_spec_id


def test_label_store_retrieval_and_spec_lookup_are_strict_about_identity(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)

    with pytest.raises(ValueError, match="label_set_id is required"):
        get_label_rows(
            db_path=str(db_path),
            label_set_id="not-a-typed-id",
            ticker="FEATURE",
            timeframe="1d",
            start_ts=None,
            end_ts=None,
        )

    with pytest.raises(ValueError, match="ticker is required"):
        get_label_row(
            db_path=str(db_path),
            label_set_id=artifact["label_set_id"],
            ticker="  ",
            timeframe="1d",
            as_of_ts="2024-01-01T00:00:00Z",
        )

    with pytest.raises(KeyError, match="unknown label_spec_id"):
        get_label_spec("lspec_unknown")


def test_label_set_verification_passes_for_valid_materialized_artifact(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    label_spec = get_default_label_spec()

    verification = verify_label_set(str(db_path), artifact["label_set_id"])
    batch_verification = verify_label_sets_for_label_spec(str(db_path), label_spec.label_spec_id)
    canonical_batch_verification = verify_label_sets_for_canonical_bar_set(str(db_path), canonical_bar_set_id)

    assert verification is not None
    assert verification.ok is True
    assert verification.issues == ()
    assert batch_verification.label_set_count_checked == 1
    assert batch_verification.ok is True
    assert canonical_batch_verification.label_set_count_checked == 1
    assert canonical_batch_verification.ok is True
    assert [item.label_set_id for item in batch_verification.verifications] == [artifact["label_set_id"]]
    assert [item.label_set_id for item in canonical_batch_verification.verifications] == [artifact["label_set_id"]]


def test_label_set_verification_detects_corrupted_label_row_payload(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    rows_path = (
        get_label_store_artifact_root(str(db_path))
        / "label_sets"
        / artifact["content_hash"]
        / "rows.jsonl"
    )
    row_payloads = [json.loads(line) for line in rows_path.read_text(encoding="utf-8").splitlines() if line]
    row_payloads[0]["forward_return_5"] = "999.000000000000"
    rows_path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in row_payloads), encoding="utf-8")

    verification = verify_label_set(str(db_path), artifact["label_set_id"])

    assert verification is not None
    assert verification.ok is False
    assert "label_set manifest content_hash does not match computed payload hash" in verification.issues
    assert "label set row payload does not match db label_rows" in verification.issues


def test_label_set_verification_detects_lineage_parent_mismatch(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)

    with get_connection(str(db_path)) as conn:
        conn.execute(
            """
            UPDATE parent_edges
            SET parent_typed_id = ?
            WHERE child_typed_id = ? AND parent_role = 'canonical_bar_set_id'
            """,
            ("cbs_wrongparent", artifact["label_set_id"]),
        )
        conn.commit()

    verification = verify_label_set(str(db_path), artifact["label_set_id"])

    assert verification is not None
    assert verification.ok is False
    assert "label set lineage canonical_bar_set_id does not match manifest" in verification.issues


def test_label_store_spec_filtered_lists_and_batch_verification_handle_multiple_label_sets(tmp_path: Path) -> None:
    first_db_path, first_canonical_bar_set_id = _build_canonical_parent(
        tmp_path / "first",
        fixture_name="feature_daily_7.csv",
    )
    second_db_path, second_canonical_bar_set_id = _build_canonical_parent(
        tmp_path / "second",
        fixture_name="feature_daily_7_alt.csv",
    )

    first_artifact = materialize_label_set(
        db_path=str(first_db_path),
        canonical_bar_set_id=first_canonical_bar_set_id,
    )
    second_artifact = materialize_label_set(
        db_path=str(second_db_path),
        canonical_bar_set_id=second_canonical_bar_set_id,
    )
    label_spec = get_default_label_spec()

    first_by_spec = list_label_set_summaries_for_label_spec(
        str(first_db_path),
        label_spec.label_spec_id,
    )
    second_by_spec = list_label_set_summaries_for_label_spec(
        str(second_db_path),
        label_spec.label_spec_id,
    )
    first_batch = verify_label_sets_for_label_spec(
        str(first_db_path),
        label_spec.label_spec_id,
        limit=1,
    )
    second_batch = verify_label_sets_for_label_spec(
        str(second_db_path),
        label_spec.label_spec_id,
        limit=1,
    )

    assert [summary.label_set_id for summary in first_by_spec] == [first_artifact["label_set_id"]]
    assert [summary.label_set_id for summary in second_by_spec] == [second_artifact["label_set_id"]]
    assert first_batch.label_set_count_checked == 1
    assert first_batch.ok is True
    assert [item.label_set_id for item in first_batch.verifications] == [first_artifact["label_set_id"]]
    assert second_batch.label_set_count_checked == 1
    assert second_batch.ok is True
    assert [item.label_set_id for item in second_batch.verifications] == [second_artifact["label_set_id"]]


def _build_canonical_parent(tmp_path: Path, *, fixture_name: str) -> tuple[Path, str]:
    input_dir = tmp_path / "input"
    input_dir.mkdir(parents=True)
    fixture_path = Path("tests/fixtures") / fixture_name
    shutil.copy(fixture_path, input_dir / "feature.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id=f"label-store-parent-{fixture_name}",
    )
    import_run_summary = get_import_run_summary(str(db_path), f"label-store-parent-{fixture_name}")
    assert import_run_summary.canonical_bar_set_id is not None
    assert get_label_store_artifact_root(str(db_path)).exists() is False
    return db_path, import_run_summary.canonical_bar_set_id
