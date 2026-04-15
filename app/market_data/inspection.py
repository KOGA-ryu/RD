from __future__ import annotations

import json
from pathlib import Path
from statistics import median
from typing import Any

from app.market_data.artifacts import (
    get_artifact_root,
    get_canonical_bar_set_manifest_by_id,
    get_market_data_parent_manifest_by_id,
    list_market_data_parent_rows_by_id,
    list_canonical_bar_set_rows,
)
from app.market_data.backtesting_policy import DEFAULT_COST_SCENARIOS
from app.market_data.classification_registry import load_classification_registry
from app.market_data.history_slices import (
    build_market_data_parent_daily_universe_eligibility,
)
from app.market_data.market_parent import classify_market_data_parent_id
from app.market_data.snapshots import (
    DEFAULT_MARKET_SNAPSHOT_ROOT,
    get_market_snapshot_state,
    verify_market_snapshot,
)
from app.market_data.universe_reporting import (
    build_daily_universe_evaluation_rows,
    list_known_market_data_parent_ids,
)
from app.ml_strategy_promotion import (
    build_ml_strategy_benchmark_preflight,
    build_ml_strategy_promotion_state,
    list_month_end_decision_ts_values,
    payload_matches_profile_for_variant,
)
from app.ml_strategy_registry import (
    build_ml_strategy_fields,
    get_ml_strategy_profile,
    list_ml_strategy_variants,
    resolve_ml_promotion_lane_fields,
    resolve_ml_prediction_provenance,
)
from app.rule_strategy_registry import (
    list_rule_strategy_variants,
    resolve_rule_promotion_lane_fields,
)
from app.rule_strategy_promotion import (
    CLASSIFICATION_TRUTH_STATUS,
    build_rule_strategy_fold_manifest,
    build_rule_strategy_promotion_state,
)


def inspect_cleaned_canonical_parents(
    *,
    db_path: str,
) -> list[dict[str, Any]]:
    import_manifest_by_canonical_id = _build_import_manifest_by_canonical_id(db_path)
    parent_rows: list[dict[str, Any]] = []
    for canonical_bar_set_id, import_manifest in sorted(
        import_manifest_by_canonical_id.items(),
        key=lambda item: str(item[1].get("completed_at") or item[1]["import_batch_id"]),
    ):
        canonical_manifest = get_canonical_bar_set_manifest_by_id(db_path, canonical_bar_set_id)
        rows = list_canonical_bar_set_rows(db_path, canonical_manifest["content_hash"])
        trading_dates = sorted({str(row["ts"])[:10] for row in rows})
        parent_rows.append(
            {
                "canonical_bar_set_id": canonical_bar_set_id,
                "import_batch_id": import_manifest["import_batch_id"],
                "canonical_bar_spec_id": canonical_manifest["canonical_bar_spec_id"],
                "row_count": canonical_manifest["emitted_row_count"],
                "trading_date_count": len(trading_dates),
                "trading_date_start": None if not trading_dates else trading_dates[0],
                "trading_date_end": None if not trading_dates else trading_dates[-1],
                "artifact_path": str(_canonical_artifact_dir(db_path, canonical_manifest["content_hash"])),
            }
        )
    return parent_rows


