from __future__ import annotations

import numpy as np

from app.math_engine._common import as_float_array, normalize_vector, require_square_matrix, require_vector
from app.math_engine.types import GershgorinDisc, RayleighResult, SpectralDiagnostics


def rayleigh_quotient(matrix, vector) -> RayleighResult:
    matrix_arr = require_square_matrix(as_float_array(matrix))
    vector_arr = require_vector(as_float_array(vector))
    if matrix_arr.shape[1] != vector_arr.shape[0]:
        raise ValueError("matrix and vector dimensions must align")
    denominator = float(vector_arr @ vector_arr)
    if denominator == 0.0:
        raise ValueError("vector norm must be non-zero")
    value = float(vector_arr @ matrix_arr @ vector_arr) / denominator
    return RayleighResult(
        value=value,
        denominator=denominator,
        normalized_vector=normalize_vector(vector_arr),
    )


def gershgorin_discs(matrix) -> list[GershgorinDisc]:
    matrix_arr = require_square_matrix(as_float_array(matrix))
    discs: list[GershgorinDisc] = []
    for row_index in range(matrix_arr.shape[0]):
        center = float(matrix_arr[row_index, row_index])
        radius = float(np.sum(np.abs(matrix_arr[row_index, :]))) - abs(center)
        discs.append(GershgorinDisc(center=center, radius=radius))
    return discs


def is_symmetric(matrix, *, tol: float = 1e-10) -> bool:
    matrix_arr = require_square_matrix(as_float_array(matrix))
    return bool(np.allclose(matrix_arr, matrix_arr.T, atol=tol, rtol=0.0))


def is_orthogonal(matrix, *, tol: float = 1e-10) -> bool:
    matrix_arr = require_square_matrix(as_float_array(matrix))
    identity = np.eye(matrix_arr.shape[0], dtype=np.float64)
    return bool(np.allclose(matrix_arr.T @ matrix_arr, identity, atol=tol, rtol=0.0))


def is_normal_real(matrix, *, tol: float = 1e-10) -> bool:
    matrix_arr = require_square_matrix(as_float_array(matrix))
    return bool(np.allclose(matrix_arr.T @ matrix_arr, matrix_arr @ matrix_arr.T, atol=tol, rtol=0.0))


def classify_operator_structure(matrix, *, tol: float = 1e-10) -> SpectralDiagnostics:
    matrix_arr = as_float_array(matrix)
    is_square = matrix_arr.ndim == 2 and matrix_arr.shape[0] == matrix_arr.shape[1]
    spectral_radius_upper_bound = 0.0
    if is_square:
        discs = gershgorin_discs(matrix_arr)
        spectral_radius_upper_bound = max(abs(disc.center) + disc.radius for disc in discs) if discs else 0.0
    return SpectralDiagnostics(
        shape=tuple(matrix_arr.shape),
        is_square=is_square,
        is_symmetric=is_square and is_symmetric(matrix_arr, tol=tol),
        is_orthogonal=is_square and is_orthogonal(matrix_arr, tol=tol),
        is_normal_real=is_square and is_normal_real(matrix_arr, tol=tol),
        frobenius_norm=float(np.linalg.norm(matrix_arr)),
        spectral_radius_upper_bound=float(spectral_radius_upper_bound),
    )
