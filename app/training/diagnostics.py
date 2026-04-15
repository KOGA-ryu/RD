from __future__ import annotations

from typing import Any

import numpy as np

from app.dataset_builder.artifact_models import DatasetRow
from app.math_engine import classify_operator_structure, estimate_numerical_rank, svd


def build_training_diagnostics(
    *,
    rows: list[DatasetRow],
    feature_column_list: list[str],
    target_column: str,
) -> dict[str, Any]:
    if not rows:
        raise ValueError("training diagnostics require at least one row")
    x_matrix = np.asarray(
        [
            [float(getattr(row, column_name)) for column_name in feature_column_list]
            for row in rows
        ],
        dtype=np.float64,
    )
    y_vector = np.asarray([float(getattr(row, target_column)) for row in rows], dtype=np.float64)
    svd_result = svd(x_matrix, full_matrices=False)
    singular_values = svd_result.singular_values
    gram_diagnostics = classify_operator_structure(x_matrix.T @ x_matrix)
    max_rank = int(min(x_matrix.shape))
    return {
        "basis": "train_split_design_matrix",
        "feature_matrix_shape": [int(x_matrix.shape[0]), int(x_matrix.shape[1])],
        "target_vector_shape": [int(y_vector.shape[0])],
        "feature_column_list": list(feature_column_list),
        "target_column": target_column,
        "row_count": len(rows),
        "rank_estimate": estimate_numerical_rank(singular_values, tol=1e-10),
        "singular_values": [float(value) for value in singular_values.tolist()],
        "condition_estimate": _build_condition_estimate(singular_values),
        "gram_matrix_diagnostics": {
            "shape": list(gram_diagnostics.shape),
            "is_square": gram_diagnostics.is_square,
            "is_symmetric": gram_diagnostics.is_symmetric,
            "is_orthogonal": gram_diagnostics.is_orthogonal,
            "is_normal_real": gram_diagnostics.is_normal_real,
            "frobenius_norm": gram_diagnostics.frobenius_norm,
            "spectral_radius_upper_bound": gram_diagnostics.spectral_radius_upper_bound,
        },
        "low_rank_summary": {
            f"rank_{rank_k}": _singular_mass_ratio(singular_values, rank_k)
            for rank_k in range(1, max_rank + 1)
        },
        "target_norm": float(np.linalg.norm(y_vector)),
    }


def _build_condition_estimate(singular_values: np.ndarray) -> float | None:
    if singular_values.size == 0:
        return None
    min_nonzero = [float(value) for value in singular_values.tolist() if value > 1e-10]
    if not min_nonzero:
        return None
    return float(np.max(singular_values)) / min(min_nonzero)


def _singular_mass_ratio(singular_values: np.ndarray, rank_k: int) -> float:
    total_mass = float(np.sum(singular_values))
    if total_mass == 0.0:
        return 0.0
    return float(np.sum(singular_values[:rank_k])) / total_mass


__all__ = ["build_training_diagnostics"]