def inspect_market_data_parent_truth(
    *,
    db_path: str,
    market_data_parent_id: str,
) -> dict[str, Any]:
    manifest = get_market_data_parent_manifest_by_id(db_path, market_data_parent_id)
    rows = list_market_data_parent_rows_by_id(db_path, market_data_parent_id)
    ohlcv_summary = _build_ohlcv_summary(rows)
    trading_dates = sorted({str(row["ts"])[:10] for row in rows})
    return {
        "market_data_parent_id": market_data_parent_id,
        "artifact_type": classify_market_data_parent_id(market_data_parent_id),
        "row_count": len(rows),
        "trading_date_count": len(trading_dates),
        "trading_date_start": None if not trading_dates else trading_dates[0],
        "trading_date_end": None if not trading_dates else trading_dates[-1],
        "timeframe": manifest.get("timeframe", manifest.get("timeframe_list", [None])[0]),
        "ts_timezone": manifest["ts_timezone"],
        "ts_convention": manifest["ts_convention"],
        "price_basis": manifest["price_basis"],
        "adjusted_price_status": _adjusted_price_status(
            price_basis=str(manifest["price_basis"]),
            adjustment_source_semantics=str(manifest.get("adjustment_source_semantics", "none_raw")),
        ),
        "adjusted_metadata_status": manifest.get("adjusted_metadata_status", "blocked"),
        "adjusted_observed_consistency_status": manifest.get("adjusted_observed_consistency_status", "not_checked"),
        "adjusted_observed_check_row_count": int(manifest.get("adjusted_observed_check_row_count", 0)),
        "adjusted_observed_check_failure_count": int(manifest.get("adjusted_observed_check_failure_count", 0)),
        "adjusted_verification_status": manifest.get("adjusted_verification_status", "blocked"),
        "adjusted_verification_reason": manifest.get("adjusted_verification_reason"),
        "adjustment_input_field": manifest.get("adjustment_input_field", "none"),
        "adjustment_source_semantics": manifest.get("adjustment_source_semantics", "none_raw"),
        "volume_adjustment_rule": manifest.get("volume_adjustment_rule", "none"),
        "classification_truth_status": CLASSIFICATION_TRUTH_STATUS,
        "duplicate_identical_count": int(manifest.get("duplicate_identical_count", 0)),
        "duplicate_conflict_count": int(manifest.get("duplicate_conflict_count", 0)),
        **ohlcv_summary,
    }


def inspect_all_market_data_parent_truth(
    *,
    db_path: str,
) -> list[dict[str, Any]]:
    parent_ids: list[str] = []
    parent_ids.extend(_build_import_manifest_by_canonical_id(db_path).keys())
    artifact_root = get_artifact_root(db_path)
    for manifest_path in sorted((artifact_root / "market_history_slices").glob("*/manifest.json")):
        manifest = _read_json(manifest_path)
        market_history_slice_id = manifest.get("market_history_slice_id")
        if isinstance(market_history_slice_id, str):
            parent_ids.append(market_history_slice_id)
    return [
        inspect_market_data_parent_truth(db_path=db_path, market_data_parent_id=parent_id)
        for parent_id in sorted(set(parent_ids))
    ]


def inspect_market_snapshot_status(
    *,
    db_path: str,
    snapshot_root: str | None = None,
) -> dict[str, Any]:
    current_snapshot_state = get_market_snapshot_state(db_path)
    snapshot_root_path = Path(DEFAULT_MARKET_SNAPSHOT_ROOT if snapshot_root is None else snapshot_root).resolve()
    latest_pointer_path = snapshot_root_path / "latest.json"
    if not latest_pointer_path.exists():
        return {
            "artifact_type": "market_snapshot_status",
            "snapshot_status": "missing",
            "snapshot_root": str(snapshot_root_path),
            "latest_pointer_path": str(latest_pointer_path),
            "current_snapshot_state": current_snapshot_state,
            "pointed_snapshot_state": None,
            "market_snapshot_id": None,
            "snapshot_dir": None,
            "issues": [],
        }

    latest_pointer = _read_json(latest_pointer_path)
    snapshot_dir = latest_pointer.get("snapshot_dir")
    market_snapshot_id = latest_pointer.get("market_snapshot_id")
    pointed_snapshot_state = latest_pointer.get("snapshot_state")
    if not isinstance(snapshot_dir, str):
        return {
            "artifact_type": "market_snapshot_status",
            "snapshot_status": "verification_failed",
            "snapshot_root": str(snapshot_root_path),
            "latest_pointer_path": str(latest_pointer_path),
            "current_snapshot_state": current_snapshot_state,
            "pointed_snapshot_state": pointed_snapshot_state,
            "market_snapshot_id": market_snapshot_id,
            "snapshot_dir": snapshot_dir,
            "issues": ["latest pointer is missing snapshot_dir"],
        }

    verification = verify_market_snapshot(snapshot_dir=snapshot_dir)
    if verification["status"] != "ok":
        return {
            "artifact_type": "market_snapshot_status",
            "snapshot_status": "verification_failed",
            "snapshot_root": str(snapshot_root_path),
            "latest_pointer_path": str(latest_pointer_path),
            "current_snapshot_state": current_snapshot_state,
            "pointed_snapshot_state": pointed_snapshot_state,
            "market_snapshot_id": market_snapshot_id,
            "snapshot_dir": snapshot_dir,
            "issues": verification["issues"],
        }

    snapshot_status = (
        "verified_current"
        if pointed_snapshot_state == current_snapshot_state
        else "verified_stale"
    )
    return {
        "artifact_type": "market_snapshot_status",
        "snapshot_status": snapshot_status,
        "snapshot_root": str(snapshot_root_path),
        "latest_pointer_path": str(latest_pointer_path),
        "current_snapshot_state": current_snapshot_state,
        "pointed_snapshot_state": pointed_snapshot_state,
        "market_snapshot_id": market_snapshot_id,
        "snapshot_dir": snapshot_dir,
        "issues": [],
    }


