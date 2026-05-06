
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from seismic_tomography.domain.earth_model._shared import Point2, Point3, PointSet3, ScalarField2D, ScalarField3D, as_point2, as_point3, as_points3
from seismic_tomography.domain.earth_model.discontinuities import DiscontinuitySurface, FixedDepthDiscontinuity, GriddedDiscontinuity
from seismic_tomography.domain.earth_model.layer_adjustments import LayerVelocityAdjustments
from seismic_tomography.domain.earth_model.velocity_models import GridVelocityModel, LayeredVelocityModel, VelocityModel


@dataclass(slots=True)
class EarthModel:
    """
    速度場、不連続面、層別の速度補正を合成して、波線計算が必要とする問い合わせ API を提供します。
    共通関数を通して常に呼び出し元が期待する速度値と勾配を提供できるように、
    1d/3d速度構造、複数不連続境界、層ごとの初期速度偏差を掛け合わせた構築を入力していても問題ないように、モデルを合成します。
    
    - 速度補完について
    不連続境界そのものは滑らかな補間対象にせず、境界の上下で別レイヤとして扱います。
    これにより、グリッド上では連続的に見える入力でも、境界を跨ぐ速度ジャンプを明示的に表現できます。
    """

    velocity_model: VelocityModel
    discontinuities: tuple[DiscontinuitySurface, ...] = ()
    layer_adjustments: LayerVelocityAdjustments = field(default_factory=LayerVelocityAdjustments)
    _surface_by_name: dict[str, DiscontinuitySurface] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        """不連続面を深さ順に整列し、名前参照用の辞書を構築します.

        Raises:
            ValueError: 不連続面の名前が重複している場合に送出します.
        """
        self.discontinuities = tuple(sorted(self.discontinuities, key=lambda surface: surface.representative_depth()))
        names = [surface.name for surface in self.discontinuities]
        if len(names) != len(set(names)):
            raise ValueError("Discontinuity names must be unique")
        self._surface_by_name = {surface.name: surface for surface in self.discontinuities}

    @classmethod
    def from_depth_profile(
        cls,
        depths: NDArray[np.float64] | np.ndarray | list[float],
        p_velocities: NDArray[np.float64] | np.ndarray | list[float],
        s_velocities: NDArray[np.float64] | np.ndarray | list[float],
        discontinuities: list[DiscontinuitySurface] | tuple[DiscontinuitySurface, ...] = (),
        layer_adjustments: LayerVelocityAdjustments | None = None,
    ) -> "EarthModel":
        """深さプロファイルから EarthModel を構築します.

        Args:
            depths: 深さ軸です.
            p_velocities: 各深さに対応する P 波速度です.
            s_velocities: 各深さに対応する S 波速度です.
            discontinuities: モデルに含める不連続面群です.
            layer_adjustments: 層ごとの補正定義です.

        Returns:
            1 次元速度モデルを内部に持つ EarthModel を返します.
        """
        return cls(
            velocity_model=LayeredVelocityModel(
                depths=np.asarray(depths, dtype=np.float64),
                p_velocities=np.asarray(p_velocities, dtype=np.float64),
                s_velocities=np.asarray(s_velocities, dtype=np.float64),
            ),
            discontinuities=tuple(discontinuities),
            layer_adjustments=layer_adjustments or LayerVelocityAdjustments(),
        )

    @classmethod
    def from_velocity_grid(
        cls,
        colatitudes: NDArray[np.float64] | np.ndarray | list[float],
        longitudes: NDArray[np.float64] | np.ndarray | list[float],
        depths: NDArray[np.float64] | np.ndarray | list[float],
        p_velocities: ScalarField3D | np.ndarray | list[list[list[float]]],
        s_velocities: ScalarField3D | np.ndarray | list[list[list[float]]],
        discontinuities: list[DiscontinuitySurface] | tuple[DiscontinuitySurface, ...] = (),
        layer_adjustments: LayerVelocityAdjustments | None = None,
    ) -> "EarthModel":
        """3 次元速度グリッドから EarthModel を構築します.

        Args:
            colatitudes: 緯度方向の軸です.
            longitudes: 経度方向の軸です.
            depths: 深さ方向の軸です.
            p_velocities: P 波速度の 3 次元グリッドです.
            s_velocities: S 波速度の 3 次元グリッドです.
            discontinuities: モデルに含める不連続面群です.
            layer_adjustments: 層ごとの補正定義です.

        Returns:
            3 次元速度モデルを内部に持つ EarthModel を返します.
        """
        return cls(
            velocity_model=GridVelocityModel(
                colatitudes=np.asarray(colatitudes, dtype=np.float64),
                longitudes=np.asarray(longitudes, dtype=np.float64),
                depths=np.asarray(depths, dtype=np.float64),
                p_velocities=np.asarray(p_velocities, dtype=np.float64),
                s_velocities=np.asarray(s_velocities, dtype=np.float64),
            ),
            discontinuities=tuple(discontinuities),
            layer_adjustments=layer_adjustments or LayerVelocityAdjustments(),
        )

    def velocity_at(
        self,
        point: Point3 | PointSet3 | np.ndarray | list[float] | list[list[float]] | tuple[float, ...],
        phase: str,
    ) -> float | NDArray[np.float64]:
        """
        指定点または点群における最終的な速度を返します.
        単一点が入力された場合はスカラー値を、複数点が入力された場合は点ごとの速度をまとめたNDArrayを返します.
        """
        array = np.asarray(point, dtype=np.float64)
        if array.shape == (3,):
            return float(self.velocities_at(array[np.newaxis, :], phase)[0])
        return self.velocities_at(array, phase)

    def velocities_at(self, points: PointSet3 | np.ndarray | list[list[float]], phase: str) -> NDArray[np.float64]:
        """
        複数点における最終的な速度をまとめて返します.
        入力点の数と同じ長さの 1 次元配列を返します.
        """
        queries = as_points3(points)
        base_velocities = self.velocity_model.velocities_at(queries, phase)
        factors = self.layer_adjustments.factors_for(self.layer_indices_at(queries), phase)
        return base_velocities * factors

    def gradient_at(
        self,
        point: Point3 | PointSet3 | np.ndarray | list[float] | list[list[float]] | tuple[float, ...],
        phase: str,
    ) -> Point3 | NDArray[np.float64]:
        """
        指定点または点群における速度勾配を返します.
        単一点が入力された場合はスカラー値を、複数点が入力された場合は点ごとの速度をまとめたNDArrayを返します.
        """
        array = np.asarray(point, dtype=np.float64)
        if array.shape == (3,):
            return self.gradients_at(array[np.newaxis, :], phase)[0]
        return self.gradients_at(array, phase)

    def gradients_at(self, points: PointSet3 | np.ndarray | list[list[float]], phase: str) -> NDArray[np.float64]:
        """
        複数点における速度勾配をまとめて返します.
        入力点の数と同じ長さの 1 次元配列を返します.
        """
        queries = as_points3(points)
        base_gradients = self.velocity_model.gradients_at(queries, phase)
        factors = self.layer_adjustments.factors_for(self.layer_indices_at(queries), phase)
        return base_gradients * factors[:, np.newaxis]

    def layer_index_at(
        self,
        point: Point3 | PointSet3 | np.ndarray | list[float] | list[list[float]] | tuple[float, ...],
    ) -> int | NDArray[np.int64]:
        """
        指定点または点群が属する層番号を返します.
        単一点が入力された場合はスカラー値を、複数点が入力された場合は点ごとの層番号をまとめたNDArrayを返します.
        """
        array = np.asarray(point, dtype=np.float64)
        if array.shape == (3,):
            return int(self.layer_indices_at(array[np.newaxis, :])[0])
        return self.layer_indices_at(array)

    def layer_indices_at(self, points: PointSet3 | np.ndarray | list[list[float]]) -> NDArray[np.int64]:
        """
        複数点が属する層番号をまとめて返します.
        入力点の数と同じ長さの 1 次元配列を返します.
        """
        queries = as_points3(points)
        if not self.discontinuities:
            return np.zeros(queries.shape[0], dtype=np.int64)
        horizontal_points = queries[:, :2]
        discontinuity_depths = np.vstack([surface.depths_at(horizontal_points) for surface in self.discontinuities])
        return np.asarray(
            np.sum(queries[:, 2][np.newaxis, :] >= discontinuity_depths, axis=0, dtype=np.int64),
            dtype=np.int64,
        )

    def discontinuity_depth(self, name: str, point: Point3 | Point2 | np.ndarray | list[float] | tuple[float, ...]) -> float:
        """名前で指定した不連続面の深さを返します.

        Args:
            name: 不連続面の識別名です.
            point: [colatitude, longitude] または [colatitude, longitude, depth] の入力です.

        Returns:
            指定位置における不連続面の深さを返します.

        Raises:
            KeyError: name に対応する不連続面が存在しない場合に送出します.
        """
        surface = self._surface_by_name.get(name)
        if surface is None:
            raise KeyError(f"Unknown discontinuity: {name}")
        horizontal_point = self._horizontal_coordinates(point)
        return surface.depth_at(horizontal_point)

    def discontinuity_depths_at(
        self,
        point: Point3 | Point2 | np.ndarray | list[float] | tuple[float, ...],
    ) -> dict[str, float]:
        """指定位置における全不連続面の深さを名前付きで返します.

        Args:
            point: [colatitude, longitude] または [colatitude, longitude, depth] の入力です.

        Returns:
            キーが不連続面名、値がその深さである辞書を返します.
        """
        horizontal_point = self._horizontal_coordinates(point)
        return {surface.name: surface.depth_at(horizontal_point) for surface in self.discontinuities}

    def velocity_across_discontinuity(
        self,
        name: str,
        point: Point3 | Point2 | np.ndarray | list[float] | tuple[float, ...],
        phase: str,
        epsilon: float = 1.0e-3,
    ) -> tuple[float, float]:
        """不連続面の直上・直下の速度を返します.

        Args:
            name: 不連続面の識別名です.
            point: 境界深さを評価する水平位置を含む入力です.
            phase: 波種を表す "P" または "S" です.
            epsilon: 境界の上下を評価するための微小深さオフセットです.

        Returns:
            (直上の速度, 直下の速度) のタプルを返します.
        """
        horizontal_point = self._horizontal_coordinates(point)
        boundary_depth = self.discontinuity_depth(name, horizontal_point)
        above_point = np.array([horizontal_point[0], horizontal_point[1], boundary_depth - epsilon], dtype=np.float64)
        below_point = np.array([horizontal_point[0], horizontal_point[1], boundary_depth + epsilon], dtype=np.float64)
        return (
            float(self.velocities_at(above_point[np.newaxis, :], phase)[0]),
            float(self.velocities_at(below_point[np.newaxis, :], phase)[0]),
        )

    def velocity_above_discontinuity(
        self,
        name: str,
        point: Point3 | Point2 | np.ndarray | list[float] | tuple[float, ...],
        phase: str,
        epsilon: float = 1.0e-3,
    ) -> float:
        """不連続面の直上側の速度だけを返します."""
        return self.velocity_across_discontinuity(name, point, phase, epsilon)[0]

    def velocity_below_discontinuity(
        self,
        name: str,
        point: Point3 | Point2 | np.ndarray | list[float] | tuple[float, ...],
        phase: str,
        epsilon: float = 1.0e-3,
    ) -> float:
        """不連続面の直下側の速度だけを返します."""
        return self.velocity_across_discontinuity(name, point, phase, epsilon)[1]

    def _horizontal_coordinates(
        self,
        point: Point3 | Point2 | np.ndarray | list[float] | tuple[float, ...],
    ) -> Point2:
        """2 次元または 3 次元入力から水平 2 成分だけを取り出します.

        Args:
            point: [colatitude, longitude] または [colatitude, longitude, depth] の入力です.

        Returns:
            [colatitude, longitude] の 2 要素配列を返します.

        Raises:
            ValueError: 2 要素でも 3 要素でもない入力が与えられた場合に送出します.
        """
        array = np.asarray(point, dtype=np.float64)
        if array.shape == (3,):
            return as_point3(array)[:2]
        return as_point2(array)
