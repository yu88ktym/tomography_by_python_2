from dataclasses import dataclass, field
from typing import TypeAlias

import numpy as np
from numpy.typing import NDArray

from seismic_tomography.domain.earth_model.earth_model import EarthModel

IndexArray: TypeAlias = NDArray[np.int64]


def _segment_travel_times_with_linear_velocity(
    segment_lengths: NDArray[np.float64],
    start_velocities: NDArray[np.float64],
    end_velocities: NDArray[np.float64],
) -> NDArray[np.float64]:
    """各セグメントで速度が線形に変化すると仮定したときの理論走時を返します。"""
    if np.any(start_velocities <= 0.0) or np.any(end_velocities <= 0.0):
        raise ValueError("velocities must be positive to calculate travel time")

    delta_velocities = end_velocities - start_velocities
    segment_times = np.empty_like(segment_lengths, dtype=np.float64)
    constant_mask = np.abs(delta_velocities) <= 1.0e-12
    segment_times[constant_mask] = segment_lengths[constant_mask] / start_velocities[constant_mask]

    varying_mask = ~constant_mask
    if np.any(varying_mask):
        start = start_velocities[varying_mask]
        delta = delta_velocities[varying_mask]
        ratio_minus_one = delta / start
        segment_times[varying_mask] = (
            segment_lengths[varying_mask] * np.log1p(ratio_minus_one) / delta
        )

    return segment_times


def _point_lies_on_discontinuity(
    point: NDArray[np.float64],
    earth_model: EarthModel,
    *,
    tolerance: float = 1.0e-9,
) -> bool:
    for surface in earth_model.discontinuities:
        if abs(float(point[2] - surface.depth_at(point[:2]))) <= tolerance:
            return True
    return False


