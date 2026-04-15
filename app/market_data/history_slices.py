from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any

from app.db.connection import get_connection
from app.feature_store.feature_spec import get_default_feature_spec, get_feature_spec
from app.feature_store.materialize import _build_feature_row_payloads, _validate_canonical_parent as _validate_feature_parent
from app.label_store.label_spec import get_default_label_spec, get_label_spec
from app.label_store.materialize import _build_label_row_payloads, _validate_canonical_parent as _validate_label_parent
from app.lineage import register_market_history_slice
from app.market_data.artifacts import (
    get_artifact_root,
    get_canonical_bar_set_manifest_by_id,
    get_import_run_summary,
    get_market_data_parent_manifest_by_id,
    list_canonical_bar_set_rows,
    list_market_data_parent_rows_by_id,
    materialize_market_history_slice,
    rows_conflict,
)
from app.market_data.market_parent import market_data_parent_sort_key
from app.market_data.backtesting_policy import (
    INCIDENT_DAY_MIN_PRIOR_ELIGIBLE_COVERAGE_RATIO,
)
from app.market_data.universe_reporting import (
    build_daily_universe_evaluation_rows,
    build_daily_universe_summary_rows,
    group_daily_universe_rows_by_date,
    iso_ts_to_date,
    list_known_market_data_parent_ids,
)


def resolve_market_data_parent_id(
    *,
    db_path: str,
    market_data_parent_id: str | None = None,
    canonical_bar_set_id: str | None = None,
    import_batch_id: str | None = None,
) -> str:
    provided_count = sum(
        value is not None
        for value in (market_data_parent_id, canonical_bar_set_id, import_batch_id)
    )
    if provided_count != 1:
        raise ValueError(
            "exactly one of market_data_parent_id, canonical_bar_set_id, or import_batch_id is required"
        )
    if market_data_parent_id is not None:
        return market_data_parent_id
    if canonical_bar_set_id is not None:
        return canonical_bar_set_id
    import_run_summary = get_import_run_summary(db_path, import_batch_id)
    if import_run_summary.canonical_bar_set_id is None:
        raise ValueError(
            "import_run does not have a canonical_bar_set_id; downstream ML stages require a completed import"
        )
    return import_run_summary.canonical_bar_set_id


def resolve_canonical_bar_set_ids(
    *,
    db_path: str,
    market_data_parent_ids: list[str] | None = None,
    canonical_bar_set_ids: list[str] | None = None,
    import_batch_ids: list[str] | None = None,
) -> list[str]:
    resolved: list[str] = []
    for parent_id in market_data_parent_ids or []:
        resolved.append(resolve_market_data_parent_id(db_path=db_path, market_data_parent_id=parent_id))
    for canonical_bar_set_id in canonical_bar_set_ids or []:
        resolved.append(resolve_market_data_parent_id(db_path=db_path, canonical_bar_set_id=canonical_bar_set_id))
    for import_batch_id in import_batch_ids or []:
        resolved.append(resolve_market_data_parent_id(db_path=db_path, import_batch_id=import_batch_id))
    resolved = sorted(set(resolved))
    if not resolved:
        raise ValueError("at least one canonical_bar_set parent is required")
    for typed_id in resolved:
        if not typed_id.startswith("cbs_"):
            raise ValueError("market history slices can only be assembled from canonical_bar_set parents")
    return resolved


def assemble_market_history_slice(
    *,
    db_path: str,
    market_data_parent_ids: list[str] | None = None,
    canonical_bar_set_ids: list[str] | None = None,
    import_batch_ids: list[str] | None = None,
) -> dict[str, Any]:
    resolved_parent_ids = resolve_canonical_bar_set_ids(
        db_path=db_path,
        market_data_parent_ids=market_data_parent_ids,
        canonical_bar_set_ids=canonical_bar_set_ids,
        import_batch_ids=import_batch_ids,
    )
    parent_manifests = [
        get_canonical_bar_set_manifest_by_id(db_path, parent_id)
        for parent_id in resolved_parent_ids
    ]
    _validate_parent_compatibility(parent_manifests)

    deduped_rows: dict[tuple[str, str, str], dict[str, Any]] = {}
    duplicate_identical_count = 0
    duplicate_conflict_count = 0
    for parent_id in resolved_parent_ids:
        for row in list_canonical_bar_set_rows(db_path, parent_id.removeprefix("cbs_")):
            key = (str(row["ticker"]), str(row["timeframe"]), str(row["ts"]))
            existing = deduped_rows.get(key)
            if existing is None:
                deduped_rows[key] = row
                continue
            if rows_conflict(existing, row):
                duplicate_conflict_count += 1
            else:
                duplicate_identical_count += 1
    if duplicate_conflict_count:
        raise ValueError("conflicting duplicate observation keys found while assembling market history slice")

    semantic_row_payloads = sorted(deduped_rows.values(), key=market_data_parent_sort_key)
    artifact = materialize_market_history_slice(
        db_path=db_path,
        parent_manifests=parent_manifests,
        canonical_bar_set_ids=resolved_parent_ids,
        semantic_row_payloads=semantic_row_payloads,
        duplicate_identical_count=duplicate_identical_count,
        duplicate_conflict_count=duplicate_conflict_count,
    )
    with get_connection(db_path) as conn:
        register_market_history_slice(
            conn,
            manifest=artifact["manifest"],
            materialized_at=artifact["manifest"]["created_at"],
            manifest_path=artifact["manifest_path"],
            rows_path=artifact["rows_path"],
        )
        conn.commit()
    return artifact


