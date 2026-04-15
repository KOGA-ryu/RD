from __future__ import annotations

from app.dataset_builder.artifacts import (
    _list_dataset_build_membership_payloads,
    _list_dataset_build_primary_row_payloads,
    get_dataset_build_manifest,
    get_dataset_build_summary,
)
from app.dataset_builder.ids import build_observation_id, dataset_build_content_hash_from_id
from app.db.connection import get_connection
from app.hash_utils import sha256_json


def verify_dataset_build(
    db_path: str,
    dataset_build_id: str,
):
    try:
        manifest = get_dataset_build_manifest(db_path, dataset_build_id)
    except FileNotFoundError:
        return None

    summary = get_dataset_build_summary(db_path, dataset_build_id)
    primary_rows = _list_dataset_build_primary_row_payloads(db_path, dataset_build_id)
    fold_memberships = _list_dataset_build_membership_payloads(db_path, dataset_build_id)
    issues: list[str] = []

    computed_hash = sha256_json(
        {
            "artifact_type": manifest["artifact_type"],
            "dataset_spec_id": manifest["dataset_spec_id"],
            "split_config_id": manifest["split_config_id"],
            "feature_set_id": manifest["feature_set_id"],
            "label_set_id": manifest["label_set_id"],
            "market_data_parent_id": manifest.get("market_data_parent_id", manifest["canonical_bar_set_id"]),
            "canonical_bar_set_id": manifest["canonical_bar_set_id"],
            "timeframe": manifest["timeframe"],
            "feature_column_list": manifest["feature_column_list"],
            "label_column_list": manifest["label_column_list"],
            "null_policy": manifest["null_policy"],
            "row_eligibility_policy": manifest["row_eligibility_policy"],
            "row_count_total": manifest["row_count_total"],
            "membership_count_total": manifest["membership_count_total"],
            "membership_count_by_fold_and_split": manifest["membership_count_by_fold_and_split"],
            "excluded_row_count_total": manifest["excluded_row_count_total"],
            "excluded_row_count_by_reason": manifest["excluded_row_count_by_reason"],
            "excluded_membership_count_total": manifest["excluded_membership_count_total"],
            "excluded_membership_count_by_reason": manifest["excluded_membership_count_by_reason"],
            "primary_rows": [_semantic_primary_row_payload(row) for row in primary_rows],
            "fold_memberships": [_semantic_fold_membership_payload(row) for row in fold_memberships],
        }
    )
    if computed_hash != manifest["content_hash"]:
        issues.append("dataset_build manifest content_hash does not match computed payload hash")

    if summary.row_count_total != manifest["row_count_total"]:
        issues.append("dataset build summary row_count_total does not match manifest")
    if summary.membership_count_total != manifest["membership_count_total"]:
        issues.append("dataset build summary membership_count_total does not match manifest")

    db_primary_rows = _list_dataset_primary_row_payloads_from_db(db_path, dataset_build_id)
    if primary_rows != db_primary_rows:
        issues.append("dataset build primary row payload does not match db dataset_primary_rows")
    if not _observation_ids_match_dataset_build_id(dataset_build_id, primary_rows):
        issues.append("dataset build primary row observation_id does not match derived observation identity")

    db_memberships = _list_dataset_membership_payloads_from_db(db_path, dataset_build_id)
    if fold_memberships != db_memberships:
        issues.append("dataset build fold membership payload does not match db dataset_fold_memberships")
    if not _observation_ids_match_dataset_build_id(dataset_build_id, fold_memberships):
        issues.append("dataset build fold membership observation_id does not match derived observation identity")

    parent_map = _get_parent_map(db_path, dataset_build_id)
    if parent_map.get("feature_set_id") != manifest["feature_set_id"]:
        issues.append("dataset build lineage feature_set_id does not match manifest")
    if parent_map.get("label_set_id") != manifest["label_set_id"]:
        issues.append("dataset build lineage label_set_id does not match manifest")
    if parent_map.get("dataset_spec_id") != manifest["dataset_spec_id"]:
        issues.append("dataset build lineage dataset_spec_id does not match manifest")
    if parent_map.get("split_config_id") != manifest["split_config_id"]:
        issues.append("dataset build lineage split_config_id does not match manifest")

    return {
        "dataset_build_id": dataset_build_id,
        "ok": not issues,
        "issues": tuple(issues),
    }


def _list_dataset_primary_row_payloads_from_db(db_path: str, dataset_build_id: str) -> list[dict[str, object]]:
    dataset_build_content_hash_from_id(dataset_build_id)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                dataset_build_id,
                observation_id,
                ticker,
                timeframe,
                as_of_ts,
                label_window_start_ts,
                label_window_end_ts,
                f__close_lag_1,
                f__close_lag_5,
                f__return_1,
                f__return_5,
                f__rolling_mean_5,
                f__rolling_std_5,
                y__forward_return_5,
                y__forward_return_20,
                y__action_hold_monthly_return
            FROM dataset_primary_rows
            WHERE dataset_build_id = ?
            ORDER BY as_of_ts ASC, ticker ASC
            """,
            (dataset_build_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def _list_dataset_membership_payloads_from_db(db_path: str, dataset_build_id: str) -> list[dict[str, object]]:
    dataset_build_content_hash_from_id(dataset_build_id)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                dataset_build_id,
                observation_id,
                fold_id,
                split_name,
                ticker,
                timeframe,
                as_of_ts
            FROM dataset_fold_memberships
            WHERE dataset_build_id = ?
            ORDER BY as_of_ts ASC, ticker ASC, fold_id ASC, split_name ASC
            """,
            (dataset_build_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def _get_parent_map(db_path: str, dataset_build_id: str) -> dict[str, str]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT parent_role, parent_typed_id
            FROM parent_edges
            WHERE child_typed_id = ?
            ORDER BY parent_role ASC
            """,
            (dataset_build_id,),
        ).fetchall()
    return {row["parent_role"]: row["parent_typed_id"] for row in rows}


def _semantic_primary_row_payload(row: dict[str, object]) -> dict[str, object]:
    return {
        key: value
        for key, value in row.items()
        if key not in {"dataset_build_id", "observation_id"}
    }


def _semantic_fold_membership_payload(row: dict[str, object]) -> dict[str, object]:
    return {
        key: value
        for key, value in row.items()
        if key not in {"dataset_build_id", "observation_id"}
    }


def _observation_ids_match_dataset_build_id(
    dataset_build_id: str,
    rows: list[dict[str, object]],
) -> bool:
    for row in rows:
        expected_observation_id = build_observation_id(
            dataset_build_id=dataset_build_id,
            ticker=str(row["ticker"]),
            timeframe=str(row["timeframe"]),
            as_of_ts=str(row["as_of_ts"]),
        )
        if row["observation_id"] != expected_observation_id:
            return False
    return True


__all__ = ["verify_dataset_build"]
