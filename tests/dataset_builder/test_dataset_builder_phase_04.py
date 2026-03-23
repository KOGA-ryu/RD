from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from app.dataset_builder import (
    get_dataset_build_manifest,
    get_dataset_build_summary,
    get_dataset_fold_memberships,
    get_dataset_row,
    get_dataset_rows_for_split,
    get_dataset_spec,
    get_default_dataset_spec,
    get_default_split_config,
    get_split_config,
    list_dataset_build_fold_memberships,
    list_dataset_build_primary_rows,
    list_lineage_children,
    list_lineage_materializations,
    list_lineage_parents,
    materialize_dataset_build,
    verify_dataset_build,
)
from app.feature_store import materialize_feature_set
from app.label_store import materialize_label_set
from app.dataset_builder.ids import build_observation_id
from app.market_data import get_import_run_summary, run_import
from app.db.connection import get_connection


def test_dataset_builder_materializes_expected_rows_manifest_and_memberships(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    feature_artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    label_artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)

    artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
    )

    dataset_spec = get_default_dataset_spec()
    split_config = get_default_split_config()
    manifest = get_dataset_build_manifest(str(db_path), artifact["dataset_build_id"])
    summary = get_dataset_build_summary(str(db_path), artifact["dataset_build_id"])
    primary_rows = list_dataset_build_primary_rows(str(db_path), artifact["dataset_build_id"])
    memberships = list_dataset_build_fold_memberships(str(db_path), artifact["dataset_build_id"])

    assert artifact["dataset_build_id"].startswith("dbld_")
    assert manifest["dataset_spec_id"] == dataset_spec.dataset_spec_id
    assert manifest["split_config_id"] == split_config.split_config_id
    assert manifest["feature_set_id"] == feature_artifact["feature_set_id"]
    assert manifest["label_set_id"] == label_artifact["label_set_id"]
    assert manifest["canonical_bar_set_id"] == canonical_bar_set_id
    assert manifest["row_count_total"] == 2
    assert manifest["membership_count_total"] == 2
    assert manifest["excluded_row_count_total"] == 10
    assert manifest["excluded_row_count_by_reason"] == {
        "missing_feature_parent": 5,
        "missing_label_parent": 5,
    }
    assert manifest["excluded_membership_count_total"] == 0
    assert manifest["membership_count_by_fold_and_split"] == {
        "fold_000": {
            "train": 1,
            "test": 1,
        }
    }
    assert summary.dataset_spec_id == dataset_spec.dataset_spec_id
    assert summary.split_config_id == split_config.split_config_id
    assert len(primary_rows) == 2
    assert len(memberships) == 2
    assert [row.as_of_ts for row in primary_rows] == [
        "2024-01-06T00:00:00Z",
        "2024-01-07T00:00:00Z",
    ]
    assert [(m.fold_id, m.split_name, m.as_of_ts) for m in memberships] == [
        ("fold_000", "train", "2024-01-06T00:00:00Z"),
        ("fold_000", "test", "2024-01-07T00:00:00Z"),
    ]


def test_dataset_builder_observation_id_and_row_retrieval_are_deterministic(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    feature_artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    label_artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
    )

    first_rows = get_dataset_rows_for_split(
        db_path=str(db_path),
        dataset_build_id=artifact["dataset_build_id"],
        fold_id="fold_000",
        split_name="train",
    )
    row = get_dataset_row(
        db_path=str(db_path),
        dataset_build_id=artifact["dataset_build_id"],
        observation_id=first_rows[0].observation_id,
    )

    assert len(first_rows) == 1
    assert first_rows[0].observation_id.startswith("obs_")
    assert first_rows[0].observation_id == build_observation_id(
        dataset_build_id=artifact["dataset_build_id"],
        ticker=first_rows[0].ticker,
        timeframe=first_rows[0].timeframe,
        as_of_ts=first_rows[0].as_of_ts,
    )
    assert row is not None
    assert row.observation_id == first_rows[0].observation_id
    assert row.as_of_ts == "2024-01-06T00:00:00Z"


