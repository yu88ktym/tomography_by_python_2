from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.interpolate import RegularGridInterpolator

from seismic_tomography.domain.earth_model._shared import Point2, PointSet2, ScalarField2D, as_axis, as_grid, as_point2, as_points2


class DiscontinuitySurface(ABC):
    """層境界を表す不連続面の共通インターフェースです."""

    name: str

    def depth_at(self, horizontal_point: Point2 | np.ndarray | list[float] | tuple[float, ...]) -> float:
        query = as_point2(horizontal_point)
        return float(self.depths_at(query[np.newaxis, :])[0])

    @abstractmethod
    def depths_at(self, horizontal_points: PointSet2 | np.ndarray | list[list[float]]) -> NDArray[np.float64]:
        """複数の水平位置における不連続面深さを返します."""
        ...

    @abstractmethod
    def representative_depth(self) -> float:
        """
        面の並び順決定などに使う代表深さを返します.
        例えば、深さが一定の面ならその深さを返し、
        グリッド定義の面なら全体の平均深さを返すなどの実装が考えられます。
        """
        ...


@dataclass(slots=True)
class FixedDepthDiscontinuity(DiscontinuitySurface):
    """空間内のどこでも同じ深さを持つ不連続面です."""

    name: str
    depth: float

    def depths_at(self, horizontal_points: PointSet2 | np.ndarray | list[list[float]]) -> NDArray[np.float64]:
        queries = as_points2(horizontal_points)
        return np.full(queries.shape[0], float(self.depth), dtype=np.float64)

    def representative_depth(self) -> float:
        return float(self.depth)


@dataclass(slots=True)
class GriddedDiscontinuity(DiscontinuitySurface):
    """水平位置に応じて深さが変化するグリッド定義の不連続面です."""

    name: str
    colatitudes: NDArray[np.float64]
    longitudes: NDArray[np.float64]
    depths: ScalarField2D

    def __post_init__(self) -> None:
        self.colatitudes = as_axis(self.colatitudes, "colatitudes")
        self.longitudes = as_axis(self.longitudes, "longitudes")
        expected_shape = (self.colatitudes.size, self.longitudes.size)
        self.depths = as_grid(self.depths, expected_shape, "depths")
        self._interpolator = RegularGridInterpolator(
            (self.colatitudes, self.longitudes),
            self.depths,
            bounds_error=True,
        )

    def depths_at(self, horizontal_points: PointSet2 | np.ndarray | list[list[float]]) -> NDArray[np.float64]:
        queries = as_points2(horizontal_points)
        return np.asarray(self._interpolator(queries), dtype=np.float64).reshape(-1)

    def representative_depth(self) -> float:
        return float(np.mean(self.depths))
