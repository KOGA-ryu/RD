from __future__ import annotations

from collections import defaultdict
from typing import Any

from app.dataset_builder.artifacts import write_dataset_build_artifact
from app.dataset_builder.dataset_spec import DatasetSpec, get_dataset_spec, get_default_dataset_spec
from app.dataset_builder.ids import build_dataset_build_id, build_observation_id
from app.dataset_builder.split_config import (
    SplitConfig,
    get_default_split_config,
    get_split_config,
    split_config_from_payload,
)
from app.db.connection import get_connection
from app.feature_store import get_feature_set_summary, list_feature_set_artifact_rows
from app.label_store import get_label_set_summary, list_label_set_artifact_rows
from app.hash_utils import sha256_json
from app.market_data.history_slices import build_latest_holdout_split_config_for_market_data_parent
from app.lineage import (
    register_dataset_build,
    register_dataset_spec,
    register_split_config,
)


def materialize_dataset_build(
    *,
    db_path: str,
    feature_set_id: str,
    label_set_id: str,
    dataset_spec_id: str | None = None,
    split_config_id: str | None = None,
    split_strategy: str | None = None,
    split_config: SplitConfig | None = None,
) -> dict[str, Any]:
    dataset_spec = get_default_dataset_spec() if dataset_spec_id is None else get_dataset_spec(dataset_spec_id)
    feature_summary = get_feature_set_summary(db_path, feature_set_id)
    label_summary = get_label_set_summary(db_path, label_set_id)
    _validate_parent_compatibility(feature_summary, label_summary)
    if sum(value is not None for value in (split_config_id, split_strategy, split_config)) > 1:
        raise ValueError("split_config_id, split_strategy, and split_config are mutually exclusive")
    if split_config is not None:
        resolved_split_config = split_config
    elif split_strategy is None:
        resolved_split_config = get_default_split_config() if split_config_id is None else get_split_config(split_config_id)
    elif split_strategy == "latest_holdout":
        resolved_split_config = split_config_from_payload(
            build_latest_holdout_split_config_for_market_data_parent(
                db_path=db_path,
                market_data_parent_id=feature_summary.market_data_parent_id,
                feature_spec_id=feature_summary.feature_spec_id,
                label_spec_id=label_summary.label_spec_id,
            )
        )
    else:
        raise ValueError(f"unsupported split_strategy: {split_strategy}")

    feature_rows = list_feature_set_artifact_rows(db_path, feature_set_id)
    label_rows = list_label_set_artifact_rows(db_path, label_set_id)
    primary_rows, excluded_row_count_by_reason = _build_primary_rows(
        feature_rows=feature_rows,
        label_rows=label_rows,
        dataset_spec=dataset_spec,
    )
    fold_memberships, membership_counts, excluded_membership_count_by_reason = _build_fold_memberships(
        primary_rows=primary_rows,
        split_config=resolved_split_config,
    )
    prebuild_dataset_build_id = _build_prebuild_dataset_build_id(
        dataset_spec_id=dataset_spec.dataset_spec_id,
        split_config_id=resolved_split_config.split_config_id,
        feature_set_id=feature_set_id,
        label_set_id=label_set_id,
        market_data_parent_id=feature_summary.market_data_parent_id,
        canonical_bar_set_id=feature_summary.canonical_bar_set_id,
        timeframe=feature_summary.timeframe,
        feature_column_list=list(dataset_spec.feature_column_list),
        label_column_list=list(dataset_spec.label_column_list),
        null_policy=dataset_spec.payload["null_policy"],
        row_eligibility_policy=dataset_spec.payload["row_eligibility_policy"],
        membership_count_by_fold_and_split=membership_counts,
        excluded_row_count_by_reason=excluded_row_count_by_reason,
        excluded_membership_count_by_reason=excluded_membership_count_by_reason,
        primary_rows=primary_rows,
        fold_memberships=fold_memberships,
    )
    primary_rows = _attach_observation_ids(
        dataset_build_id=prebuild_dataset_build_id,
        rows=primary_rows,
    )
    fold_memberships = _attach_observation_ids(
        dataset_build_id=prebuild_dataset_build_id,
        rows=fold_memberships,
    )
    excluded_row_count_total = sum(excluded_row_count_by_reason.values())
    excluded_membership_count_total = sum(excluded_membership_count_by_reason.values())

    artifact = write_dataset_build_artifact(
        db_path=db_path,
        dataset_spec_id=dataset_spec.dataset_spec_id,
        dataset_spec_version=dataset_spec.version,
        split_config_id=resolved_split_config.split_config_id,
        split_config_version=resolved_split_config.version,
        split_config=resolved_split_config.payload,
        feature_set_id=feature_set_id,
        label_set_id=label_set_id,
        market_data_parent_id=feature_summary.market_data_parent_id,
        canonical_bar_set_id=feature_summary.canonical_bar_set_id,
        timeframe=feature_summary.timeframe,
        feature_column_list=list(dataset_spec.feature_column_list),
        label_column_list=list(dataset_spec.label_column_list),
        null_policy=dataset_spec.payload["null_policy"],
        row_eligibility_policy=dataset_spec.payload["row_eligibility_policy"],
        row_count_total=len(primary_rows),
        membership_count_total=len(fold_memberships),
        membership_count_by_fold_and_split=membership_counts,
        excluded_row_count_total=excluded_row_count_total,
        excluded_row_count_by_reason=excluded_row_count_by_reason,
        excluded_membership_count_total=excluded_membership_count_total,
        excluded_membership_count_by_reason=excluded_membership_count_by_reason,
        primary_row_payloads=primary_rows,
        fold_membership_payloads=fold_memberships,
    )

    with get_connection(db_path) as conn:
        _persist_dataset_primary_rows(conn, artifact["stored_primary_rows"])
        _persist_dataset_fold_memberships(conn, artifact["stored_fold_memberships"])
        register_dataset_spec(
            conn,
            dataset_spec_id=dataset_spec.dataset_spec_id,
            version=dataset_spec.version,
            content_hash=dataset_spec.content_hash,
            registered_at=artifact["manifest"]["created_at"],
        )
        register_split_config(
            conn,
            split_config_id=resolved_split_config.split_config_id,
            version=resolved_split_config.version,
            content_hash=resolved_split_config.content_hash,
            registered_at=artifact["manifest"]["created_at"],
        )
        register_dataset_build(
            conn,
            manifest=artifact["manifest"],
            materialized_at=artifact["manifest"]["created_at"],
            manifest_path=artifact["manifest_path"],
            primary_rows_path=artifact["primary_rows_path"],
            fold_memberships_path=artifact["fold_memberships_path"],
        )
        conn.commit()

    return artifact


