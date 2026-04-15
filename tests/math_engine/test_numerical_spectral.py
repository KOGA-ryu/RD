from __future__ import annotations

import numpy as np
import pytest

from app.math_engine import (
    arnoldi_iteration,
    gmres_solve,
    hessenberg_reduction,
    inverse_power_iteration,
    lanczos_iteration,
    power_iteration,
    qr_eigenvalues,
    shifted_qr_eigenvalues,
)


def test_power_iteration_converges_to_dominant_eigenvalue_on_diagonal_matrix() -> None:
    matrix = np.diag([5.0, 2.0, 1.0])

    result = power_iteration(matrix, max_iterations=50, tol=1e-12)

    assert result.converged is True
    assert abs(result.eigenvalue - 5.0) < 1e-8
    assert result.residual_norm < 1e-6


def test_inverse_power_iteration_targets_smallest_eigenvalue_without_shift() -> None:
    matrix = np.diag([5.0, 2.0, 1.0])

    result = inverse_power_iteration(matrix, max_iterations=50, tol=1e-12)

    assert result.converged is True
    assert abs(result.eigenvalue - 1.0) < 1e-8
    assert result.residual_norm < 1e-6


def test_hessenberg_reduction_preserves_similarity() -> None:
    matrix = np.array([[4.0, 1.0, 2.0], [3.0, 5.0, 1.0], [0.0, 2.0, 6.0]])

    result = hessenberg_reduction(matrix)

    reconstructed = result.orthogonal_q @ result.hessenberg @ result.orthogonal_q.T
    assert np.allclose(reconstructed, matrix)
    assert np.allclose(np.tril(result.hessenberg, k=-2), 0.0)


def test_qr_methods_recover_eigenvalues_for_simple_symmetric_matrix() -> None:
    matrix = np.array([[2.0, 1.0], [1.0, 2.0]])

    plain = qr_eigenvalues(matrix, max_iterations=100, tol=1e-12)
    shifted = shifted_qr_eigenvalues(matrix, max_iterations=100, tol=1e-12)

    assert plain.converged is True
    assert shifted.converged is True
    assert np.allclose(np.sort(plain.eigenvalues), np.array([1.0, 3.0]), atol=1e-6)
    assert np.allclose(np.sort(shifted.eigenvalues), np.array([1.0, 3.0]), atol=1e-6)


def test_arnoldi_and_lanczos_build_expected_companion_matrices() -> None:
    matrix = np.array([[2.0, 1.0], [1.0, 2.0]])
    initial = np.array([1.0, 0.0])

    arnoldi = arnoldi_iteration(matrix, initial, 2)
    lanczos = lanczos_iteration(matrix, initial, 2)

    assert arnoldi.basis.shape[0] == 2
    assert arnoldi.hessenberg.shape == (3, 2)
    assert lanczos.tridiagonal.shape == (2, 2)
    assert np.allclose(lanczos.tridiagonal, lanczos.tridiagonal.T)


def test_gmres_solves_small_linear_system() -> None:
    matrix = np.array([[4.0, 1.0], [1.0, 3.0]])
    rhs = np.array([1.0, 2.0])

    result = gmres_solve(matrix, rhs, max_iterations=10, tol=1e-10)

    assert result.converged is True
    assert np.allclose(matrix @ result.solution, rhs, atol=1e-8)
    assert result.residual_norm < 1e-8


def test_shifted_qr_rejects_non_symmetric_matrix() -> None:
    with pytest.raises(ValueError, match="requires a symmetric matrix"):
        shifted_qr_eigenvalues(np.array([[1.0, 2.0], [0.0, 1.0]]))
