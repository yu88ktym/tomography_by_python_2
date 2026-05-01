
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Mapping, TypeAlias

import numpy as np
from numpy.typing import NDArray
from scipy.interpolate import RegularGridInterpolator


Point3: TypeAlias = NDArray[np.float64]
Point2: TypeAlias = NDArray[np.float64]
ScalarField3D: TypeAlias = NDArray[np.float64]
ScalarField2D: TypeAlias = NDArray[np.float64]
PhaseVelocityMapping: TypeAlias = Mapping[str, float]


def _as_point3(point: Point3 | np.ndarray | list[float] | tuple[float, ...]) -> Point3:
    """3 要素の座標入力を float64 の 1 次元配列へ正規化します.

    Args:
        point: [colatitude, longitude, depth] を表す 3 要素の入力です.

    Returns:
        shape が (3,) の NumPy 配列を返します.

    Raises:
        ValueError: 入力が 3 要素座標でない場合に送出します.
    """
    array = np.asarray(point, dtype=np.float64)
    if array.shape != (3,):
        raise ValueError(f"Expected shape (3,), got {array.shape}")
    return array


def _as_point2(point: Point2 | np.ndarray | list[float] | tuple[float, ...]) -> Point2:
    """2 要素の水平座標入力を float64 配列へ正規化します.

    Args:
        point: [colatitude, longitude] を表す 2 要素の入力です.

    Returns:
        shape が (2,) の NumPy 配列を返します.

    Raises:
        ValueError: 入力が 2 要素座標でない場合に送出します.
    """
    array = np.asarray(point, dtype=np.float64)
    if array.shape != (2,):
        raise ValueError(f"Expected shape (2,), got {array.shape}")
    return array


def _as_axis(axis: NDArray[np.float64] | np.ndarray | list[float] | tuple[float, ...], name: str) -> NDArray[np.float64]:
    """補間グリッドに使う 1 次元軸配列を検証して返します.

    Args:
        axis: 単調増加であるべき軸座標列です.
        name: 例外メッセージに含める軸名です.

    Returns:
        float64 の 1 次元 NumPy 配列を返します.

    Raises:
        ValueError: 1 次元でない、要素数が不足する、または単調増加でない場合に送出します.
    """
    array = np.asarray(axis, dtype=np.float64)
    if array.ndim != 1:
        raise ValueError(f"{name} must be 1-D, got {array.shape}")
    if array.size < 2:
        raise ValueError(f"{name} must contain at least two points")
    if not np.all(np.diff(array) > 0.0):
        raise ValueError(f"{name} must be strictly increasing")
    return array


def _as_grid(
    values: ScalarField3D | ScalarField2D | np.ndarray | list,
    expected_shape: tuple[int, ...],
    name: str,
) -> NDArray[np.float64]:
    """速度場や境界面のグリッド値を所定 shape に検証して返します.

    Args:
        values: グリッド上のスカラー値です.
        expected_shape: 期待する配列形状です.
        name: 例外メッセージに含める項目名です.

    Returns:
        expected_shape を持つ float64 の NumPy 配列を返します.

    Raises:
        ValueError: 入力 shape が expected_shape と一致しない場合に送出します.
    """
    array = np.asarray(values, dtype=np.float64)
    if array.shape != expected_shape:
        raise ValueError(f"{name} must have shape {expected_shape}, got {array.shape}")
    return array


def _normalize_phase(phase: str) -> str:
    """波種表記を正規化し、サポート対象かを検証します.

    Args:
        phase: P 波または S 波を表す文字列です.

    Returns:
        大文字化された "P" または "S" を返します.

    Raises:
        ValueError: P, S 以外の波種が指定された場合に送出します.
    """
    normalized = phase.upper()
    if normalized not in {"P", "S"}:
        raise ValueError(f"Unsupported phase: {phase}")
    return normalized


def _as_scalar(value: np.ndarray | NDArray[np.float64] | float) -> float:
    """補間器の戻り値を Python の float に揃えます.

    Args:
        value: スカラーまたはスカラー 1 要素配列です.

    Returns:
        Python の float 値を返します.
    """
    array = np.asarray(value, dtype=np.float64)
    if array.shape == ():
        return float(array)
    return float(array.item())


class VelocityModel(ABC):
    """地震波速度モデルの共通問い合わせインターフェースです.

    実装クラスは、任意の 3 次元点における速度値とその空間勾配を返します.
    """

    @abstractmethod
    def velocity_at(self, point: Point3, phase: str) -> float:
        """指定点における波速を返します.

        Args:
            point: [colatitude, longitude, depth] の 3 次元座標です.
            phase: 波種を表す "P" または "S" です.

        Returns:
            指定点での速度値を返します.
        """
        ...

    @abstractmethod
    def gradient_at(self, point: Point3, phase: str) -> Point3:
        """指定点における波速の空間勾配を返します.

        Args:
            point: [colatitude, longitude, depth] の 3 次元座標です.
            phase: 波種を表す "P" または "S" です.

        Returns:
            [dV/dcolatitude, dV/dlongitude, dV/ddepth] を返します.
        """
        ...


