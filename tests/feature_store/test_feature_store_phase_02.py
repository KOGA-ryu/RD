from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.feature_store import (
    get_default_feature_spec,
    get_feature_row,
    get_feature_rows,
    get_feature_set_manifest,
    get_feature_set_summary,
    get_feature_spec,
    get_feature_store_artifact_root,
    list_feature_set_artifact_rows,
    list_feature_set_summaries_for_canonical_bar_set,
    list_feature_set_summaries_for_feature_spec,
    list_lineage_children,
    list_lineage_materializations,
    list_lineage_parents,
    materialize_feature_set,
    verify_feature_set,
    verify_feature_sets_for_canonical_bar_set,
    verify_feature_sets_for_feature_spec,
)
from app.market_state import simple_returns
from app.market_data import get_import_run_summary, run_import


def test_feature_store_materializes_expected_rows_and_manifest(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")

    artifact = materialize_feature_set(
        db_path=str(db_path),
        canonical_bar_set_id=canonical_bar_set_id,
    )

    feature_spec = get_default_feature_spec()
    feature_set_summary = get_feature_set_summary(str(db_path), artifact["feature_set_id"])
    feature_set_manifest = get_feature_set_manifest(str(db_path), artifact["feature_set_id"])
    first_row = get_feature_row(
        db_path=str(db_path),
        feature_set_id=artifact["feature_set_id"],
        ticker="FEATURE",
        timeframe="1d",
        as_of_ts="2024-01-06T00:00:00Z",
    )
    second_row = get_feature_row(
        db_path=str(db_path),
        feature_set_id=artifact["feature_set_id"],
        ticker="FEATURE",
        timeframe="1d",
        as_of_ts="2024-01-07T00:00:00Z",
    )

    assert artifact["feature_set_id"].startswith("fset_")
    assert feature_set_manifest["feature_spec_id"] == feature_spec.feature_spec_id
    assert feature_set_manifest["canonical_bar_set_id"] == canonical_bar_set_id
    assert feature_set_manifest["source_observation_count"] == 7
    assert feature_set_manifest["emitted_row_count"] == 2
    assert feature_set_manifest["excluded_row_count_total"] == 5
    assert feature_set_manifest["excluded_row_count_by_reason"] == {"insufficient_history": 5}
    assert feature_set_manifest["null_count_by_feature"] == {
        "close_lag_1": 0,
        "close_lag_5": 0,
        "return_1": 0,
        "return_5": 0,
        "rolling_mean_5": 0,
        "rolling_std_5": 0,
    }
    assert feature_set_summary.feature_spec_id == feature_spec.feature_spec_id
    assert feature_set_summary.feature_column_list == feature_spec.feature_column_list

    assert first_row is not None
    assert first_row.feature_window_start_ts == "2024-01-01T00:00:00Z"
    assert first_row.feature_window_end_ts == "2024-01-06T00:00:00Z"
    assert first_row.close_lag_1 == pytest.approx(14.0)
    assert first_row.close_lag_5 == pytest.approx(10.0)
    assert first_row.return_1 == pytest.approx(15.0 / 14.0 - 1.0, abs=1e-12)
    assert first_row.return_5 == pytest.approx(0.5, abs=1e-12)
    assert first_row.rolling_mean_5 == pytest.approx(13.0)
    assert first_row.rolling_std_5 == pytest.approx(math.sqrt(2.0), abs=1e-12)

    assert second_row is not None
    assert second_row.feature_window_start_ts == "2024-01-02T00:00:00Z"
    assert second_row.feature_window_end_ts == "2024-01-07T00:00:00Z"
    assert second_row.close_lag_1 == pytest.approx(15.0)
    assert second_row.close_lag_5 == pytest.approx(11.0)
    assert second_row.return_1 == pytest.approx(16.0 / 15.0 - 1.0, abs=1e-12)
    assert second_row.return_5 == pytest.approx(16.0 / 11.0 - 1.0, abs=1e-12)
    assert second_row.rolling_mean_5 == pytest.approx(14.0)
    assert second_row.rolling_std_5 == pytest.approx(math.sqrt(2.0), abs=1e-12)


def test_feature_store_artifact_rows_use_canonical_float_serialization(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)

    artifact_rows = list_feature_set_artifact_rows(str(db_path), artifact["feature_set_id"])

    assert artifact_rows[0].feature_set_id == artifact["feature_set_id"]
    assert artifact_rows[0].return_1 == pytest.approx(0.071428571429, abs=1e-12)
    assert artifact_rows[0].rolling_std_5 == pytest.approx(1.414213562373, abs=1e-12)
    assert artifact_rows[1].return_5 == pytest.approx(0.454545454545, abs=1e-12)


def test_feature_store_return_1_matches_market_state_simple_returns_kernel(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    rows = list_feature_set_artifact_rows(str(db_path), artifact["feature_set_id"])

    kernel_returns = simple_returns([10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0])

    assert rows[0].as_of_ts == "2024-01-06T00:00:00Z"
    assert rows[0].return_1 == pytest.approx(float(kernel_returns[5]), abs=1e-12)
    assert rows[1].as_of_ts == "2024-01-07T00:00:00Z"
    assert rows[1].return_1 == pytest.approx(float(kernel_returns[6]), abs=1e-12)


def test_feature_store_range_retrieval_is_ordered_and_exact_keyed(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)

    rows = get_feature_rows(
        db_path=str(db_path),
        feature_set_id=artifact["feature_set_id"],
        ticker="feature",
        timeframe="1d",
        start_ts="2024-01-06T00:00:00Z",
        end_ts="2024-01-07T00:00:00Z",
    )
    limited_rows = get_feature_rows(
        db_path=str(db_path),
        feature_set_id=artifact["feature_set_id"],
        ticker="FEATURE",
        timeframe="1d",
        start_ts=None,
        end_ts=None,
        limit=1,
    )

    assert [row.as_of_ts for row in rows] == [
        "2024-01-06T00:00:00Z",
        "2024-01-07T00:00:00Z",
    ]
    assert [row.as_of_ts for row in limited_rows] == ["2024-01-06T00:00:00Z"]


def test_feature_store_is_point_in_time_safe_for_first_emitted_row(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)

    first_row = get_feature_row(
        db_path=str(db_path),
        feature_set_id=artifact["feature_set_id"],
        ticker="FEATURE",
        timeframe="1d",
        as_of_ts="2024-01-06T00:00:00Z",
    )

    assert first_row is not None
    assert first_row.close_lag_1 == pytest.approx(14.0)
    assert first_row.close_lag_5 == pytest.approx(10.0)
    assert first_row.rolling_mean_5 == pytest.approx(13.0)
    assert first_row.return_5 == pytest.approx(0.5, abs=1e-12)


def test_feature_store_fails_deterministically_for_non_positive_close(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_zero_close.csv")

    with pytest.raises(ValueError, match="close must be > 0 for feature materialization"):
        materialize_feature_set(
            db_path=str(db_path),
            canonical_bar_set_id=canonical_bar_set_id,
        )


def test_feature_store_fails_for_incompatible_canonical_parent_manifest(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    feature_store_root = get_feature_store_artifact_root(str(db_path))
    canonical_manifest_path = (
        feature_store_root.parent
        / "market_data_artifacts"
        / "canonical_bar_sets"
        / canonical_bar_set_id.removeprefix("cbs_")
        / "manifest.json"
    )
    canonical_manifest = json.loads(canonical_manifest_path.read_text(encoding="utf-8"))
    canonical_manifest["ts_timezone"] = "America/New_York"
    canonical_manifest_path.write_text(json.dumps(canonical_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="canonical parent field ts_timezone must be UTC"):
        materialize_feature_set(
            db_path=str(db_path),
            canonical_bar_set_id=canonical_bar_set_id,
        )


def test_feature_store_fails_for_duplicate_parent_observation_key(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    feature_store_root = get_feature_store_artifact_root(str(db_path))
    canonical_rows_path = (
        feature_store_root.parent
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
        materialize_feature_set(
            db_path=str(db_path),
            canonical_bar_set_id=canonical_bar_set_id,
        )


def test_feature_store_rebuild_is_deterministic_by_feature_set_id(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")

    first_artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    second_artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)

    assert first_artifact["feature_set_id"] == second_artifact["feature_set_id"]
    assert first_artifact["content_hash"] == second_artifact["content_hash"]


def test_feature_store_registry_and_parent_edges_are_correct(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    feature_spec = get_default_feature_spec()

    feature_parents = list_lineage_parents(str(db_path), artifact["feature_set_id"])
    spec_children = list_lineage_children(str(db_path), feature_spec.feature_spec_id, child_object_class="feature_set")
    canonical_children = list_lineage_children(str(db_path), canonical_bar_set_id, child_object_class="feature_set")
    materializations = list_lineage_materializations(str(db_path), artifact["feature_set_id"])

    assert feature_parents == [
        {
            "child_typed_id": artifact["feature_set_id"],
            "parent_role": "canonical_bar_set_id",
            "parent_typed_id": canonical_bar_set_id,
        },
        {
            "child_typed_id": artifact["feature_set_id"],
            "parent_role": "feature_spec_id",
            "parent_typed_id": feature_spec.feature_spec_id,
        },
    ]
    assert spec_children == [
        {
            "child_typed_id": artifact["feature_set_id"],
            "parent_role": "feature_spec_id",
            "parent_typed_id": feature_spec.feature_spec_id,
        },
    ]
    assert canonical_children == [
        {
            "child_typed_id": artifact["feature_set_id"],
            "parent_role": "canonical_bar_set_id",
            "parent_typed_id": canonical_bar_set_id,
        },
    ]
    assert len(materializations) == 1
    assert materializations[0]["typed_id"] == artifact["feature_set_id"]
    assert materializations[0]["producer_run_id"] is None
    assert materializations[0]["storage_references"]["rows_path"].endswith("rows.jsonl")


def test_feature_store_summary_filters_by_spec_and_canonical_parent(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    feature_spec = get_default_feature_spec()

    by_spec = list_feature_set_summaries_for_feature_spec(str(db_path), feature_spec.feature_spec_id)
    by_canonical = list_feature_set_summaries_for_canonical_bar_set(str(db_path), canonical_bar_set_id)

    assert [summary.feature_set_id for summary in by_spec] == [artifact["feature_set_id"]]
    assert [summary.feature_set_id for summary in by_canonical] == [artifact["feature_set_id"]]
    assert get_feature_spec(feature_spec.feature_spec_id).feature_spec_id == feature_spec.feature_spec_id


def test_feature_store_retrieval_and_spec_lookup_are_strict_about_identity(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)

    with pytest.raises(ValueError, match="feature_set_id is required"):
        get_feature_rows(
            db_path=str(db_path),
            feature_set_id="not-a-typed-id",
            ticker="FEATURE",
            timeframe="1d",
            start_ts=None,
            end_ts=None,
        )

    with pytest.raises(ValueError, match="ticker is required"):
        get_feature_row(
            db_path=str(db_path),
            feature_set_id=artifact["feature_set_id"],
            ticker="  ",
            timeframe="1d",
            as_of_ts="2024-01-06T00:00:00Z",
        )

    with pytest.raises(KeyError, match="unknown feature_spec_id"):
        get_feature_spec("fspec_unknown")


def test_feature_set_verification_passes_for_valid_materialized_artifact(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    feature_spec = get_default_feature_spec()

    verification = verify_feature_set(str(db_path), artifact["feature_set_id"])
    batch_verification = verify_feature_sets_for_feature_spec(str(db_path), feature_spec.feature_spec_id)
    canonical_batch_verification = verify_feature_sets_for_canonical_bar_set(str(db_path), canonical_bar_set_id)

    assert verification is not None
    assert verification.ok is True
    assert verification.issues == ()
    assert batch_verification.feature_set_count_checked == 1
    assert batch_verification.ok is True
    assert canonical_batch_verification.feature_set_count_checked == 1
    assert canonical_batch_verification.ok is True
    assert [item.feature_set_id for item in batch_verification.verifications] == [artifact["feature_set_id"]]
    assert [item.feature_set_id for item in canonical_batch_verification.verifications] == [artifact["feature_set_id"]]


def test_feature_set_verification_detects_corrupted_feature_row_payload(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    rows_path = (
        get_feature_store_artifact_root(str(db_path))
        / "feature_sets"
        / artifact["content_hash"]
        / "rows.jsonl"
    )
    row_payloads = [json.loads(line) for line in rows_path.read_text(encoding="utf-8").splitlines() if line]
    row_payloads[0]["return_1"] = "999.000000000000"
    rows_path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in row_payloads), encoding="utf-8")

    verification = verify_feature_set(str(db_path), artifact["feature_set_id"])

    assert verification is not None
    assert verification.ok is False
    assert "feature_set manifest content_hash does not match computed payload hash" in verification.issues
    assert "feature set row payload does not match db feature_rows" in verification.issues


def test_feature_set_verification_detects_lineage_parent_mismatch(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="feature_daily_7.csv")
    artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)

    with get_connection(str(db_path)) as conn:
        conn.execute(
            """
            UPDATE parent_edges
            SET parent_typed_id = ?
            WHERE child_typed_id = ? AND parent_role = 'canonical_bar_set_id'
            """,
            ("cbs_wrongparent", artifact["feature_set_id"]),
        )
        conn.commit()

    verification = verify_feature_set(str(db_path), artifact["feature_set_id"])

    assert verification is not None
    assert verification.ok is False
    assert "feature set lineage canonical_bar_set_id does not match manifest" in verification.issues


def test_feature_store_spec_filtered_lists_and_batch_verification_handle_multiple_feature_sets(tmp_path: Path) -> None:
    first_db_path, first_canonical_bar_set_id = _build_canonical_parent(
        tmp_path / "first",
        fixture_name="feature_daily_7.csv",
    )
    second_db_path, second_canonical_bar_set_id = _build_canonical_parent(
        tmp_path / "second",
        fixture_name="feature_daily_7_alt.csv",
    )

    first_artifact = materialize_feature_set(
        db_path=str(first_db_path),
        canonical_bar_set_id=first_canonical_bar_set_id,
    )
    second_artifact = materialize_feature_set(
        db_path=str(second_db_path),
        canonical_bar_set_id=second_canonical_bar_set_id,
    )
    feature_spec = get_default_feature_spec()

    first_by_spec = list_feature_set_summaries_for_feature_spec(
        str(first_db_path),
        feature_spec.feature_spec_id,
    )
    second_by_spec = list_feature_set_summaries_for_feature_spec(
        str(second_db_path),
        feature_spec.feature_spec_id,
    )
    first_batch = verify_feature_sets_for_feature_spec(
        str(first_db_path),
        feature_spec.feature_spec_id,
        limit=1,
    )
    second_batch = verify_feature_sets_for_feature_spec(
        str(second_db_path),
        feature_spec.feature_spec_id,
        limit=1,
    )

    assert [summary.feature_set_id for summary in first_by_spec] == [first_artifact["feature_set_id"]]
    assert [summary.feature_set_id for summary in second_by_spec] == [second_artifact["feature_set_id"]]
    assert first_batch.feature_set_count_checked == 1
    assert first_batch.ok is True
    assert [item.feature_set_id for item in first_batch.verifications] == [first_artifact["feature_set_id"]]
    assert second_batch.feature_set_count_checked == 1
    assert second_batch.ok is True
    assert [item.feature_set_id for item in second_batch.verifications] == [second_artifact["feature_set_id"]]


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
        import_batch_id=f"feature-store-parent-{fixture_name}",
    )
    import_run_summary = get_import_run_summary(str(db_path), f"feature-store-parent-{fixture_name}")
    assert import_run_summary.canonical_bar_set_id is not None
    assert get_feature_store_artifact_root(str(db_path)).exists() is False
    return db_path, import_run_summary.canonical_bar_set_id
