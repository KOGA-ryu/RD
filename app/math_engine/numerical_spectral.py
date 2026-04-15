from __future__ import annotations

import numpy as np
from scipy.linalg import hessenberg as scipy_hessenberg
from scipy.linalg import solve as scipy_solve

from app.math_engine._common import (
    as_float_array,
    normalize_vector,
    require_square_matrix,
    require_vector,
    validate_tol_and_iterations,
)
from app.math_engine.spectral_core import is_symmetric
from app.math_engine.types import (
    ArnoldiResult,
    GmresResult,
    HessenbergResult,
    InversePowerIterationResult,
    LanczosResult,
    PowerIterationResult,
    QrEigenResult,
    ShiftedQrEigenResult,
)


def hessenberg_reduction(matrix) -> HessenbergResult:
    matrix_arr = require_square_matrix(as_float_array(matrix))
    hessenberg, orthogonal_q = scipy_hessenberg(matrix_arr, calc_q=True)
    return HessenbergResult(
        orthogonal_q=np.asarray(orthogonal_q, dtype=np.float64),
        hessenberg=np.asarray(hessenberg, dtype=np.float64),
    )


def power_iteration(matrix, initial_vector=None, *, max_iterations: int = 100, tol: float = 1e-10) -> PowerIterationResult:
    matrix_arr = require_square_matrix(as_float_array(matrix))
    validate_tol_and_iterations(tol=tol, max_iterations=max_iterations)
    vector = _initial_vector(matrix_arr.shape[0], initial_vector)
    prev_value = None
    iterations = 0
    converged = False
    for iterations in range(1, max_iterations + 1):
        next_vector = matrix_arr @ vector
        vector = normalize_vector(next_vector)
        eigenvalue = float(vector @ matrix_arr @ vector)
        if prev_value is not None and abs(eigenvalue - prev_value) <= tol:
            converged = True
            break
        prev_value = eigenvalue
    residual_norm = float(np.linalg.norm(matrix_arr @ vector - eigenvalue * vector))
    return PowerIterationResult(
        eigenvalue=eigenvalue,
        eigenvector=vector,
        iterations=iterations,
        converged=converged,
        residual_norm=residual_norm,
    )


def inverse_power_iteration(
    matrix,
    *,
    shift: float | None = None,
    initial_vector=None,
    max_iterations: int = 100,
    tol: float = 1e-10,
) -> InversePowerIterationResult:
    matrix_arr = require_square_matrix(as_float_array(matrix))
    validate_tol_and_iterations(tol=tol, max_iterations=max_iterations)
    sigma = 0.0 if shift is None else float(shift)
    shifted = matrix_arr - sigma * np.eye(matrix_arr.shape[0], dtype=np.float64)
    vector = _initial_vector(matrix_arr.shape[0], initial_vector)
    prev_value = None
    iterations = 0
    converged = False
    for iterations in range(1, max_iterations + 1):
        try:
            next_vector = scipy_solve(shifted, vector, assume_a="gen")
        except Exception as exc:
            raise ValueError("inverse power iteration failed to solve shifted system") from exc
        vector = normalize_vector(next_vector)
        eigenvalue = float(vector @ matrix_arr @ vector)
        if prev_value is not None and abs(eigenvalue - prev_value) <= tol:
            converged = True
            break
        prev_value = eigenvalue
    residual_norm = float(np.linalg.norm(matrix_arr @ vector - eigenvalue * vector))
    return InversePowerIterationResult(
        eigenvalue=eigenvalue,
        eigenvector=vector,
        shift=shift,
        iterations=iterations,
        converged=converged,
        residual_norm=residual_norm,
    )