@dataclass(slots=True)
class LayeredVelocityModel(VelocityModel):
    """深さ 1 次元の速度プロファイルを表す速度モデルです.

    水平方向には一様で、速度は深さに対してのみ変化するとみなします.
    """

    depths: NDArray[np.float64]
    p_velocities: NDArray[np.float64]
    s_velocities: NDArray[np.float64]

    def __post_init__(self) -> None:
        """軸と速度配列を検証し、深さ方向勾配を前計算します."""
        self.depths = _as_axis(self.depths, "depths")
        self.p_velocities = _as_axis(self.p_velocities, "p_velocities")
        self.s_velocities = _as_axis(self.s_velocities, "s_velocities")
        if self.p_velocities.shape != self.depths.shape:
            raise ValueError("p_velocities must have the same shape as depths")
        if self.s_velocities.shape != self.depths.shape:
            raise ValueError("s_velocities must have the same shape as depths")
        self._p_gradients = np.gradient(self.p_velocities, self.depths, edge_order=1)
        self._s_gradients = np.gradient(self.s_velocities, self.depths, edge_order=1)

    def velocity_at(self, point: Point3, phase: str) -> float:
        """指定深さでの速度を 1 次元補間して返します.

        Args:
            point: [colatitude, longitude, depth] の座標です。深さ成分のみ利用します.
            phase: 波種を表す "P" または "S" です.

        Returns:
            指定深さで補間した速度値を返します.
        """
        depth = float(_as_point3(point)[2])
        values = self._phase_values(phase)
        return float(np.interp(depth, self.depths, values))

    def gradient_at(self, point: Point3, phase: str) -> Point3:
        """指定深さでの速度勾配を返します.

        Args:
            point: [colatitude, longitude, depth] の座標です。深さ成分のみ利用します.
            phase: 波種を表す "P" または "S" です.

        Returns:
            水平成分が 0、深さ方向のみ非ゼロとなる勾配ベクトルを返します.
        """
        depth = float(_as_point3(point)[2])
        gradients = self._phase_gradients(phase)
        return np.array([0.0, 0.0, float(np.interp(depth, self.depths, gradients))], dtype=np.float64)

    def _phase_values(self, phase: str) -> NDArray[np.float64]:
        """波種に応じて参照する速度プロファイルを返します."""
        return self.p_velocities if _normalize_phase(phase) == "P" else self.s_velocities

    def _phase_gradients(self, phase: str) -> NDArray[np.float64]:
        """波種に応じて参照する深さ方向勾配を返します."""
        return self._p_gradients if _normalize_phase(phase) == "P" else self._s_gradients


