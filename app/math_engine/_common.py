from __future__ import annotations

import numpy as np

from app.math_engine.types import FloatArray


def as_float_array(value) -> FloatArray:
    return np.asarray(value, dtype=np.float64)


def require_square_matrix(matrix: FloatArray) -> FloatArray:
    if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
        raise ValueError("matrix must be square")
    return matrix


def require_vector(vector: FloatArray) -> FloatArray:
    if vector.ndim != 1:
        raise ValueError("vector must be one-dimensional")
    return vector


def normalize_vector(vector: FloatArray, *, allow_zero: bool = False) -> FloatArray:
    norm = float(np.linalg.norm(vector))
    if norm == 0.0:
        if allow_zero:
            return vector.copy()
        raise ValueError("vector norm must be non-zero")
    return vector / norm


def validate_tol_and_iterations(*, tol: float, max_iterations: int) -> None:
    if tol <= 0.0:
        raise ValueError("tol must be positive")
    if max_iterations <= 0:
        raise ValueError("max_iterations must be positive")