def build_ml_readiness_report(
    *,
    db_path: str,
    market_data_parent_id: str,
    feature_spec_id: str | None = None,
    label_spec_id: str | None = None,
) -> dict[str, Any]:
    feature_spec = get_default_feature_spec() if feature_spec_id is None else get_feature_spec(feature_spec_id)
    label_spec = get_default_label_spec() if label_spec_id is None else get_label_spec(label_spec_id)
    parent_manifest = get_market_data_parent_manifest_by_id(db_path, market_data_parent_id)
    _validate_feature_parent(parent_manifest, feature_spec)
    _validate_label_parent(parent_manifest, label_spec)
    parent_rows = list_market_data_parent_rows_by_id(db_path, market_data_parent_id)
    feature_rows, feature_excluded = _build_feature_row_payloads(parent_rows, feature_spec)
    label_rows, label_excluded = _build_label_row_payloads(parent_rows, label_spec)
    primary_rows, dataset_excluded = _build_primary_rows(
        feature_rows=[_artifact_like_row(row) for row in feature_rows],
        label_rows=[_label_artifact_like_row(row) for row in label_rows],
    )
    eligible_as_of_ts_values = sorted({str(row["as_of_ts"]) for row in primary_rows})
    latest_holdout = _build_latest_holdout_readiness(
        primary_rows,
        label_target_family=label_spec.target_family,
    )
    return {
        "market_data_parent_id": market_data_parent_id,
        "artifact_type": parent_manifest["artifact_type"],
        "canonical_bar_set_id": None if market_data_parent_id.startswith("mhs_") else market_data_parent_id,
        "feature_spec_id": feature_spec.feature_spec_id,
        "label_spec_id": label_spec.label_spec_id,
        "label_target_family": label_spec.target_family,
        "parent_row_count": len(parent_rows),
        "unique_trading_date_count": len({str(row["ts"])[:10] for row in parent_rows}),
        "feature_warmup_bars": feature_spec.payload["max_lookback_bars"],
        "label_future_bars": label_spec.payload["horizon_parameters"].get("future_bars"),
        "feature_row_count": len(feature_rows),
        "label_row_count": len(label_rows),
        "eligible_primary_row_count": len(primary_rows),
        "eligible_as_of_ts_count": len(eligible_as_of_ts_values),
        "eligible_as_of_ts_values": eligible_as_of_ts_values,
        "excluded_row_count_by_stage": {
            "feature_warmup": feature_excluded,
            "label_horizon": label_excluded,
            **dataset_excluded,
        },
        "latest_holdout": latest_holdout,
    }