def _build_prebuild_dataset_build_id(
    *,
    dataset_spec_id: str,
    split_config_id: str,
    feature_set_id: str,
    label_set_id: str,
    market_data_parent_id: str,
    canonical_bar_set_id: str | None,
    timeframe: str,
    feature_column_list: list[str],
    label_column_list: list[str],
    null_policy: str,
    row_eligibility_policy: str,
    membership_count_by_fold_and_split: dict[str, dict[str, int]],
    excluded_row_count_by_reason: dict[str, int],
    excluded_membership_count_by_reason: dict[str, int],
    primary_rows: list[dict[str, object]],
    fold_memberships: list[dict[str, object]],
) -> str:
    row_count_total = len(primary_rows)
    membership_count_total = len(fold_memberships)
    excluded_row_count_total = sum(excluded_row_count_by_reason.values())
    excluded_membership_count_total = sum(excluded_membership_count_by_reason.values())
    prebuild_content_hash = sha256_json(
        {
            "artifact_type": "dataset_build",
            "dataset_spec_id": dataset_spec_id,
            "split_config_id": split_config_id,
            "feature_set_id": feature_set_id,
            "label_set_id": label_set_id,
            "market_data_parent_id": market_data_parent_id,
            "canonical_bar_set_id": canonical_bar_set_id,
            "timeframe": timeframe,
            "feature_column_list": feature_column_list,
            "label_column_list": label_column_list,
            "null_policy": null_policy,
            "row_eligibility_policy": row_eligibility_policy,
            "row_count_total": row_count_total,
            "membership_count_total": membership_count_total,
            "membership_count_by_fold_and_split": membership_count_by_fold_and_split,
            "excluded_row_count_total": excluded_row_count_total,
            "excluded_row_count_by_reason": excluded_row_count_by_reason,
            "excluded_membership_count_total": excluded_membership_count_total,
            "excluded_membership_count_by_reason": excluded_membership_count_by_reason,
            "primary_rows": primary_rows,
            "fold_memberships": fold_memberships,
        }
    )
    return build_dataset_build_id(prebuild_content_hash)


