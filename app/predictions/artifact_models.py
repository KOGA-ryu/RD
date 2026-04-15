from __future__ import annotations

from dataclasses import dataclass

from app.predictions.prediction_spec import PredictionSpec


@dataclass(frozen=True)
class PredictionRow:
    prediction_artifact_id: str
    prediction_run_id: str
    model_artifact_id: str | None
    training_run_id: str | None
    dataset_build_id: str | None
    observation_id: str
    fold_id: str
    split_name: str
    source_fold_id: str | None
    source_training_run_id: str | None
    source_prediction_artifact_id: str | None
    ticker: str
    timeframe: str
    as_of_ts: str
    decision_ts: str
    prediction_available_ts: str | None
    pred__forward_return_5: float | None
    pred__forward_return_20: float | None
    pred__action_hold_monthly_return: float | None
    rank__momentum_score: float | None
    regime__benchmark_trend_gate: int | None


@dataclass(frozen=True)
class PredictionArtifactSummary:
    prediction_artifact_id: str
    prediction_run_id: str
    model_artifact_id: str | None
    training_run_id: str | None
    dataset_build_id: str | None
    market_data_parent_id: str | None
    prediction_spec_id: str
    prediction_spec: PredictionSpec
    prediction_source_family: str
    rule_strategy_variant: str | None
    ml_strategy_variant: str | None
    promotion_lane_role: str | None
    promotion_lane_role_resolution: str | None
    ml_score_usage_semantics: str | None
    missing_prediction_policy: str | None
    strategy_validity_truth: str | None
    prediction_stage_family: str | None
    prediction_artifact_role: str | None
    source_prediction_artifact_id: str | None
    source_prediction_artifact_ids: tuple[str, ...] | None
    label_column: str | None
    training_target_column: str | None
    label_formula_family: str | None
    target_horizon_family: str | None
    target_horizon_bars: int | None
    target_alignment_truth: str | None
    evaluation_family: str | None
    valuation_convention: str | None
    score_semantics: str
    rule_baseline_recipe: str | None
    regime_gate_semantics: str | None
    gate_benchmark_symbol: str | None
    gate_rule: str | None
    turnover_policy_family: str | None
    entry_rank_threshold: int | None
    exit_rank_threshold: int | None
    model_role: str
    input_membership_selector: dict[str, object]
    feature_column_list: tuple[str, ...]
    output_column_list: tuple[str, ...]
    class_ordering: str | None
    missing_input_policy: str
    deployability_policy: str
    determinism_mode: str
    row_count_total: int
    row_count_by_fold_and_split: dict[str, dict[str, int]]
    excluded_membership_count_total: int
    excluded_membership_count_by_reason: dict[str, int]
    benchmark_symbol: str | None
    basket_target_count: int | None
    price_basis_truth: str | None
    temporal_evaluation_mode: str | None
    decision_clock: str | None
    momentum_formula_family: str | None
    gate_formula_family: str | None
    cost_application_truth: str | None
    provenance_resolution: str
    adjusted_verification_status: str | None
    adjusted_verification_reason: str | None
    classification_truth_status: str | None
    promotion_readiness_status: str | None
    promotion_blocker_families: list[str] | None
    promotion_blockers_by_family: dict[str, list[str]] | None
    promotion_blockers: list[str] | None
    benchmark_actionability_status: str | None
    benchmark_actionability_reason: str | None
    walk_forward_fold_manifest: list[dict[str, object]] | None
    walk_forward_fold_manifest_content_hash: str | None
    walk_forward_fold_policy_hash: str | None
    candidate_fold_count: int | None
    realized_fold_count: int | None
    classification_registry_version: str | None
    classification_registry_mode: str | None
    classification_registry_hash: str | None
    content_hash: str
    created_at: str


@dataclass(frozen=True)
class PredictionRunSummary:
    prediction_run_id: str
    model_artifact_id: str | None
    dataset_build_id: str | None
    market_data_parent_id: str | None
    prediction_spec_id: str
    prediction_spec: PredictionSpec
    prediction_source_family: str
    rule_strategy_variant: str | None
    ml_strategy_variant: str | None
    promotion_lane_role: str | None
    promotion_lane_role_resolution: str | None
    ml_score_usage_semantics: str | None
    missing_prediction_policy: str | None
    strategy_validity_truth: str | None
    prediction_stage_family: str | None
    prediction_artifact_role: str | None
    source_prediction_artifact_id: str | None
    source_prediction_artifact_ids: tuple[str, ...] | None
    label_column: str | None
    training_target_column: str | None
    label_formula_family: str | None
    target_horizon_family: str | None
    target_horizon_bars: int | None
    target_alignment_truth: str | None
    evaluation_family: str | None
    valuation_convention: str | None
    score_semantics: str
    rule_baseline_recipe: str | None
    regime_gate_semantics: str | None
    gate_benchmark_symbol: str | None
    gate_rule: str | None
    turnover_policy_family: str | None
    entry_rank_threshold: int | None
    exit_rank_threshold: int | None
    selected_fold_list: tuple[str, ...]
    selected_split_list: tuple[str, ...]
    feature_column_list: tuple[str, ...]
    output_column_list: tuple[str, ...]
    row_count_by_fold_and_split: dict[str, dict[str, int]]
    excluded_membership_count_total: int
    excluded_membership_count_by_reason: dict[str, int]
    prediction_artifact_ids: tuple[str, ...]
    benchmark_symbol: str | None
    basket_target_count: int | None
    price_basis_truth: str | None
    temporal_evaluation_mode: str | None
    decision_clock: str | None
    momentum_formula_family: str | None
    gate_formula_family: str | None
    cost_application_truth: str | None
    provenance_resolution: str
    adjusted_verification_status: str | None
    adjusted_verification_reason: str | None
    classification_truth_status: str | None
    promotion_readiness_status: str | None
    promotion_blocker_families: list[str] | None
    promotion_blockers_by_family: dict[str, list[str]] | None
    promotion_blockers: list[str] | None
    benchmark_actionability_status: str | None
    benchmark_actionability_reason: str | None
    walk_forward_fold_manifest: list[dict[str, object]] | None
    walk_forward_fold_manifest_content_hash: str | None
    walk_forward_fold_policy_hash: str | None
    candidate_fold_count: int | None
    realized_fold_count: int | None
    classification_registry_version: str | None
    classification_registry_mode: str | None
    classification_registry_hash: str | None
    content_hash: str
    code_version: str | None
    environment_reference: str | None
    run_started_at: str
    run_completed_at: str


@dataclass(frozen=True)
class PredictionRunVerification:
    prediction_run_id: str
    ok: bool
    issues: tuple[str, ...]


__all__ = [
    "PredictionArtifactSummary",
    "PredictionRow",
    "PredictionRunSummary",
    "PredictionRunVerification",
]