def qr_eigenvalues(matrix, *, max_iterations: int = 100, tol: float = 1e-10) -> QrEigenResult:
    matrix_arr = require_square_matrix(as_float_array(matrix))
    validate_tol_and_iterations(tol=tol, max_iterations=max_iterations)
    current = matrix_arr.copy()
    converged = False
    iterations = 0
    for iterations in range(1, max_iterations + 1):
        q, r = np.linalg.qr(current)
        current = r @ q
        trailing_subdiagonal_norm = _subdiagonal_norm(current)
        if trailing_subdiagonal_norm <= tol:
            converged = True
            break
    return QrEigenResult(
        eigenvalues=np.diag(current).copy(),
        quasi_upper_triangular=current,
        iterations=iterations,
        converged=converged,
        trailing_subdiagonal_norm=float(_subdiagonal_norm(current)),
    )


def shifted_qr_eigenvalues(matrix, *, max_iterations: int = 100, tol: float = 1e-10) -> ShiftedQrEigenResult:
    matrix_arr = require_square_matrix(as_float_array(matrix))
    validate_tol_and_iterations(tol=tol, max_iterations=max_iterations)
    if not is_symmetric(matrix_arr, tol=tol):
        raise ValueError("shifted_qr_eigenvalues currently requires a symmetric matrix")
    current = matrix_arr.copy()
    shifts: list[float] = []
    converged = False
    iterations = 0
    for iterations in range(1, max_iterations + 1):
        shift = _wilkinson_shift(current)
        shifts.append(shift)
        q, r = np.linalg.qr(current - shift * np.eye(current.shape[0], dtype=np.float64))
        current = r @ q + shift * np.eye(current.shape[0], dtype=np.float64)
        trailing_subdiagonal_norm = _subdiagonal_norm(current)
        if trailing_subdiagonal_norm <= tol:
            converged = True
            break
    return ShiftedQrEigenResult(
        eigenvalues=np.diag(current).copy(),
        quasi_upper_triangular=current,
        iterations=iterations,
        converged=converged,
        trailing_subdiagonal_norm=float(_subdiagonal_norm(current)),
        shifts=tuple(shifts),
    )


def arnoldi_iteration(matrix, initial_vector, steps: int) -> ArnoldiResult:
    matrix_arr = require_square_matrix(as_float_array(matrix))
    if steps <= 0:
        raise ValueError("steps must be positive")
    basis_vectors: list[np.ndarray] = [normalize_vector(require_vector(as_float_array(initial_vector)))]
    hessenberg = np.zeros((steps + 1, steps), dtype=np.float64)
    iterations = 0
    for iterations in range(steps):
        w = matrix_arr @ basis_vectors[iterations]
        for inner_index in range(iterations + 1):
            hessenberg[inner_index, iterations] = float(basis_vectors[inner_index] @ w)
            w = w - hessenberg[inner_index, iterations] * basis_vectors[inner_index]
        hessenberg[iterations + 1, iterations] = float(np.linalg.norm(w))
        if hessenberg[iterations + 1, iterations] == 0.0:
            iterations += 1
            break
        basis_vectors.append(w / hessenberg[iterations + 1, iterations])
    basis = np.column_stack(basis_vectors)
    return ArnoldiResult(basis=basis, hessenberg=hessenberg, iterations=iterations)


def lanczos_iteration(matrix, initial_vector, steps: int) -> LanczosResult:
    matrix_arr = require_square_matrix(as_float_array(matrix))
    if not is_symmetric(matrix_arr):
        raise ValueError("lanczos_iteration requires a symmetric matrix")
    if steps <= 0:
        raise ValueError("steps must be positive")
    q_prev = np.zeros(matrix_arr.shape[0], dtype=np.float64)
    q = normalize_vector(require_vector(as_float_array(initial_vector)))
    alpha = np.zeros(steps, dtype=np.float64)
    beta = np.zeros(max(steps - 1, 0), dtype=np.float64)
    basis = np.zeros((matrix_arr.shape[0], steps), dtype=np.float64)
    iterations = 0
    beta_prev = 0.0
    for index in range(steps):
        basis[:, index] = q
        z = matrix_arr @ q - beta_prev * q_prev
        alpha[index] = float(q @ z)
        z = z - alpha[index] * q
        if index < steps - 1:
            beta[index] = float(np.linalg.norm(z))
            if beta[index] == 0.0:
                iterations = index + 1
                break
            q_prev = q
            q = z / beta[index]
            beta_prev = beta[index]
        iterations = index + 1
    tridiagonal = np.diag(alpha)
    if steps > 1:
        tridiagonal += np.diag(beta, 1) + np.diag(beta, -1)
    return LanczosResult(
        basis=basis[:, :iterations],
        tridiagonal=tridiagonal[:iterations, :iterations],
        alpha=alpha[:iterations],
        beta=beta[: max(iterations - 1, 0)],
        iterations=iterations,
    )


