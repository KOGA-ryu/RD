from __future__ import annotations

import numpy as np

from app.math_engine import (
    classify_operator_structure,
    gershgorin_discs,
    is_normal_real,
    is_orthogonal,
    is_symmetric,
    rayleigh_quotient,
)


def test_rayleigh_quotient_matches_diagonal_entry_for_basis_vector() -> None:
    matrix = np.diag([2.0, 5.0, 7.0])
    vector = np.array([0.0, 1.0, 0.0])

    result = rayleigh_quotient(matrix, vector)

    assert result.value == 5.0
    assert result.denominator == 1.0
    assert np.allclose(result.normalized_vector, vector)


def test_gershgorin_discs_bound_simple_matrix_eigenvalues() -> None:
    matrix = np.array([[4.0, 1.0], [2.0, 3.0]])

    discs = gershgorin_discs(matrix)

    assert [(disc.center, disc.radius) for disc in discs] == [(4.0, 1.0), (3.0, 2.0)]


def test_structure_classification_detects_symmetric_orthogonal_and_normal_cases() -> None:
    symmetric = np.array([[2.0, 1.0], [1.0, 2.0]])
    orthogonal = np.array([[0.0, -1.0], [1.0, 0.0]])

    symmetric_diag = classify_operator_structure(symmetric)
    orthogonal_diag = classify_operator_structure(orthogonal)

    assert is_symmetric(symmetric) is True
    assert is_orthogonal(orthogonal) is True
    assert is_normal_real(orthogonal) is True
    assert symmetric_diag.is_symmetric is True
    assert symmetric_diag.is_orthogonal is False
    assert orthogonal_diag.is_orthogonal is True
    assert orthogonal_diag.spectral_radius_upper_bound >= 1.0


def test_structure_classification_rejects_non_square_matrix_for_strict_predicates() -> None:
    rectangular = np.array([[1.0, 2.0, 3.0]])

    diagnostics = classify_operator_structure(rectangular)

    assert diagnostics.is_square is False
    assert diagnostics.is_symmetric is False
    assert diagnostics.is_orthogonal is False
    assert diagnostics.is_normal_real is False