def _segment_velocity_queries(
    start_points: NDArray[np.float64],
    end_points: NDArray[np.float64],
    earth_model: EarthModel,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    start_queries = start_points.copy()
    end_queries = end_points.copy()

    for segment_index, (start_point, end_point) in enumerate(zip(start_points, end_points, strict=True)):
        segment_vector = end_point - start_point
        segment_length = float(np.linalg.norm(segment_vector))
        if segment_length <= 1.0e-12:
            continue

        unit_vector = segment_vector / segment_length
        offset_distance = min(max(segment_length * 1.0e-6, 1.0e-9), segment_length * 0.25)
        if _point_lies_on_discontinuity(start_point, earth_model):
            start_queries[segment_index] = start_point + unit_vector * offset_distance
        if _point_lies_on_discontinuity(end_point, earth_model):
            end_queries[segment_index] = end_point - unit_vector * offset_distance

    return start_queries, end_queries

def _as_point3(point: NDArray[np.float64] | np.ndarray | list[float] | tuple[float, ...]) -> NDArray[np.float64]:
    # 与えられた点の座標を3次元のNumPy配列に変換します。
    array = np.asarray(point, dtype=np.float64)
    if array.shape != (3,):
        raise ValueError(f"Expected shape (3,), got {array.shape}")
    return array


def _as_path3(path: NDArray[np.float64] | np.ndarray | list[list[float]]) -> NDArray[np.float64]:
    # 与えられた経路の座標を3次元のNumPy配列に変換します。
    array = np.asarray(path, dtype=np.float64)
    if array.ndim != 2 or array.shape[1] != 3:
        raise ValueError(f"Expected shape (N, 3), got {array.shape}")
    return array


def _as_indices(indices: IndexArray | np.ndarray | list[int] | None) -> IndexArray | None:
    # 与えられたインデックスを1次元のNumPy配列に変換します。
    if indices is None:
        return None
    array = np.asarray(indices, dtype=np.int64)
    if array.ndim != 1:
        raise ValueError(f"Expected a 1-D array, got {array.shape}")
    return array


def _normalize_phase(phase: str) -> str:
    # 位相表記を大文字化し、サポート対象かを検証します。
    normalized = str(phase).strip().upper()
    if normalized not in {"P", "S"}:
        raise ValueError(f"Unsupported phase: {phase}")
    return normalized


@dataclass(slots=True)
class RayPath:
    """このクラスは、地震波の経路を表すクラスです。
    震源と観測点の位置、地震波の経路を構成する点の座標、地震波不連続面との交点のインデックス、
    地震波の到達時間などを属性として持ちます。
    
    RayPath が持つ責務は、経路の順序規約、端点、交点インデックス、走時、各軸の意味の明示です
        経路の順序規約:
            ray_pathの最初の点は観測点に対応し、最後の点は震源に対応することを規約とします。
        端点:
            ray_pathの最初の点はreceiver属性と同じ座標を持ち、最後の点はsource属性と同じ座標を持つことを規約とします。
        交点インデックス:
            discontinuity_cross_index属性は、ray_pathを構成する点の座標を格納するray_path属性と
            対応させて、地震波不連続面との交点がどの点に対応するかを示すことを規約とします。
            ただし、観測点および震源は不連続面上の点にはならないため、初期状態では None とします。
        走時:
            travel_time属性は、地震発生から観測点に到達するまでの時間（理論走時）を表すことを規約とします。
        位置を表す変数の意味:
            receiver, source, ray_pathの各点の座標は、余緯度、経度、深さの順で表すことを規約とします。
    """
    
    COLATITUDE_INDEX = 0
    LONGITUDE_INDEX = 1
    DEPTH_INDEX = 2

    phase: str
    receiver: NDArray[np.float64] = field(default_factory=lambda: np.zeros(3, dtype=np.float64))
    source: NDArray[np.float64] = field(default_factory=lambda: np.zeros(3, dtype=np.float64))
    
    # 地震波不連続面との交点のインデックスを格納する属性です。
    # 地震波の経路を構成する点の座標を格納する属性と対応させて、地震波不連続面との交点がどの点に対応するかを示します。
    discontinuity_cross_index: IndexArray | None = None
    
    # 地震波の経路を構成する点の座標を格納する属性です。shapeは(N, 3)で、Nは経路を構成する点の数を表します。
    ray_path: NDArray[np.float64] = field(default_factory=lambda: np.empty((0, 3), dtype=np.float64))
    
    # 地震発生から観測点に到達するまでの時間（理論走時）
    travel_time: float = 0.0

    def __post_init__(self) -> None:
        # 属性の型をチェックし、必要に応じて変換を行います。
        self.phase = _normalize_phase(self.phase)
        self.receiver = _as_point3(self.receiver)
        self.source = _as_point3(self.source)
        self.discontinuity_cross_index = _as_indices(self.discontinuity_cross_index)
        self.ray_path = _as_path3(self.ray_path)
        self._validate_path_order()

    @property
    def N(self) -> int:
        # ray_pathを構成する点の数を返します。
        return int(self.ray_path.shape[0])

    @property
    def M(self) -> int:
        # 地震波不連続面との交点の数を返します。
        if self.discontinuity_cross_index is None:
            return 0
        return int(self.discontinuity_cross_index.shape[0])

    @classmethod
    def from_endpoints(
        cls,
        source: NDArray[np.float64] | np.ndarray | list[float] | tuple[float, ...],
        receiver: NDArray[np.float64] | np.ndarray | list[float] | tuple[float, ...],
        phase: str,
    ) -> "RayPath":
        # 与えられた震源と観測点の位置情報を使用して、RayPathのインスタンスを作成するためのクラスメソッドです。
        source_point = _as_point3(source)
        receiver_point = _as_point3(receiver)
        return cls(
            phase=phase,
            receiver=receiver_point,
            source=source_point,
            ray_path=np.vstack((receiver_point, source_point)),
        )

    def update_path(self, ray_path: NDArray[np.float64] | np.ndarray | list[list[float]]) -> None:
        # 与えられた経路の座標を3次元のNumPy配列に変換し、ray_path属性を更新します。
        self.ray_path = _as_path3(ray_path)
        self._validate_path_order()

    def update_discontinuity_cross_index(
        self,
        discontinuity_cross_index: IndexArray | np.ndarray | list[int] | None,
    ) -> None:
        # 不連続面と未交差の状態を表現できるよう、None も受け入れます。
        self.discontinuity_cross_index = _as_indices(discontinuity_cross_index)

    @classmethod
    def coordinate_labels(cls) -> tuple[str, str, str]:
        # 経度、緯度、深さの順で座標を表すことを示すためのクラスメソッドです。
        return ("colatitude", "longitude", "depth")

    @property
    def first_point(self) -> NDArray[np.float64]:
        # ray_pathの最初の点を返します。これは観測点に対応する点であることが期待されます。
        return self.ray_path[0]

    @property
    def last_point(self) -> NDArray[np.float64]:
        # ray_pathの最後の点を返します。これは震源に対応する点であることが期待されます。
        return self.ray_path[-1]

    def point_at(self, index: int) -> NDArray[np.float64]:
        # ray_pathの指定されたインデックスに対応する点の座標を返します。
        return self.ray_path[index]

    def colatitude_at(self, index: int) -> float:
        # ray_pathの指定されたインデックスに対応する点の緯度を返します。ここでは、緯度は地球の中心からの角度で表されると仮定します。
        return float(self.point_at(index)[self.COLATITUDE_INDEX])

    def longitude_at(self, index: int) -> float:
        # ray_pathの指定されたインデックスに対応する点の経度を返します。ここでは、経度は地球の中心からの角度で表されると仮定します。
        return float(self.point_at(index)[self.LONGITUDE_INDEX])

    def depth_at(self, index: int) -> float:
        # ray_pathの指定されたインデックスに対応する点の深さを返します。ここでは、深さは地球の表面からの距離で表されると仮定します。
        return float(self.point_at(index)[self.DEPTH_INDEX])

    def _validate_path_order(self) -> None:
        # ray_pathの最初の点が観測点に対応し、最後の点が震源に対応することを確認します。
        if self.N == 0:
            return
        if not np.allclose(self.first_point, self.receiver):
            raise ValueError("ray_path must start at receiver")
        if not np.allclose(self.last_point, self.source):
            raise ValueError("ray_path must end at source")
        
    def cal_travel_time(self, earth_model: EarthModel) -> float:
        """
        ray_pathを構成する点の座標を使用して、地震波の走時を計算します。
        各セグメント内で速度が線形に変化すると仮定した理論走時を、端点速度から厳密積分して求めます。
        不連続面上の頂点は、そのまま速度を読むと上下どちらの層か不定になるため、
        セグメント内部へごく小さく入った側の速度で one-sided に評価します。
        """
        if self.N == 0:
            return 0.0

        start_points = self.ray_path[:-1]
        end_points = self.ray_path[1:]
        start_queries, end_queries = _segment_velocity_queries(start_points, end_points, earth_model)
        start_velocities = earth_model.velocities_at(start_queries, phase=self.phase)
        end_velocities = earth_model.velocities_at(end_queries, phase=self.phase)
        segment_lengths = np.linalg.norm(end_points - start_points, axis=1)
        segment_times = _segment_travel_times_with_linear_velocity(
            segment_lengths=segment_lengths,
            start_velocities=start_velocities,
            end_velocities=end_velocities,
        )
        travel_time = np.sum(segment_times)
        self.travel_time = float(travel_time)
        return self.travel_time

if __name__ == "__main__":
    # 試験用のコードをここに記述します。
    
    source = np.array([10.0, 20.0, 300.0])
    receiver = np.array([11.0, 21.0, 0.0])

    ray_path = RayPath.from_endpoints(source=source, receiver=receiver, phase="P") 
    print(f"""{ray_path.first_point=}""")  # [11.0, 21.0, 0.0]
    print(f"""{ray_path.last_point=}""")  # [10.0, 20.0, 300.0]
    print(f"""{ray_path.discontinuity_cross_index=}""")  # None
    print(f"""{ray_path.phase=}""")  # "P"
    print(f"""{ray_path.N=}""")  # 2
    print(f"""{ray_path.M=}""")  # 0
    print(f"""{ray_path.coordinate_labels()=}""")  # ("colatitude", "longitude", "depth")
    print(f"""{ray_path.colatitude_at(0)=}""")  # 11.0
    print(f"""{ray_path.longitude_at(0)=}""")  # 21.0
    print(f"""{ray_path.depth_at(0)=}""")  # 0.0  
    print(f"""{ray_path.point_at(0)=}""")  # [11.0, 21.0, 0.0]
    print(f"""{ray_path.point_at(1)=}""")  # [10.0, 20.0, 300.0]
    print(f"""{ray_path.ray_path=}""")  # [[11.0, 21.0, 0.0], [10.0, 20.0, 300.0]]
    print(f"""{ray_path.receiver=}""")  # [11.0, 21.0, 0.0]
    print(f"""{ray_path.source=}""")  # [10.0, 20.0, 300.0]
    print(f"""{ray_path.travel_time=}""")  # 0.0