@dataclass(slots=True)
class GridVelocityModel(VelocityModel):
    """3 次元グリッド上で定義された速度場を表す速度モデルです.

    緯度方向、経度方向、深さ方向の全てに対して補間と勾配計算を行います.
    """

    colatitudes: NDArray[np.float64]
    longitudes: NDArray[np.float64]
    depths: NDArray[np.float64]
    p_velocities: ScalarField3D
    s_velocities: ScalarField3D

    def __post_init__(self) -> None:
        """軸と速度配列を検証し、速度・勾配の補間器を構築します."""
        self.colatitudes = _as_axis(self.colatitudes, "colatitudes")
        self.longitudes = _as_axis(self.longitudes, "longitudes")
        self.depths = _as_axis(self.depths, "depths")
        expected_shape = (self.colatitudes.size, self.longitudes.size, self.depths.size)
        self.p_velocities = _as_grid(self.p_velocities, expected_shape, "p_velocities")
        self.s_velocities = _as_grid(self.s_velocities, expected_shape, "s_velocities")
        self._velocity_interpolators = {
            "P": self._build_interpolator(self.p_velocities),
            "S": self._build_interpolator(self.s_velocities),
        }
        self._gradient_interpolators = {
            "P": self._build_gradient_interpolators(self.p_velocities),
            "S": self._build_gradient_interpolators(self.s_velocities),
        }

    def velocity_at(self, point: Point3, phase: str) -> float:
        """指定点における 3 次元速度場の補間値を返します.

        Args:
            point: [colatitude, longitude, depth] の 3 次元座標です.
            phase: 波種を表す "P" または "S" です.

        Returns:
            指定点で補間した速度値を返します.

        Raises:
            ValueError: 問い合わせ点がグリッド範囲外の場合に送出します.
        """
        query = _as_point3(point)
        self._validate_point_in_bounds(query)
        interpolator = self._velocity_interpolators[_normalize_phase(phase)]
        return _as_scalar(interpolator(query))

    def gradient_at(self, point: Point3, phase: str) -> Point3:
        """指定点における 3 次元速度勾配を返します.

        Args:
            point: [colatitude, longitude, depth] の 3 次元座標です.
            phase: 波種を表す "P" または "S" です.

        Returns:
            [dV/dcolatitude, dV/dlongitude, dV/ddepth] を返します.

        Raises:
            ValueError: 問い合わせ点がグリッド範囲外の場合に送出します.
        """
        query = _as_point3(point)
        self._validate_point_in_bounds(query)
        gradient = [_as_scalar(interpolator(query)) for interpolator in self._gradient_interpolators[_normalize_phase(phase)]]
        return np.asarray(gradient, dtype=np.float64)

    def _build_interpolator(self, values: ScalarField3D) -> RegularGridInterpolator:
        """与えられた 3 次元配列から線形補間器を生成します."""
        return RegularGridInterpolator(
            (self.colatitudes, self.longitudes, self.depths),
            values,
            bounds_error=True,
        )

    def _build_gradient_interpolators(self, values: ScalarField3D) -> tuple[RegularGridInterpolator, RegularGridInterpolator, RegularGridInterpolator]:
        """速度場の各軸方向微分を補間できる 3 つの補間器を返します."""
        edge_order = 2 if min(self.colatitudes.size, self.longitudes.size, self.depths.size) >= 3 else 1
        gradients = np.gradient(
            values,
            self.colatitudes,
            self.longitudes,
            self.depths,
            edge_order=edge_order,
        )
        grad_colatitude, grad_longitude, grad_depth = gradients
        return (
            self._build_interpolator(grad_colatitude),
            self._build_interpolator(grad_longitude),
            self._build_interpolator(grad_depth),
        )

    def _validate_point_in_bounds(self, point: Point3) -> None:
        """問い合わせ点が補間グリッド内にあるかを検証します.

        Args:
            point: [colatitude, longitude, depth] の 3 次元座標です.

        Raises:
            ValueError: いずれかの軸でグリッド範囲外の場合に送出します.
        """
        colatitude, longitude, depth = point
        if not (self.colatitudes[0] <= colatitude <= self.colatitudes[-1]):
            raise ValueError("colatitude is outside the configured grid")
        if not (self.longitudes[0] <= longitude <= self.longitudes[-1]):
            raise ValueError("longitude is outside the configured grid")
        if not (self.depths[0] <= depth <= self.depths[-1]):
            raise ValueError("depth is outside the configured grid")


class DiscontinuitySurface(ABC):
    """層境界を表す不連続面の共通インターフェースです."""

    name: str

    @abstractmethod
    def depth_at(self, horizontal_point: Point2) -> float:
        """水平位置における不連続面の深さを返します.

        Args:
            horizontal_point: [colatitude, longitude] の水平座標です.

        Returns:
            指定位置での境界深さを返します.
        """
        ...

    @abstractmethod
    def representative_depth(self) -> float:
        """不連続面の代表深さを返します.

        Returns:
            面の並び順決定などに使う代表的な深さを返します.
        """
        ...


@dataclass(slots=True)
class FixedDepthDiscontinuity(DiscontinuitySurface):
    """空間内のどこでも同じ深さを持つ不連続面です."""

    name: str
    depth: float

    def depth_at(self, horizontal_point: Point2) -> float:
        """水平位置に依存せず、固定の境界深さを返します."""
        _as_point2(horizontal_point)
        return float(self.depth)

    def representative_depth(self) -> float:
        """固定境界なので、そのまま設定深さを返します."""
        return float(self.depth)


@dataclass(slots=True)
class GriddedDiscontinuity(DiscontinuitySurface):
    """水平位置に応じて深さが変化するグリッド定義の不連続面です."""

    name: str
    colatitudes: NDArray[np.float64]
    longitudes: NDArray[np.float64]
    depths: ScalarField2D

    def __post_init__(self) -> None:
        """軸と深さ配列を検証し、2 次元補間器を構築します."""
        self.colatitudes = _as_axis(self.colatitudes, "colatitudes")
        self.longitudes = _as_axis(self.longitudes, "longitudes")
        expected_shape = (self.colatitudes.size, self.longitudes.size)
        self.depths = _as_grid(self.depths, expected_shape, "depths")
        self._interpolator = RegularGridInterpolator(
            (self.colatitudes, self.longitudes),
            self.depths,
            bounds_error=True,
        )

    def depth_at(self, horizontal_point: Point2) -> float:
        """指定した水平位置での境界深さを補間して返します.

        Args:
            horizontal_point: [colatitude, longitude] の水平座標です.

        Returns:
            指定位置における境界深さを返します.
        """
        query = _as_point2(horizontal_point)
        return _as_scalar(self._interpolator(query))

    def representative_depth(self) -> float:
        """面全体の平均深さを代表値として返します."""
        return float(np.mean(self.depths))