def test_dataset_builder_registry_and_parent_edges_are_correct(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    feature_artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    label_artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
    )
    dataset_spec = get_default_dataset_spec()
    split_config = get_default_split_config()

    parents = list_lineage_parents(str(db_path), artifact["dataset_build_id"])
    spec_children = list_lineage_children(str(db_path), dataset_spec.dataset_spec_id, child_object_class="dataset_build")
    split_children = list_lineage_children(str(db_path), split_config.split_config_id, child_object_class="dataset_build")
    materializations = list_lineage_materializations(str(db_path), artifact["dataset_build_id"])

    assert parents == [
        {
            "child_typed_id": artifact["dataset_build_id"],
            "parent_role": "dataset_spec_id",
            "parent_typed_id": dataset_spec.dataset_spec_id,
        },
        {
            "child_typed_id": artifact["dataset_build_id"],
            "parent_role": "feature_set_id",
            "parent_typed_id": feature_artifact["feature_set_id"],
        },
        {
            "child_typed_id": artifact["dataset_build_id"],
            "parent_role": "label_set_id",
            "parent_typed_id": label_artifact["label_set_id"],
        },
        {
            "child_typed_id": artifact["dataset_build_id"],
            "parent_role": "split_config_id",
            "parent_typed_id": split_config.split_config_id,
        },
    ]
    assert spec_children == [
        {
            "child_typed_id": artifact["dataset_build_id"],
            "parent_role": "dataset_spec_id",
            "parent_typed_id": dataset_spec.dataset_spec_id,
        },
    ]
    assert split_children == [
        {
            "child_typed_id": artifact["dataset_build_id"],
            "parent_role": "split_config_id",
            "parent_typed_id": split_config.split_config_id,
        },
    ]
    assert len(materializations) == 1
    assert materializations[0]["typed_id"] == artifact["dataset_build_id"]
    assert materializations[0]["storage_references"]["primary_rows_path"].endswith("primary_rows.jsonl")


def test_dataset_builder_rebuild_is_deterministic(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    feature_artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    label_artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)

    first_artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
    )
    second_artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
    )

    assert first_artifact["dataset_build_id"] == second_artifact["dataset_build_id"]
    assert first_artifact["content_hash"] == second_artifact["content_hash"]


def test_dataset_builder_retrieval_and_spec_lookup_are_strict_about_identity(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    feature_artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    label_artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
    )
    membership = get_dataset_fold_memberships(str(db_path), artifact["dataset_build_id"])[0]

    with pytest.raises(ValueError, match="dataset_build_id is required"):
        get_dataset_rows_for_split(
            db_path=str(db_path),
            dataset_build_id="not-a-typed-id",
            fold_id="fold_000",
            split_name="train",
        )

    with pytest.raises(ValueError, match="observation_id is required"):
        get_dataset_row(
            db_path=str(db_path),
            dataset_build_id=artifact["dataset_build_id"],
            observation_id="wrong",
        )

    assert get_dataset_spec(get_default_dataset_spec().dataset_spec_id).dataset_spec_id.startswith("dspec_")
    assert get_split_config(get_default_split_config().split_config_id).split_config_id.startswith("splitcfg_")
    assert membership.fold_id == "fold_000"