def _attach_observation_ids(
    *,
    dataset_build_id: str,
    rows: list[dict[str, object]],
) -> list[dict[str, object]]:
    return [
        {
            **row,
            "observation_id": build_observation_id(
                dataset_build_id=dataset_build_id,
                ticker=str(row["ticker"]),
                timeframe=str(row["timeframe"]),
                as_of_ts=str(row["as_of_ts"]),
            ),
        }
        for row in rows
    ]


def _validate_parent_compatibility(feature_summary, label_summary) -> None:
    if feature_summary.timeframe != label_summary.timeframe:
        raise ValueError("feature and label parents must share the same timeframe")
    if feature_summary.market_data_parent_id != label_summary.market_data_parent_id:
        if (
            feature_summary.canonical_bar_set_id is not None
            and label_summary.canonical_bar_set_id is not None
        ):
            raise ValueError("feature and label parents must share the same canonical_bar_set_id")
        raise ValueError("feature and label parents must share the same market_data_parent_id")


def _build_primary_rows(
    *,
    feature_rows: list,
    label_rows: list,
    dataset_spec: DatasetSpec,
) -> tuple[list[dict[str, object]], dict[str, int]]:
    feature_map = {
        (row.ticker, row.timeframe, row.as_of_ts): row
        for row in feature_rows
    }
    if len(feature_map) != len(feature_rows):
        raise ValueError("duplicate feature parent rows make the observation key ambiguous")

    label_map = {
        (row.ticker, row.timeframe, row.as_of_ts): row
        for row in label_rows
    }
    if len(label_map) != len(label_rows):
        raise ValueError("duplicate label parent rows make the observation key ambiguous")

    all_keys = sorted(set(feature_map).union(label_map), key=lambda key: (key[2], key[0], key[1]))
    primary_rows: list[dict[str, object]] = []
    excluded_row_count_by_reason: dict[str, int] = defaultdict(int)

    for key in all_keys:
        feature_row = feature_map.get(key)
        label_row = label_map.get(key)
        if feature_row is None:
            excluded_row_count_by_reason["missing_feature_parent"] += 1
            continue
        if label_row is None:
            excluded_row_count_by_reason["missing_label_parent"] += 1
            continue

        label_column_name = dataset_spec.label_column_list[0]
        y_payload = {
            "y__forward_return_5": None,
            "y__forward_return_20": None,
            "y__action_hold_monthly_return": None,
        }
        label_value = getattr(label_row, label_column_name)
        if label_value is None:
            excluded_row_count_by_reason["null_active_label_value"] += 1
            continue
        if sum(
            1
            for column_name in ("forward_return_5", "forward_return_20", "action_hold_monthly_return")
            if getattr(label_row, column_name) is not None
        ) != 1:
            raise ValueError("label rows must resolve to exactly one active target family")
        y_payload[f"y__{label_column_name}"] = label_value

        primary_rows.append(
            {
                "ticker": feature_row.ticker,
                "timeframe": feature_row.timeframe,
                "as_of_ts": feature_row.as_of_ts,
                "label_window_start_ts": label_row.label_window_start_ts,
                "label_window_end_ts": label_row.label_window_end_ts,
                "f__close_lag_1": feature_row.close_lag_1,
                "f__close_lag_5": feature_row.close_lag_5,
                "f__return_1": feature_row.return_1,
                "f__return_5": feature_row.return_5,
                "f__rolling_mean_5": feature_row.rolling_mean_5,
                "f__rolling_std_5": feature_row.rolling_std_5,
                **y_payload,
            }
        )

    return primary_rows, dict(excluded_row_count_by_reason)


