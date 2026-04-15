from __future__ import annotations

import numpy as np

from app.math_engine import estimate_numerical_rank, is_orthogonal, polar_decomposition, svd, truncate_svd


def test_svd_and_rank_estimation_handle_rank_deficient_matrix() -> None:
    matrix = np.array(
        [
            [1.0, 2.0, 3.0],
            [2.0, 4.0, 6.0],
            [1.0, 1.0, 1.0],
        ]
    )

    result = svd(matrix)

    assert np.allclose(result.reconstructed, matrix)
    assert np.all(np.diff(result.singular_values) <= 1e-12)
    assert estimate_numerical_rank(result.singular_values, tol=1e-8) == 2


def test_truncate_svd_builds_rank_one_approximation() -> None:
    matrix = np.array([[3.0, 0.0], [0.0, 1.0]])
    result = svd(matrix)

    approximation = truncate_svd(result, 1)

    assert approximation.rank_k == 1
    assert approximation.approximation.shape == matrix.shape
    assert np.linalg.norm(matrix - approximation.approximation) < np.linalg.norm(matrix)


def test_polar_decomposition_recovers_orthogonal_and_positive_factors() -> None:
    matrix = np.array([[2.0, 0.0], [1.0, 1.0]])

    result = polar_decomposition(matrix)

    assert np.allclose(result.reconstructed, matrix)
    assert is_orthogonal(result.unitary_factor, tol=1e-8) is True
    assert np.allclose(result.positive_semidefinite_factor, result.positive_semidefinite_factor.T, atol=1e-8)
    assert np.all(np.linalg.eigvalsh(result.positive_semidefinite_factor) >= -1e-8)
