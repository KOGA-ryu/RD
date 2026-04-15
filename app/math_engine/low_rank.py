from __future__ import annotations

import numpy as np
from scipy.linalg import polar as scipy_polar

from app.math_engine._common import as_float_array
from app.math_engine.types import LowRankApproximation, PolarResult, SvdResult


def svd(matrix, *, full_matrices: bool = False) -> SvdResult:
    matrix_arr = as_float_array(matrix)
    u, singular_values, vh = np.linalg.svd(matrix_arr, full_matrices=full_matrices)
    reconstructed = (u * singular_values) @ vh
    return SvdResult(
        left_singular_vectors=u,
        singular_values=singular_values,
        right_singular_vectors_t=vh,
        reconstructed=reconstructed,
    )


def polar_decomposition(matrix) -> PolarResult:
    matrix_arr = as_float_array(matrix)
    unitary_factor, positive_semidefinite_factor = scipy_polar(matrix_arr)
    return PolarResult(
        unitary_factor=np.asarray(unitary_factor, dtype=np.float64),
        positive_semidefinite_factor=np.asarray(positive_semidefinite_factor, dtype=np.float64),
        reconstructed=np.asarray(unitary_factor @ positive_semidefinite_factor, dtype=np.float64),
    )


def estimate_numerical_rank(singular_values, *, tol: float = 1e-10) -> int:
    if tol <= 0.0:
        raise ValueError("tol must be positive")
    singular_values_arr = as_float_array(singular_values)
    if singular_values_arr.ndim != 1:
        raise ValueError("singular_values must be one-dimensional")
    return int(np.count_nonzero(singular_values_arr > tol))


def truncate_svd(svd_result: SvdResult, rank_k: int) -> LowRankApproximation:
    if rank_k <= 0:
        raise ValueError("rank_k must be positive")
    max_rank = int(svd_result.singular_values.shape[0])
    if rank_k > max_rank:
        raise ValueError("rank_k may not exceed the available singular value count")
    u_k = svd_result.left_singular_vectors[:, :rank_k]
    s_k = svd_result.singular_values[:rank_k]
    vh_k = svd_result.right_singular_vectors_t[:rank_k, :]
    approximation = (u_k * s_k) @ vh_k
    return LowRankApproximation(
        rank_k=rank_k,
        left_singular_vectors=u_k,
        singular_values=s_k,
        right_singular_vectors_t=vh_k,
        approximation=approximation,
    )