def build_latest_holdout_split_config_for_market_data_parent(
    *,
    db_path: str,
    market_data_parent_id: str,
    feature_spec_id: str | None = None,
    label_spec_id: str | None = None,
) -> dict[str, Any]:
    readiness = build_ml_readiness_report(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        feature_spec_id=feature_spec_id,
        label_spec_id=label_spec_id,
    )
    latest_holdout = readiness["latest_holdout"]
    if not latest_holdout["ok"]:
        raise ValueError(latest_holdout["reason"])
    return {
        "split_config_version": "v1",
        "split_strategy": "single_holdout",
        "time_axis_field": "as_of_ts",
        "boundary_convention": "half_open",
        "fold_definition_mode": "explicit_windows",
        "fold_definition_payload": {
            "folds": [
                {
                    "fold_id": "fold_000",
                    "splits": {
                        "train": [
                            {
                                "start_ts": latest_holdout["train_start_ts"],
                                "end_ts": latest_holdout["train_end_ts_exclusive"],
                            }
                        ],
                        "test": [
                            {
                                "start_ts": latest_holdout["test_start_ts"],
                                "end_ts": latest_holdout["test_end_ts_exclusive"],
                            }
                        ],
                    },
                }
            ]
        },
        "allowed_split_names": ["train", "test"],
        "purge_policy": "none",
        "embargo_policy": "none",
        "insufficient_coverage_policy": "fail",
        "fold_naming_rule": "fold_000_only",
        "label_window_boundary_policy": (
            "require_label_window_end_before_split_end"
            if readiness["label_target_family"] == "action_hold_monthly"
            else "none"
        ),
        "split_family": "runtime_latest_holdout",
        "market_data_parent_id": market_data_parent_id,
    }


def build_market_data_parent_window_manifest(
    *,
    db_path: str,
    market_data_parent_id: str,
    feature_spec_id: str | None = None,
    label_spec_id: str | None = None,
) -> dict[str, Any]:
    readiness = build_ml_readiness_report(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        feature_spec_id=feature_spec_id,
        label_spec_id=label_spec_id,
    )
    latest_holdout = readiness["latest_holdout"]
    base_manifest = {
        "market_data_parent_id": market_data_parent_id,
        "artifact_type": readiness["artifact_type"],
        "eligible_as_of_ts_count": readiness["eligible_as_of_ts_count"],
        "supported_window_family": "runtime_latest_holdout_only",
        "window_manifest_status": "ready" if latest_holdout["ok"] else "blocked",
        "window_manifest_reason": latest_holdout["reason"],
        "fold_count": 1 if latest_holdout["ok"] else 0,
    }
    if not latest_holdout["ok"]:
        return {
            **base_manifest,
            "folds": [],
        }
    return {
        **base_manifest,
        "folds": [
            {
                "fold_id": "fold_000",
                "window_family": "latest_holdout",
                "split_family": "runtime_latest_holdout",
                "train_start_ts": latest_holdout["train_start_ts"],
                "train_end_ts_exclusive": latest_holdout["train_end_ts_exclusive"],
                "test_start_ts": latest_holdout["test_start_ts"],
                "test_end_ts_exclusive": latest_holdout["test_end_ts_exclusive"],
                "train_row_count": latest_holdout["train_row_count"],
                "test_row_count": latest_holdout["test_row_count"],
            }
        ],
    }


def build_all_market_data_parent_window_manifests(
    *,
    db_path: str,
    feature_spec_id: str | None = None,
    label_spec_id: str | None = None,
) -> list[dict[str, Any]]:
    parent_ids: list[str] = []
    artifact_root = get_artifact_root(db_path)
    for manifest_path in sorted((artifact_root / "canonical_bar_sets").glob("*/manifest.json")):
        manifest = _read_json(manifest_path)
        canonical_bar_set_id = manifest.get("canonical_bar_set_id")
        if isinstance(canonical_bar_set_id, str):
            parent_ids.append(canonical_bar_set_id)
    for manifest_path in sorted((artifact_root / "market_history_slices").glob("*/manifest.json")):
        manifest = _read_json(manifest_path)
        market_history_slice_id = manifest.get("market_history_slice_id")
        if isinstance(market_history_slice_id, str):
            parent_ids.append(market_history_slice_id)
    return [
        build_market_data_parent_window_manifest(
            db_path=db_path,
            market_data_parent_id=parent_id,
            feature_spec_id=feature_spec_id,
            label_spec_id=label_spec_id,
        )
        for parent_id in sorted(set(parent_ids))
    ]


