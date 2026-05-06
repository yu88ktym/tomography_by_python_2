from __future__ import annotations

from typing import Mapping, TypeAlias

import numpy as np
from numpy.typing import NDArray


Point3: TypeAlias = NDArray[np.float64]
Point2: TypeAlias = NDArray[np.float64]
PointSet3: TypeAlias = NDArray[np.float64]
PointSet2: TypeAlias = NDArray[np.float64]
ScalarField3D: TypeAlias = NDArray[np.float64]
ScalarField2D: TypeAlias = NDArray[np.float64]
PhaseVelocityMapping: TypeAlias = Mapping[str, float]


def as_point3(point: Point3 | np.ndarray | list[float] | tuple[float, ...]) -> Point3:
    array = np.asarray(point, dtype=np.float64)
    if array.shape != (3,):
        raise ValueError(f"Expected shape (3,), got {array.shape}")
    return array


def as_points3(points: PointSet3 | np.ndarray | list[list[float]]) -> PointSet3:
    array = np.asarray(points, dtype=np.float64)
    if array.ndim != 2 or array.shape[1] != 3:
        raise ValueError(f"Expected shape (N, 3), got {array.shape}")
    return array


def as_point2(point: Point2 | np.ndarray | list[float] | tuple[float, ...]) -> Point2:
    array = np.asarray(point, dtype=np.float64)
    if array.shape != (2,):
        raise ValueError(f"Expected shape (2,), got {array.shape}")
    return array


def as_points2(points: PointSet2 | np.ndarray | list[list[float]]) -> PointSet2:
    array = np.asarray(points, dtype=np.float64)
    if array.ndim != 2 or array.shape[1] != 2:
        raise ValueError(f"Expected shape (N, 2), got {array.shape}")
    return array


def as_axis(axis: NDArray[np.float64] | np.ndarray | list[float] | tuple[float, ...], name: str) -> NDArray[np.float64]:
    array = np.asarray(axis, dtype=np.float64)
    if array.ndim != 1:
        raise ValueError(f"{name} must be 1-D, got {array.shape}")
    if array.size < 2:
        raise ValueError(f"{name} must contain at least two points")
    if not np.all(np.diff(array) > 0.0):
        raise ValueError(f"{name} must be strictly increasing")
    return array


def as_vector(values: NDArray[np.float64] | np.ndarray | list[float] | tuple[float, ...], name: str) -> NDArray[np.float64]:
    array = np.asarray(values, dtype=np.float64)
    if array.ndim != 1:
        raise ValueError(f"{name} must be 1-D, got {array.shape}")
    if array.size < 2:
        raise ValueError(f"{name} must contain at least two points")
    return array


def as_grid(
    values: ScalarField3D | ScalarField2D | np.ndarray | list,
    expected_shape: tuple[int, ...],
    name: str,
) -> NDArray[np.float64]:
    array = np.asarray(values, dtype=np.float64)
    if array.shape != expected_shape:
        raise ValueError(f"{name} must have shape {expected_shape}, got {array.shape}")
    return array


def normalize_phase(phase: str) -> str:
    normalized = phase.upper()
    if normalized not in {"P", "S"}:
        raise ValueError(f"Unsupported phase: {phase}")
    return normalized
