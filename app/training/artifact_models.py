from __future__ import annotations

from dataclasses import dataclass

from app.training.training_spec import TrainingSpec


@dataclass(frozen=True)
class TrainingMetric:
    training_run_id: str
    fold_id: str
    split_name: str
    metric_name: str
    metric_value: float


@dataclass(frozen=True)
class ModelArtifactSummary:
    model_artifact_id: str
    training_run_id: str
    dataset_build_id: str
    training_spec_id: str
    fold_id: str
    model_role: str
    artifact_format: str
    artifact_hash: str
    target_column_list: tuple[str, ...]
    feature_column_list: tuple[str, ...]
    fitted_transform_chain: tuple[dict[str, object], ...]
    selected_hyperparameters: dict[str, object]
    fit_split_names: tuple[str, ...]
    selection_metric_value: float | None
    created_at: str


@dataclass(frozen=True)
class TrainingRunSummary:
    training_run_id: str
    dataset_build_id: str
    training_spec_id: str
    training_spec: TrainingSpec
    executed_fold_list: tuple[str, ...]
    target_column_list: tuple[str, ...]
    feature_column_list: tuple[str, ...]
    algorithm_family: str
    implementation_library: str
    implementation_version: str
    fold_execution_mode: str
    refit_policy: str | None
    random_seed_policy: str
    determinism_mode: str
    train_transform_chain: tuple[dict[str, object], ...]
    selection_metric: str
    metric_list: tuple[str, ...]
    row_count_by_fold_and_split: dict[str, dict[str, int]]
    dropped_row_count_by_fold_and_reason: dict[str, dict[str, int]]
    model_artifact_ids: tuple[str, ...]
    content_hash: str
    code_version: str | None
    environment_reference: str | None
    hardware_profile: str | None
    run_started_at: str
    run_completed_at: str


@dataclass(frozen=True)
class TrainingRunVerification:
    training_run_id: str
    ok: bool
    issues: tuple[str, ...]


@dataclass(frozen=True)
class TrainingDiagnostics:
    training_run_id: str
    payload: dict[str, object]


__all__ = [
    "ModelArtifactSummary",
    "TrainingMetric",
    "TrainingDiagnostics",
    "TrainingRunSummary",
    "TrainingRunVerification",
]
