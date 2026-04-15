from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class GershgorinDisc:
    center: float
    radius: float


@dataclass(frozen=True)
class RayleighResult:
    value: float
    denominator: float
    normalized_vector: FloatArray


@dataclass(frozen=True)
class SpectralDiagnostics:
    shape: tuple[int, int]
    is_square: bool
    is_symmetric: bool
    is_orthogonal: bool
    is_normal_real: bool
    frobenius_norm: float
    spectral_radius_upper_bound: float


@dataclass(frozen=True)
class SvdResult:
    left_singular_vectors: FloatArray
    singular_values: FloatArray
    right_singular_vectors_t: FloatArray
    reconstructed: FloatArray


@dataclass(frozen=True)
class PolarResult:
    unitary_factor: FloatArray
    positive_semidefinite_factor: FloatArray
    reconstructed: FloatArray


@dataclass(frozen=True)
class LowRankApproximation:
    rank_k: int
    left_singular_vectors: FloatArray
    singular_values: FloatArray
    right_singular_vectors_t: FloatArray
    approximation: FloatArray


@dataclass(frozen=True)
class HessenbergResult:
    orthogonal_q: FloatArray
    hessenberg: FloatArray


@dataclass(frozen=True)
class PowerIterationResult:
    eigenvalue: float
    eigenvector: FloatArray
    iterations: int
    converged: bool
    residual_norm: float


@dataclass(frozen=True)
class InversePowerIterationResult:
    eigenvalue: float
    eigenvector: FloatArray
    shift: float | None
    iterations: int
    converged: bool
    residual_norm: float


@dataclass(frozen=True)
class QrEigenResult:
    eigenvalues: FloatArray
    quasi_upper_triangular: FloatArray
    iterations: int
    converged: bool
    trailing_subdiagonal_norm: float


@dataclass(frozen=True)
class ShiftedQrEigenResult:
    eigenvalues: FloatArray
    quasi_upper_triangular: FloatArray
    iterations: int
    converged: bool
    trailing_subdiagonal_norm: float
    shifts: tuple[float, ...]


@dataclass(frozen=True)
class ArnoldiResult:
    basis: FloatArray
    hessenberg: FloatArray
    iterations: int


@dataclass(frozen=True)
class LanczosResult:
    basis: FloatArray
    tridiagonal: FloatArray
    alpha: FloatArray
    beta: FloatArray
    iterations: int


@dataclass(frozen=True)
class GmresResult:
    solution: FloatArray
    residual_norm: float
    iterations: int
    converged: bool
    residual_history: tuple[float, ...]
