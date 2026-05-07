from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.interpolate import RegularGridInterpolator

from seismic_tomography.domain.earth_model._shared import (
    Point3,
    PointSet3,
    ScalarField3D,
    as_axis,
    as_grid,
    as_point3,
    as_points3,
    as_vector,
    normalize_phase,
)


class VelocityModel(ABC):
    """地震波速度モデルの共通問い合わせインターフェースです."""

    def velocity_at(self, point: Point3 | np.ndarray | list[float] | tuple[float, ...], phase: str) -> float:
        query = as_point3(point)
        return float(self.velocities_at(query[np.newaxis, :], phase)[0])

    def gradient_at(self, point: Point3 | np.ndarray | list[float] | tuple[float, ...], phase: str) -> Point3:
        query = as_point3(point)
        return self.gradients_at(query[np.newaxis, :], phase)[0]

    @abstractmethod
    def velocities_at(self, points: PointSet3 | np.ndarray | list[list[float]], phase: str) -> NDArray[np.float64]:
        """複数点における波速をまとめて返します."""
        ...

    @abstractmethod
    def gradients_at(self, points: PointSet3 | np.ndarray | list[list[float]], phase: str) -> NDArray[np.float64]:
        """複数点における速度勾配をまとめて返します."""
        ...


@dataclass(slots=True)
class LayeredVelocityModel(VelocityModel):
    """深さ 1 次元の速度プロファイルを表す速度モデルです."""

    depths: NDArray[np.float64]
    p_velocities: NDArray[np.float64]
    s_velocities: NDArray[np.float64]

    def __post_init__(self) -> None:
        self.depths = as_axis(self.depths, "depths")
        self.p_velocities = as_vector(self.p_velocities, "p_velocities")
        self.s_velocities = as_vector(self.s_velocities, "s_velocities")
        if self.p_velocities.shape != self.depths.shape:
            raise ValueError("p_velocities must have the same shape as depths")
        if self.s_velocities.shape != self.depths.shape:
            raise ValueError("s_velocities must have the same shape as depths")
        self._p_gradients = np.gradient(self.p_velocities, self.depths, edge_order=1)
        self._s_gradients = np.gradient(self.s_velocities, self.depths, edge_order=1)

    def velocities_at(self, points: PointSet3 | np.ndarray | list[list[float]], phase: str) -> NDArray[np.float64]:
        queries = as_points3(points)
        depths = queries[:, 2]
        values = self._phase_values(phase)
        return np.asarray(np.interp(depths, self.depths, values), dtype=np.float64)

    def gradients_at(self, points: PointSet3 | np.ndarray | list[list[float]], phase: str) -> NDArray[np.float64]:
        queries = as_points3(points)
        depths = queries[:, 2]
        gradients = self._phase_gradients(phase)
        grad_depth = np.asarray(np.interp(depths, self.depths, gradients), dtype=np.float64)
        zeros = np.zeros_like(grad_depth)
        # 返り値は (N, 3) の形状で、勾配ベクトルの x, y 成分は 0 として返します。
        return np.column_stack((zeros, zeros, grad_depth)) 

    def _phase_values(self, phase: str) -> NDArray[np.float64]:
        return self.p_velocities if normalize_phase(phase) == "P" else self.s_velocities

    def _phase_gradients(self, phase: str) -> NDArray[np.float64]:
        return self._p_gradients if normalize_phase(phase) == "P" else self._s_gradients


@dataclass(slots=True)
class GridVelocityModel(VelocityModel):
    """3 次元グリッド上で定義された速度場を表す速度モデルです."""

    colatitudes: NDArray[np.float64]
    longitudes: NDArray[np.float64]
    depths: NDArray[np.float64]
    p_velocities: ScalarField3D
    s_velocities: ScalarField3D

    def __post_init__(self) -> None:
        self.colatitudes = as_axis(self.colatitudes, "colatitudes")
        self.longitudes = as_axis(self.longitudes, "longitudes")
        self.depths = as_axis(self.depths, "depths")
        expected_shape = (self.colatitudes.size, self.longitudes.size, self.depths.size)
        self.p_velocities = as_grid(self.p_velocities, expected_shape, "p_velocities")
        self.s_velocities = as_grid(self.s_velocities, expected_shape, "s_velocities")
        self._velocity_interpolators = {
            "P": self._build_interpolator(self.p_velocities),
            "S": self._build_interpolator(self.s_velocities),
        }
        self._gradient_interpolators = {
            "P": self._build_gradient_interpolators(self.p_velocities),
            "S": self._build_gradient_interpolators(self.s_velocities),
        }

    def velocities_at(self, points: PointSet3 | np.ndarray | list[list[float]], phase: str) -> NDArray[np.float64]:
        queries = as_points3(points)
        self._validate_points_in_bounds(queries)
        interpolator = self._velocity_interpolators[normalize_phase(phase)]
        return np.asarray(interpolator(queries), dtype=np.float64).reshape(-1)

    def gradients_at(self, points: PointSet3 | np.ndarray | list[list[float]], phase: str) -> NDArray[np.float64]:
        queries = as_points3(points)
        self._validate_points_in_bounds(queries)
        interpolators = self._gradient_interpolators[normalize_phase(phase)]
        return np.column_stack(
            [np.asarray(interpolator(queries), dtype=np.float64).reshape(-1) for interpolator in interpolators]
        )

    def _build_interpolator(self, values: ScalarField3D) -> RegularGridInterpolator:
        return RegularGridInterpolator(
            (self.colatitudes, self.longitudes, self.depths),
            values,
            bounds_error=True,
        )

    def _build_gradient_interpolators(
        self,
        values: ScalarField3D,
    ) -> tuple[RegularGridInterpolator, RegularGridInterpolator, RegularGridInterpolator]:
        edge_order = 2 if min(self.colatitudes.size, self.longitudes.size, self.depths.size) >= 3 else 1
        grad_colatitude, grad_longitude, grad_depth = np.gradient(
            values,
            self.colatitudes,
            self.longitudes,
            self.depths,
            edge_order=edge_order,
        )
        return (
            self._build_interpolator(grad_colatitude),
            self._build_interpolator(grad_longitude),
            self._build_interpolator(grad_depth),
        )

    def _validate_points_in_bounds(self, points: PointSet3) -> None:
        colatitudes = points[:, 0]
        longitudes = points[:, 1]
        depths = points[:, 2]
        if np.any((colatitudes < self.colatitudes[0]) | (colatitudes > self.colatitudes[-1])):
            raise ValueError("colatitude is outside the configured grid")
        if np.any((longitudes < self.longitudes[0]) | (longitudes > self.longitudes[-1])):
            raise ValueError("longitude is outside the configured grid")
        if np.any((depths < self.depths[0]) | (depths > self.depths[-1])):
            raise ValueError("depth is outside the configured grid")