@dataclass(slots=True)
class LayerVelocityAdjustments:
    """層ごとの波速補正率を管理する値オブジェクトです.

    各層に対して P 波・S 波の倍率補正を定義し、EarthModel から参照されます.
    """

    perturbations_by_layer: Mapping[int, PhaseVelocityMapping | float] = field(default_factory=dict)
    max_fraction: float = 0.10
    _normalized_perturbations: dict[int, dict[str, float]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        """補正定義を波種ごとの正規化済み辞書へ変換します.

        Raises:
            ValueError: 波種が不正、または補正率が許容上限を超える場合に送出します.
        """
        normalized: dict[int, dict[str, float]] = {}
        for layer_index, perturbation in self.perturbations_by_layer.items():
            if isinstance(perturbation, Mapping):
                phase_map = {phase.upper(): float(value) for phase, value in perturbation.items()}
            else:
                phase_map = {"P": float(perturbation), "S": float(perturbation)}
            for phase, value in phase_map.items():
                _normalize_phase(phase)
                if abs(value) > self.max_fraction:
                    raise ValueError(
                        f"Layer perturbation for layer {layer_index} phase {phase} exceeds +/-{self.max_fraction:.0%}"
                    )
            normalized[int(layer_index)] = phase_map
        self._normalized_perturbations = normalized

    def factor_for(self, layer_index: int, phase: str) -> float:
        """指定層・指定波種に対する速度倍率を返します.

        Args:
            layer_index: 補正対象の層番号です.
            phase: 波種を表す "P" または "S" です.

        Returns:
            1.0 + 補正率 の倍率を返します。補正未設定なら 1.0 を返します.
        """
        phase_key = _normalize_phase(phase)
        perturbation = self._normalized_perturbations.get(int(layer_index), {}).get(phase_key, 0.0)
        return 1.0 + float(perturbation)


@dataclass(slots=True)
class EarthModel:
    """
    速度場、不連続面、層別の速度補正を合成して、波線計算が必要とする問い合わせ API を提供します。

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

    def velocity_at(self, point: Point3 | np.ndarray | list[float] | tuple[float, ...], phase: str) -> float:
        """指定点・指定波種の最終的な速度を返します.

        内部速度モデルの補間値に、属する層の補正倍率を掛けた値を返します.

        Args:
            point: [colatitude, longitude, depth] の 3 次元座標です.
            phase: 波種を表す "P" または "S" です.

        Returns:
            補正適用後の速度値を返します.
        """
        query = _as_point3(point)
        base_velocity = self.velocity_model.velocity_at(query, phase)
        # 連続的な速度補間の後で層補正を掛けると、境界ジャンプを明示したまま補正を扱えます。
        return base_velocity * self.layer_adjustments.factor_for(self.layer_index_at(query), phase)

    def gradient_at(self, point: Point3 | np.ndarray | list[float] | tuple[float, ...], phase: str) -> Point3:
        """指定点・指定波種の速度勾配を返します.

        内部速度モデルの勾配に、属する層の補正倍率を掛けた値を返します.

        Args:
            point: [colatitude, longitude, depth] の 3 次元座標です.
            phase: 波種を表す "P" または "S" です.

        Returns:
            補正適用後の速度勾配ベクトルを返します.
        """
        query = _as_point3(point)
        base_gradient = self.velocity_model.gradient_at(query, phase)
        return base_gradient * self.layer_adjustments.factor_for(self.layer_index_at(query), phase)

    def layer_index_at(self, point: Point3 | np.ndarray | list[float] | tuple[float, ...]) -> int:
        """指定点が属する層番号を返します.

        Args:
            point: [colatitude, longitude, depth] の 3 次元座標です.

        Returns:
            その点より浅い位置にある不連続面の枚数を層番号として返します.
        """
        query = _as_point3(point)
        if not self.discontinuities:
            return 0
        horizontal_point = query[:2]
        return int(sum(query[2] >= surface.depth_at(horizontal_point) for surface in self.discontinuities))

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
        return (self.velocity_at(above_point, phase), self.velocity_at(below_point, phase))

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
            return array[:2]
        return _as_point2(array)