def build_market_data_parent_daily_universe_eligibility(
    *,
    db_path: str,
    market_data_parent_id: str,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    evaluation_rows = build_daily_universe_evaluation_rows(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
    )
    return build_daily_universe_summary_rows(evaluation_rows)


def build_all_market_data_parent_daily_universe_eligibility(
    *,
    db_path: str,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    summary_rows: list[dict[str, Any]] = []
    for parent_id in list_known_market_data_parent_ids(db_path):
        summary_rows.extend(
            build_market_data_parent_daily_universe_eligibility(
                db_path=db_path,
                market_data_parent_id=parent_id,
                classification_registry_path=classification_registry_path,
                classification_overrides=classification_overrides,
            )
        )
    return summary_rows


def build_market_data_parent_coverage_incidents(
    *,
    db_path: str,
    market_data_parent_id: str,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    evaluation_rows = build_daily_universe_evaluation_rows(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
    )
    if not evaluation_rows:
        return []
    rows_by_date = group_daily_universe_rows_by_date(evaluation_rows)
    artifact_type = str(evaluation_rows[0]["artifact_type"])
    trading_dates = sorted(rows_by_date)
    incidents: list[dict[str, Any]] = []
    previous_eligible: set[str] = set()
    previous_date: str | None = None
    for trading_date in trading_dates:
        current_rows = rows_by_date[trading_date]
        current_present = {
            str(row["ticker"])
            for row in current_rows
            if bool(row["active_candidate"]) and bool(row["has_current_bar"])
        }
        present_from_prior = sorted(previous_eligible & current_present)
        missing_from_prior = sorted(previous_eligible - current_present)
        prior_eligible_count = len(previous_eligible)
        if prior_eligible_count == 0:
            incident_status = "not_applicable"
            coverage_ratio = None
            incident_day = False
        else:
            coverage_ratio = len(present_from_prior) / prior_eligible_count
            incident_day = coverage_ratio < INCIDENT_DAY_MIN_PRIOR_ELIGIBLE_COVERAGE_RATIO
            incident_status = "incident" if incident_day else "ok"
        incidents.append(
            {
                "market_data_parent_id": market_data_parent_id,
                "artifact_type": artifact_type,
                "trading_date": trading_date,
                "prior_trading_date": previous_date,
                "prior_day_eligible_symbol_count": prior_eligible_count,
                "present_today_from_prior_eligible_count": len(present_from_prior),
                "missing_from_prior_eligible_count": len(missing_from_prior),
                "coverage_ratio_from_prior_eligible": coverage_ratio,
                "coverage_incident_threshold": INCIDENT_DAY_MIN_PRIOR_ELIGIBLE_COVERAGE_RATIO,
                "incident_status": incident_status,
                "incident_day": incident_day,
                "missing_from_prior_eligible_tickers": missing_from_prior,
            }
        )
        previous_eligible = {
            str(row["ticker"])
            for row in current_rows
            if bool(row["active_candidate"]) and bool(row["eligible"])
        }
        previous_date = trading_date
    return incidents


def build_all_market_data_parent_coverage_incidents(
    *,
    db_path: str,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for parent_id in list_known_market_data_parent_ids(db_path):
        rows.extend(
            build_market_data_parent_coverage_incidents(
                db_path=db_path,
                market_data_parent_id=parent_id,
                classification_registry_path=classification_registry_path,
                classification_overrides=classification_overrides,
            )
        )
    return rows


def _build_latest_holdout_readiness(
    primary_rows: list[dict[str, Any]],
    *,
    label_target_family: str = "forward_return",
) -> dict[str, Any]:
    unique_ts = sorted({str(row["as_of_ts"]) for row in primary_rows})
    if len(unique_ts) < 2:
        return {
            "ok": False,
            "reason": "insufficient eligible as_of_ts dates for latest holdout; need at least 2 realized dates",
            "train_row_count": 0 if len(unique_ts) < 2 else sum(1 for row in primary_rows if row["as_of_ts"] < unique_ts[-1]),
            "test_row_count": 0 if not unique_ts else sum(1 for row in primary_rows if row["as_of_ts"] == unique_ts[-1]),
        }
    test_start_ts = unique_ts[-1]
    train_start_ts = unique_ts[0]
    train_end_ts_exclusive = test_start_ts
    train_row_count = sum(1 for row in primary_rows if row["as_of_ts"] < test_start_ts)
    test_rows = [row for row in primary_rows if row["as_of_ts"] == test_start_ts]
    test_row_count = len(test_rows)
    if train_row_count == 0 or test_row_count == 0:
        return {
            "ok": False,
            "reason": "latest holdout split would produce an empty train or test membership",
            "train_row_count": train_row_count,
            "test_row_count": test_row_count,
        }
    if label_target_family == "action_hold_monthly":
        test_window_end_anchor = max(str(row["label_window_end_ts"]) for row in test_rows)
        test_end_ts_exclusive = _increment_iso_day(test_window_end_anchor)
    else:
        test_end_ts_exclusive = _increment_iso_day(test_start_ts)
    return {
        "ok": True,
        "reason": None,
        "train_row_count": train_row_count,
        "test_row_count": test_row_count,
        "train_start_ts": train_start_ts,
        "train_end_ts_exclusive": train_end_ts_exclusive,
        "test_start_ts": test_start_ts,
        "test_end_ts_exclusive": test_end_ts_exclusive,
    }


def _build_primary_rows(
    *,
    feature_rows: list[Any],
    label_rows: list[Any],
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

    keys = sorted(set(feature_map).union(label_map), key=lambda key: (key[2], key[0], key[1]))
    excluded: dict[str, int] = {}
    primary_rows: list[dict[str, object]] = []
    for key in keys:
        feature_row = feature_map.get(key)
        label_row = label_map.get(key)
        if feature_row is None:
            excluded["missing_feature_parent"] = excluded.get("missing_feature_parent", 0) + 1
            continue
        if label_row is None:
            excluded["missing_label_parent"] = excluded.get("missing_label_parent", 0) + 1
            continue
        target_value = next(
            (
                value
                for value in (
                    getattr(label_row, "forward_return_5", None),
                    getattr(label_row, "forward_return_20", None),
                    getattr(label_row, "action_hold_monthly_return", None),
                )
                if value is not None
            ),
            None,
        )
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
                "y__label_value": target_value,
            }
        )
    return primary_rows, excluded


def _validate_parent_compatibility(parent_manifests: list[dict[str, Any]]) -> None:
    reference = parent_manifests[0]
    comparable_fields = (
        "artifact_type",
        "canonical_bar_spec_id",
        "symbol_namespace",
        "timeframe_list",
        "ts_timezone",
        "ts_convention",
        "price_basis",
    )
    for manifest in parent_manifests:
        if manifest["artifact_type"] != "canonical_bar_set":
            raise ValueError("market history slice parents must all be canonical_bar_set artifacts")
        for field_name in comparable_fields[1:]:
            if manifest.get(field_name) != reference.get(field_name):
                raise ValueError(f"market history slice parent field {field_name} is incompatible")


def _artifact_like_row(payload: dict[str, Any]):
    class _FeatureLikeRow:
        def __init__(self, value: dict[str, Any]) -> None:
            self.ticker = value["ticker"]
            self.timeframe = value["timeframe"]
            self.as_of_ts = value["as_of_ts"]
            self.close_lag_1 = float(value["close_lag_1"])
            self.close_lag_5 = float(value["close_lag_5"])
            self.return_1 = float(value["return_1"])
            self.return_5 = float(value["return_5"])
            self.rolling_mean_5 = float(value["rolling_mean_5"])
            self.rolling_std_5 = float(value["rolling_std_5"])

    return _FeatureLikeRow(payload)


def _label_artifact_like_row(payload: dict[str, Any]):
    class _LabelLikeRow:
        def __init__(self, value: dict[str, Any]) -> None:
            self.ticker = value["ticker"]
            self.timeframe = value["timeframe"]
            self.as_of_ts = value["as_of_ts"]
            self.label_window_start_ts = value["label_window_start_ts"]
            self.label_window_end_ts = value["label_window_end_ts"]
            self.forward_return_5 = None if value.get("forward_return_5") is None else float(value["forward_return_5"])
            self.forward_return_20 = None if value.get("forward_return_20") is None else float(value["forward_return_20"])
            self.action_hold_monthly_return = (
                None
                if value.get("action_hold_monthly_return") is None
                else float(value["action_hold_monthly_return"])
            )

    return _LabelLikeRow(payload)


def _increment_iso_day(ts: str) -> str:
    if not ts.endswith("T00:00:00Z"):
        raise ValueError("latest holdout currently expects day-aligned UTC timestamps")
    year = int(ts[0:4])
    month = int(ts[5:7])
    day = int(ts[8:10])
    import datetime as _datetime

    next_day = _datetime.date(year, month, day) + _datetime.timedelta(days=1)
    return next_day.strftime("%Y-%m-%dT00:00:00Z")


def _read_json(path):
    import json

    return json.loads(path.read_text(encoding="utf-8"))


__all__ = [
    "assemble_market_history_slice",
    "build_all_market_data_parent_coverage_incidents",
    "build_all_market_data_parent_daily_universe_eligibility",
    "build_all_market_data_parent_window_manifests",
    "build_market_data_parent_coverage_incidents",
    "build_market_data_parent_daily_universe_eligibility",
    "build_latest_holdout_split_config_for_market_data_parent",
    "build_market_data_parent_window_manifest",
    "build_ml_readiness_report",
    "resolve_canonical_bar_set_ids",
    "resolve_market_data_parent_id",
]