def gmres_solve(matrix, rhs, *, initial_guess=None, max_iterations: int = 100, tol: float = 1e-10) -> GmresResult:
    matrix_arr = require_square_matrix(as_float_array(matrix))
    rhs_arr = require_vector(as_float_array(rhs))
    if matrix_arr.shape[0] != rhs_arr.shape[0]:
        raise ValueError("matrix and rhs dimensions must align")
    validate_tol_and_iterations(tol=tol, max_iterations=max_iterations)
    x0 = np.zeros_like(rhs_arr) if initial_guess is None else require_vector(as_float_array(initial_guess))
    if x0.shape != rhs_arr.shape:
        raise ValueError("initial_guess dimensions must align with rhs")
    residual = rhs_arr - matrix_arr @ x0
    beta = float(np.linalg.norm(residual))
    if beta <= tol:
        return GmresResult(solution=x0, residual_norm=beta, iterations=0, converged=True, residual_history=(beta,))

    q_vectors = [residual / beta]
    hessenberg = np.zeros((max_iterations + 1, max_iterations), dtype=np.float64)
    residual_history = [beta]
    solution = x0.copy()
    converged = False
    iterations = 0

    for iterations in range(1, max_iterations + 1):
        w = matrix_arr @ q_vectors[iterations - 1]
        for inner_index in range(iterations):
            hessenberg[inner_index, iterations - 1] = float(q_vectors[inner_index] @ w)
            w = w - hessenberg[inner_index, iterations - 1] * q_vectors[inner_index]
        hessenberg[iterations, iterations - 1] = float(np.linalg.norm(w))
        if hessenberg[iterations, iterations - 1] != 0.0 and iterations < max_iterations:
            q_vectors.append(w / hessenberg[iterations, iterations - 1])

        least_squares_rhs = np.zeros(iterations + 1, dtype=np.float64)
        least_squares_rhs[0] = beta
        y, *_ = np.linalg.lstsq(hessenberg[: iterations + 1, :iterations], least_squares_rhs, rcond=None)
        q_basis = np.column_stack(q_vectors[:iterations])
        solution = x0 + q_basis @ y
        residual_norm = float(np.linalg.norm(rhs_arr - matrix_arr @ solution))
        residual_history.append(residual_norm)
        if residual_norm <= tol:
            converged = True
            break

    return GmresResult(
        solution=solution,
        residual_norm=float(np.linalg.norm(rhs_arr - matrix_arr @ solution)),
        iterations=iterations,
        converged=converged,
        residual_history=tuple(residual_history),
    )


def _initial_vector(size: int, initial_vector) -> np.ndarray:
    if initial_vector is None:
        vector = np.ones(size, dtype=np.float64)
    else:
        vector = require_vector(as_float_array(initial_vector))
        if vector.shape[0] != size:
            raise ValueError("initial_vector dimensions must align with matrix")
    return normalize_vector(vector)


def _subdiagonal_norm(matrix: np.ndarray) -> float:
    return float(np.linalg.norm(np.tril(matrix, k=-1)))


def _wilkinson_shift(matrix: np.ndarray) -> float:
    if matrix.shape[0] < 2:
        return float(matrix[-1, -1])
    a = float(matrix[-2, -2])
    b = float(matrix[-2, -1])
    c = float(matrix[-1, -1])
    delta = (a - c) / 2.0
    sign = 1.0 if delta >= 0.0 else -1.0
    denominator = abs(delta) + np.sqrt(delta * delta + b * b)
    if denominator == 0.0:
        return c
    return c - sign * (b * b) / denominator
