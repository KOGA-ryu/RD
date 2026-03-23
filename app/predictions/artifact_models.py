from __future__ import annotations

from dataclasses import dataclass

from app.predictions.prediction_spec import PredictionSpec


@dataclass(frozen=True)
class PredictionRow:
    prediction_artifact_id: str
    prediction_run_id: str
    model_artifact_id: str
    training_run_id: str
    dataset_build_id: str
    observation_id: str
    fold_id: str
    split_name: str
    ticker: str
    timeframe: str
    as_of_ts: str
    prediction_available_ts: str | None
    pred__forward_return_5: float


@dataclass(frozen=True)
class PredictionArtifactSummary:
    prediction_artifact_id: str
    prediction_run_id: str
    model_artifact_id: str
    training_run_id: str
    dataset_build_id: str
    prediction_spec_id: str
    prediction_spec: PredictionSpec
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
    content_hash: str
    created_at: str


@dataclass(frozen=True)
class PredictionRunSummary:
    prediction_run_id: str
    model_artifact_id: str
    dataset_build_id: str
    prediction_spec_id: str
    prediction_spec: PredictionSpec
    selected_fold_list: tuple[str, ...]
    selected_split_list: tuple[str, ...]
    feature_column_list: tuple[str, ...]
    output_column_list: tuple[str, ...]
    row_count_by_fold_and_split: dict[str, dict[str, int]]
    excluded_membership_count_total: int
    excluded_membership_count_by_reason: dict[str, int]
    prediction_artifact_ids: tuple[str, ...]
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