def test_dataset_builder_rejects_incompatible_feature_and_label_parents(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    first_canonical_bar_set_id = _import_canonical_parent_into_db(
        root=tmp_path / "first",
        db_path=db_path,
        fixture_name="dataset_daily_12.csv",
    )
    second_canonical_bar_set_id = _import_canonical_parent_into_db(
        root=tmp_path / "second",
        db_path=db_path,
        fixture_name="feature_daily_7_alt.csv",
    )

    feature_artifact = materialize_feature_set(
        db_path=str(db_path),
        canonical_bar_set_id=first_canonical_bar_set_id,
    )
    label_artifact = materialize_label_set(
        db_path=str(db_path),
        canonical_bar_set_id=second_canonical_bar_set_id,
    )

    with pytest.raises(ValueError, match="feature and label parents must share the same canonical_bar_set_id"):
        materialize_dataset_build(
            db_path=str(db_path),
            feature_set_id=feature_artifact["feature_set_id"],
            label_set_id=label_artifact["label_set_id"],
        )


def test_dataset_build_verification_detects_corrupted_primary_rows(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    feature_artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    label_artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
    )

    rows_path = (
        Path(str(db_path)).resolve().parent
        / "dataset_builder_artifacts"
        / "dataset_builds"
        / artifact["content_hash"]
        / "primary_rows.jsonl"
    )
    row_payloads = [json.loads(line) for line in rows_path.read_text(encoding="utf-8").splitlines() if line]
    row_payloads[0]["y__forward_return_5"] = 999.0
    rows_path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in row_payloads), encoding="utf-8")

    verification = verify_dataset_build(str(db_path), artifact["dataset_build_id"])

    assert verification is not None
    assert verification["ok"] is False
    assert "dataset_build manifest content_hash does not match computed payload hash" in verification["issues"]
    assert "dataset build primary row payload does not match db dataset_primary_rows" in verification["issues"]


def test_dataset_build_verification_detects_lineage_parent_mismatch(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    feature_artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    label_artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
    )

    with get_connection(str(db_path)) as conn:
        conn.execute(
            """
            UPDATE parent_edges
            SET parent_typed_id = ?
            WHERE child_typed_id = ? AND parent_role = 'split_config_id'
            """,
            ("splitcfg_wrongparent", artifact["dataset_build_id"]),
        )
        conn.commit()

    verification = verify_dataset_build(str(db_path), artifact["dataset_build_id"])

    assert verification is not None
    assert verification["ok"] is False
    assert "dataset build lineage split_config_id does not match manifest" in verification["issues"]


def test_dataset_build_verification_detects_corrupted_observation_id(tmp_path: Path) -> None:
    db_path, canonical_bar_set_id = _build_canonical_parent(tmp_path, fixture_name="dataset_daily_12.csv")
    feature_artifact = materialize_feature_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    label_artifact = materialize_label_set(db_path=str(db_path), canonical_bar_set_id=canonical_bar_set_id)
    artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
    )

    rows_path = (
        Path(str(db_path)).resolve().parent
        / "dataset_builder_artifacts"
        / "dataset_builds"
        / artifact["content_hash"]
        / "primary_rows.jsonl"
    )
    row_payloads = [json.loads(line) for line in rows_path.read_text(encoding="utf-8").splitlines() if line]
    row_payloads[0]["observation_id"] = "obs_wrong"
    rows_path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in row_payloads), encoding="utf-8")

    verification = verify_dataset_build(str(db_path), artifact["dataset_build_id"])

    assert verification is not None
    assert verification["ok"] is False
    assert "dataset build primary row payload does not match db dataset_primary_rows" in verification["issues"]
    assert "dataset build primary row observation_id does not match derived observation identity" in verification["issues"]


def _build_canonical_parent(tmp_path: Path, *, fixture_name: str) -> tuple[Path, str]:
    db_path = tmp_path / "stock_data.sqlite3"
    canonical_bar_set_id = _import_canonical_parent_into_db(
        root=tmp_path,
        db_path=db_path,
        fixture_name=fixture_name,
    )
    return db_path, canonical_bar_set_id


def _import_canonical_parent_into_db(*, root: Path, db_path: Path, fixture_name: str) -> str:
    input_dir = root / "input"
    input_dir.mkdir(parents=True)
    fixture_path = Path("tests/fixtures") / fixture_name
    shutil.copy(fixture_path, input_dir / "feature.csv")
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id=f"dataset-builder-parent-{fixture_name}",
    )
    import_run_summary = get_import_run_summary(str(db_path), f"dataset-builder-parent-{fixture_name}")
    assert import_run_summary.canonical_bar_set_id is not None
    return import_run_summary.canonical_bar_set_id