def _build_fold_memberships(
    *,
    primary_rows: list[dict[str, object]],
    split_config: SplitConfig,
) -> tuple[list[dict[str, object]], dict[str, dict[str, int]], dict[str, int]]:
    fold_payload = split_config.payload["fold_definition_payload"]["folds"]
    memberships: list[dict[str, object]] = []
    membership_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    excluded_membership_count_by_reason: dict[str, int] = defaultdict(int)

    for row in primary_rows:
        matched = False
        for fold in fold_payload:
            fold_id = fold["fold_id"]
            for split_name, windows in fold["splits"].items():
                for window in windows:
                    if not (window["start_ts"] <= row["as_of_ts"] < window["end_ts"]):
                        continue
                    if (
                        split_config.payload.get("label_window_boundary_policy")
                        == "require_label_window_end_before_split_end"
                        and not (row["label_window_end_ts"] < window["end_ts"])
                    ):
                        excluded_membership_count_by_reason["label_window_crosses_split_end"] += 1
                        continue
                    if (
                        split_config.payload.get("label_window_boundary_policy")
                        == "require_label_window_end_before_split_end"
                        and split_config.payload.get("fold_definition_payload")
                        and row.get("y__action_hold_monthly_return") is not None
                        and not (
                            window["start_ts"] <= row["label_window_start_ts"]
                            and row["label_window_end_ts"] < window["end_ts"]
                        )
                    ):
                        excluded_membership_count_by_reason["action_window_not_fully_contained_in_split"] += 1
                        continue
                    memberships.append(
                        {
                            "fold_id": fold_id,
                            "split_name": split_name,
                            "ticker": row["ticker"],
                            "timeframe": row["timeframe"],
                            "as_of_ts": row["as_of_ts"],
                        }
                    )
                    membership_counts[fold_id][split_name] += 1
                    matched = True
        if not matched:
            excluded_membership_count_by_reason["outside_configured_windows"] += 1

    retained_keys = {
        (membership["ticker"], membership["timeframe"], membership["as_of_ts"])
        for membership in memberships
    }
    primary_rows[:] = [
        row
        for row in primary_rows
        if (row["ticker"], row["timeframe"], row["as_of_ts"]) in retained_keys
    ]
    return memberships, {fold_id: dict(split_counts) for fold_id, split_counts in membership_counts.items()}, dict(excluded_membership_count_by_reason)


def _persist_dataset_primary_rows(conn, rows: list[dict[str, object]]) -> None:
    for row in rows:
        conn.execute(
            """
            INSERT OR IGNORE INTO dataset_primary_rows (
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
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["dataset_build_id"],
                row["observation_id"],
                row["ticker"],
                row["timeframe"],
                row["as_of_ts"],
                row["label_window_start_ts"],
                row["label_window_end_ts"],
                row["f__close_lag_1"],
                row["f__close_lag_5"],
                row["f__return_1"],
                row["f__return_5"],
                row["f__rolling_mean_5"],
                row["f__rolling_std_5"],
                row["y__forward_return_5"],
                row["y__forward_return_20"],
                row["y__action_hold_monthly_return"],
            ),
        )


def _persist_dataset_fold_memberships(conn, rows: list[dict[str, object]]) -> None:
    for row in rows:
        conn.execute(
            """
            INSERT OR IGNORE INTO dataset_fold_memberships (
                dataset_build_id,
                observation_id,
                fold_id,
                split_name,
                ticker,
                timeframe,
                as_of_ts
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["dataset_build_id"],
                row["observation_id"],
                row["fold_id"],
                row["split_name"],
                row["ticker"],
                row["timeframe"],
                row["as_of_ts"],
            ),
        )


__all__ = ["materialize_dataset_build"]