def build_market_data_parent_cost_scaffold(
    *,
    db_path: str,
    market_data_parent_id: str,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    manifest = get_market_data_parent_manifest_by_id(db_path, market_data_parent_id)
    daily_rows = build_market_data_parent_daily_universe_eligibility(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
    )
    evaluation_rows = build_daily_universe_evaluation_rows(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
    )
    eligible_rows = [
        row
        for row in evaluation_rows
        if bool(row["eligible"]) and row["trailing_median_dollar_volume_60"] is not None
    ]
    eligible_trailing_median_dollar_volumes = [
        float(row["trailing_median_dollar_volume_60"])
        for row in eligible_rows
    ]
    daily_eligible_counts = [int(row["eligible_symbol_count"]) for row in daily_rows]
    latest_daily_row = None if not daily_rows else daily_rows[-1]
    scaffold_rows: list[dict[str, Any]] = []
    for scenario in DEFAULT_COST_SCENARIOS:
        scaffold_rows.append(
            {
                "market_data_parent_id": market_data_parent_id,
                "artifact_type": manifest["artifact_type"],
                "price_basis": manifest["price_basis"],
                "adjusted_price_status": _adjusted_price_status(
                    price_basis=str(manifest["price_basis"]),
                    adjustment_source_semantics=str(manifest.get("adjustment_source_semantics", "none_raw")),
                ),
                "cost_scaffold_status": "provisional_not_applied_to_simulation",
                "classification_overlay_status": (
                    "blocking_unconfigured_overlay"
                    if latest_daily_row is None
                    else str(latest_daily_row["classification_overlay_status"])
                ),
                "classification_registry_version": (
                    None if latest_daily_row is None else latest_daily_row["classification_registry_version"]
                ),
                "classification_registry_mode": (
                    None if latest_daily_row is None else latest_daily_row["classification_registry_mode"]
                ),
                "classification_registry_hash": (
                    None if latest_daily_row is None else latest_daily_row["classification_registry_hash"]
                ),
                "classification_truth_status": (
                    CLASSIFICATION_TRUTH_STATUS
                    if latest_daily_row is None
                    else latest_daily_row["classification_truth_status"]
                ),
                "unresolved_symbol_count": (
                    0 if latest_daily_row is None else int(latest_daily_row["unresolved_symbol_count"])
                ),
                "trading_date_count": len(daily_rows),
                "eligible_trading_date_count": sum(1 for row in daily_rows if int(row["eligible_symbol_count"]) > 0),
                "eligible_symbol_day_count": len(eligible_rows),
                "eligible_symbol_count_min": None if not daily_eligible_counts else min(daily_eligible_counts),
                "eligible_symbol_count_median": None if not daily_eligible_counts else median(daily_eligible_counts),
                "eligible_symbol_count_max": None if not daily_eligible_counts else max(daily_eligible_counts),
                "eligible_trailing_median_dollar_volume_60_min": (
                    None
                    if not eligible_trailing_median_dollar_volumes
                    else min(eligible_trailing_median_dollar_volumes)
                ),
                "eligible_trailing_median_dollar_volume_60_median": (
                    None
                    if not eligible_trailing_median_dollar_volumes
                    else median(eligible_trailing_median_dollar_volumes)
                ),
                "eligible_trailing_median_dollar_volume_60_max": (
                    None
                    if not eligible_trailing_median_dollar_volumes
                    else max(eligible_trailing_median_dollar_volumes)
                ),
                **scenario.as_dict(),
            }
        )
    return scaffold_rows


def build_all_market_data_parent_cost_scaffolds(
    *,
    db_path: str,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for parent_id in list_known_market_data_parent_ids(db_path):
        rows.extend(
            build_market_data_parent_cost_scaffold(
                db_path=db_path,
                market_data_parent_id=parent_id,
                classification_registry_path=classification_registry_path,
                classification_overrides=classification_overrides,
            )
        )
    return rows


def inspect_market_data_classification_registry_summary(
    *,
    classification_registry_path: str | None = None,
) -> dict[str, Any]:
    registry = load_classification_registry(registry_path=classification_registry_path)
    symbols = registry["symbols"]
    assert isinstance(symbols, dict)
    class_counts: dict[str, int] = {}
    benchmark_etf_symbols: list[str] = []
    for ticker, row in symbols.items():
        if not isinstance(row, dict):
            continue
        instrument_class = str(row["instrument_class"])
        class_counts[instrument_class] = class_counts.get(instrument_class, 0) + 1
        if instrument_class == "benchmark_etf":
            benchmark_etf_symbols.append(str(ticker))
    return {
        "classification_registry_version": str(registry["registry_version"]),
        "classification_registry_mode": str(registry["registry_mode"]),
        "classification_registry_hash": str(registry["registry_hash"]),
        "classification_truth_status": CLASSIFICATION_TRUTH_STATUS,
        "instrument_class_counts": dict(sorted(class_counts.items())),
        "benchmark_etf_symbols": sorted(benchmark_etf_symbols),
    }


def build_market_data_parent_promotion_readiness(
    *,
    db_path: str,
    market_data_parent_id: str,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    manifest = get_market_data_parent_manifest_by_id(db_path, market_data_parent_id)
    parent_rows = list_market_data_parent_rows_by_id(db_path, market_data_parent_id)
    evaluation_rows = build_daily_universe_evaluation_rows(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
    )
    registry_summary = inspect_market_data_classification_registry_summary(
        classification_registry_path=classification_registry_path,
    )
    rows: list[dict[str, Any]] = []
    for strategy_variant in list_rule_strategy_variants():
        lane_fields = resolve_rule_promotion_lane_fields(
            {"rule_strategy_variant": strategy_variant},
            strategy_variant=strategy_variant,
        )
        fold_manifest = build_rule_strategy_fold_manifest(
            parent_rows=parent_rows,
            evaluation_rows=evaluation_rows,
            strategy_variant=strategy_variant,
            benchmark_symbol="SPY",
        )
        promotion_state = build_rule_strategy_promotion_state(
            parent_adjusted_verification_status=(
                None
                if manifest.get("adjusted_verification_status") is None
                else str(manifest.get("adjusted_verification_status"))
            ),
            parent_adjusted_verification_reason=(
                None
                if manifest.get("adjusted_verification_reason") is None
                else str(manifest.get("adjusted_verification_reason"))
            ),
            classification_truth_status=(
                None
                if registry_summary.get("classification_truth_status") is None
                else str(registry_summary.get("classification_truth_status"))
            ),
            classification_registry_version=(
                None
                if registry_summary.get("classification_registry_version") is None
                else str(registry_summary.get("classification_registry_version"))
            ),
            classification_registry_mode=(
                None
                if registry_summary.get("classification_registry_mode") is None
                else str(registry_summary.get("classification_registry_mode"))
            ),
            classification_registry_hash=(
                None
                if registry_summary.get("classification_registry_hash") is None
                else str(registry_summary.get("classification_registry_hash"))
            ),
            fold_manifest=fold_manifest,
        )
        rows.append(
            {
                "market_data_parent_id": market_data_parent_id,
                "strategy_variant": strategy_variant,
                "promotion_lane_role": lane_fields["promotion_lane_role"],
                "promotion_lane_role_resolution": lane_fields["promotion_lane_role_resolution"],
                "promotion_endpoint_selectable": lane_fields["promotion_endpoint_selectable"],
                "promotion_readiness_status": promotion_state["promotion_readiness_status"],
                "promotion_blockers": promotion_state["promotion_blockers"],
                "adjusted_verification_status": manifest.get("adjusted_verification_status", "blocked"),
                "adjusted_verification_reason": manifest.get("adjusted_verification_reason"),
                "classification_truth_status": registry_summary["classification_truth_status"],
                "classification_registry_version": registry_summary["classification_registry_version"],
                "classification_registry_mode": registry_summary["classification_registry_mode"],
                "classification_registry_hash": registry_summary["classification_registry_hash"],
                "benchmark_actionability_status": promotion_state["benchmark_actionability_status"],
                "benchmark_actionability_reason": promotion_state["benchmark_actionability_reason"],
                "candidate_fold_count": fold_manifest["candidate_fold_count"],
                "realized_fold_count": fold_manifest["realized_fold_count"],
                "first_realized_fold_id": fold_manifest["first_realized_fold_id"],
                "walk_forward_fold_manifest_content_hash": fold_manifest["walk_forward_fold_manifest_content_hash"],
                "decision_clock": fold_manifest["decision_clock"],
                "action_timing_policy": fold_manifest["action_timing_policy"],
            }
        )
    return rows


def build_all_market_data_parent_promotion_readiness(
    *,
    db_path: str,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for parent_id in list_known_market_data_parent_ids(db_path):
        rows.extend(
            build_market_data_parent_promotion_readiness(
                db_path=db_path,
                market_data_parent_id=parent_id,
                classification_registry_path=classification_registry_path,
                classification_overrides=classification_overrides,
            )
        )
    return rows


def build_market_data_parent_ml_strategy_promotion_readiness(
    *,
    db_path: str,
    market_data_parent_id: str,
    classification_registry_path: str | None = None,
) -> list[dict[str, Any]]:
    manifest = get_market_data_parent_manifest_by_id(db_path, market_data_parent_id)
    parent_rows = list_market_data_parent_rows_by_id(db_path, market_data_parent_id)
    registry_summary = inspect_market_data_classification_registry_summary(
        classification_registry_path=classification_registry_path,
    )
    rows: list[dict[str, Any]] = []
    for ml_strategy_variant in list_ml_strategy_variants():
        profile = get_ml_strategy_profile(ml_strategy_variant)
        payload = {
            "prediction_source_family": profile.prediction_source_family,
            "score_semantics": profile.score_semantics,
            **build_ml_strategy_fields(ml_strategy_variant),
        }
        provenance = resolve_ml_prediction_provenance(payload)
        benchmark_preflight = build_ml_strategy_benchmark_preflight(
            parent_rows=parent_rows,
            decision_ts_values=list_month_end_decision_ts_values(parent_rows),
            benchmark_symbol=profile.benchmark_symbol,
            expected_decision_clock=profile.decision_clock,
            expected_action_timing_policy=profile.action_timing_policy,
            expected_valuation_convention=profile.valuation_convention,
            observed_decision_clock=profile.decision_clock,
            observed_action_timing_policy=profile.action_timing_policy,
            observed_valuation_convention=profile.valuation_convention,
            target_horizon_family=profile.target_horizon_family,
            parent_adjusted_open_provenance_status=(
                None
                if manifest.get("adjusted_open_provenance_status") is None
                else str(manifest.get("adjusted_open_provenance_status"))
            ),
        )
        promotion_state = build_ml_strategy_promotion_state(
            profile=profile,
            parent_adjusted_verification_status=(
                None
                if manifest.get("adjusted_verification_status") is None
                else str(manifest.get("adjusted_verification_status"))
            ),
            parent_adjusted_verification_reason=(
                None
                if manifest.get("adjusted_verification_reason") is None
                else str(manifest.get("adjusted_verification_reason"))
            ),
            parent_adjusted_open_provenance_status=(
                None
                if manifest.get("adjusted_open_provenance_status") is None
                else str(manifest.get("adjusted_open_provenance_status"))
            ),
            parent_adjusted_open_provenance_reason=(
                None
                if manifest.get("adjusted_open_provenance_reason") is None
                else str(manifest.get("adjusted_open_provenance_reason"))
            ),
            classification_truth_status=(
                None
                if registry_summary.get("classification_truth_status") is None
                else str(registry_summary.get("classification_truth_status"))
            ),
            provenance_resolution=str(provenance["provenance_resolution"]),
            semantic_payload_matches=payload_matches_profile_for_variant(payload, profile),
            benchmark_preflight=benchmark_preflight,
        )
        rows.append(
            {
                "market_data_parent_id": market_data_parent_id,
                "ml_strategy_variant": ml_strategy_variant,
                **resolve_ml_promotion_lane_fields(payload, ml_strategy_variant=ml_strategy_variant),
                "promotion_readiness_status": promotion_state["promotion_readiness_status"],
                "promotion_blocker_families": promotion_state["promotion_blocker_families"],
                "promotion_blockers_by_family": promotion_state["promotion_blockers_by_family"],
                "promotion_blockers": promotion_state["promotion_blockers"],
                "adjusted_verification_status": manifest.get("adjusted_verification_status", "blocked"),
                "adjusted_verification_reason": manifest.get("adjusted_verification_reason"),
                "adjusted_open_provenance_status": manifest.get("adjusted_open_provenance_status", "blocked"),
                "adjusted_open_provenance_reason": manifest.get("adjusted_open_provenance_reason"),
                "classification_truth_status": CLASSIFICATION_TRUTH_STATUS,
                "classification_registry_version": registry_summary["classification_registry_version"],
                "classification_registry_hash": registry_summary["classification_registry_hash"],
                "benchmark_actionability_status": benchmark_preflight["benchmark_actionability_status"],
                "benchmark_actionability_reason": benchmark_preflight["benchmark_actionability_reason"],
                "decision_clock": profile.decision_clock,
                "action_timing_policy": profile.action_timing_policy,
                "valuation_convention": profile.valuation_convention,
                "provenance_resolution": provenance["provenance_resolution"],
            }
        )
    return rows


def build_all_market_data_parent_ml_strategy_promotion_readiness(
    *,
    db_path: str,
    classification_registry_path: str | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for parent_id in list_known_market_data_parent_ids(db_path):
        rows.extend(
            build_market_data_parent_ml_strategy_promotion_readiness(
                db_path=db_path,
                market_data_parent_id=parent_id,
                classification_registry_path=classification_registry_path,
            )
        )
    return rows


def _build_import_manifest_by_canonical_id(db_path: str) -> dict[str, dict[str, Any]]:
    manifests: dict[str, dict[str, Any]] = {}
    import_root = get_artifact_root(db_path) / "import_runs"
    for manifest_path in sorted(import_root.glob("*/manifest.json")):
        manifest = _read_json(manifest_path)
        canonical_bar_set_id = manifest.get("canonical_bar_set_id")
        if canonical_bar_set_id is None:
            continue
        manifests[canonical_bar_set_id] = manifest
    return manifests


def _canonical_artifact_dir(db_path: str, content_hash: str) -> Path:
    return get_artifact_root(db_path) / "canonical_bar_sets" / content_hash


def _adjusted_price_status(*, price_basis: str, adjustment_source_semantics: str) -> str:
    if price_basis == "split_adjusted" and adjustment_source_semantics == "vendor_declared_split_adjusted":
        return "adjusted_ready"
    if price_basis == "split_adjusted":
        return "adjusted_semantics_blocked"
    return "raw_only_blocked"


def _build_ohlcv_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    valid_row_count = 0
    invalid_row_count = 0
    zero_volume_row_count = 0
    non_positive_price_row_count = 0
    for row in rows:
        volume = float(row["volume"])
        if volume == 0:
            zero_volume_row_count += 1
        if any(float(row[field_name]) <= 0 for field_name in ("open", "close")):
            non_positive_price_row_count += 1
        if _ohlcv_row_is_valid(row):
            valid_row_count += 1
        else:
            invalid_row_count += 1
    return {
        "ohlcv_valid_row_count": valid_row_count,
        "ohlcv_invalid_row_count": invalid_row_count,
        "zero_volume_row_count": zero_volume_row_count,
        "non_positive_price_row_count": non_positive_price_row_count,
    }


def _ohlcv_row_is_valid(row: dict[str, Any]) -> bool:
    open_value = float(row["open"])
    high_value = float(row["high"])
    low_value = float(row["low"])
    close_value = float(row["close"])
    volume = float(row["volume"])
    if any(value != value or value in (float("inf"), float("-inf")) for value in (open_value, high_value, low_value, close_value, volume)):
        return False
    if high_value < max(open_value, close_value, low_value):
        return False
    if low_value > min(open_value, close_value, high_value):
        return False
    if volume < 0:
        return False
    if open_value <= 0 or close_value <= 0:
        return False
    return True


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


__all__ = [
    "build_all_market_data_parent_promotion_readiness",
    "build_all_market_data_parent_cost_scaffolds",
    "build_market_data_parent_promotion_readiness",
    "build_market_data_parent_cost_scaffold",
    "inspect_market_data_classification_registry_summary",
    "inspect_all_market_data_parent_truth",
    "inspect_cleaned_canonical_parents",
    "inspect_market_snapshot_status",
    "inspect_market_data_parent_truth",
]
