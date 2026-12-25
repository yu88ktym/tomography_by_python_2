"""RayPath と走時計算補助関数を定義するモジュールです。

地震波線を receiver -> source の順で保持し、EarthModel 上での理論走時を
一貫した規約で評価する責務を持ちます。
"""

from dataclasses import dataclass, field
from typing import TypeAlias

import numpy as np
from numpy.typing import NDArray

from seismic_tomography.domain.earth_model.earth_model import EarthModel

IndexArray: TypeAlias = NDArray[np.int64]
"""Type: NDArray[np.int64].

Default: 代入時に明示指定されます。
Constraints: 1 次元の int64 配列として不連続面交点 index を保持します。
Mutability: 型エイリアス定義のため実行時に変更しません。
"""


def _segment_travel_times_with_linear_velocity(
    segment_lengths: NDArray[np.float64],
    start_velocities: NDArray[np.float64],
    end_velocities: NDArray[np.float64],
) -> NDArray[np.float64]:
    """各セグメントの理論走時を線形速度勾配仮定で評価します。

    関数の目的:
        セグメント両端の速度から、各区間で速度が線形に変化すると仮定した
        厳密積分の走時を求めます。

    Args:
        segment_lengths: shape が (N,) の区間長配列です。0 以上の有限値を想定します。
        start_velocities: shape が (N,) の区間始点速度です。各要素は 0 より大きい必要があります。
        end_velocities: shape が (N,) の区間終点速度です。各要素は 0 より大きい必要があります。

    Returns:
        NDArray[np.float64]: shape が (N,) の区間走時配列を返します。

    Raises:
        ValueError: 始点速度または終点速度に 0 以下の値が含まれる場合に送出します。
    """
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
    """点が不連続面上にあるかを判定します。

    関数の目的:
        走時計算時に one-sided 速度評価が必要な境界点かどうかを判定します。

    Args:
        point: shape が (3,) の空間点です。
        earth_model: 判定対象の不連続面群を持つ EarthModel です。
        tolerance: 深さ差を同一点とみなす許容誤差です。0 以上を想定します。

    Returns:
        bool: いずれかの不連続面深さと許容誤差以内なら True、それ以外は False を返します。

    Raises:
        Raises はありません。
    """
    for surface in earth_model.discontinuities:
        if abs(float(point[2] - surface.depth_at(point[:2]))) <= tolerance:
            return True
    return False


def _segment_velocity_queries(
    start_points: NDArray[np.float64],
    end_points: NDArray[np.float64],
    earth_model: EarthModel,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """区間両端の速度問い合わせ点を one-sided 評価向けに補正します。

    関数の目的:
        区間端点が不連続面上にある場合、境界ちょうどの速度ではなく区間内部側へ
        微小に入った点で速度を評価できるように問い合わせ点を作ります。

    Args:
        start_points: shape が (N, 3) の区間始点群です。
        end_points: shape が (N, 3) の区間終点群です。
        earth_model: 不連続面情報を持つ EarthModel です。

    Returns:
        tuple[NDArray[np.float64], NDArray[np.float64]]:
            補正後の始点問い合わせ配列と終点問い合わせ配列を返します。

    Raises:
        Raises はありません。
    """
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
    """単一点入力を shape (3,) の float64 配列へ正規化します。

    関数の目的:
        RayPath の端点や問い合わせ点として扱う座標を共通形式へ正規化します。

    Args:
        point: 3 要素の座標列です。余緯度・経度・深さの順を想定します。

    Returns:
        NDArray[np.float64]: shape が (3,) の float64 配列を返します。

    Raises:
        ValueError: 入力 shape が (3,) でない場合に送出します。
    """
    array = np.asarray(point, dtype=np.float64)
    if array.shape != (3,):
        raise ValueError(f"Expected shape (3,), got {array.shape}")
    return array


def _as_path3(path: NDArray[np.float64] | np.ndarray | list[list[float]]) -> NDArray[np.float64]:
    """経路点列を shape (N, 3) の float64 配列へ正規化します。

    関数の目的:
        RayPath.ray_path に格納する点列を共通 shape へ正規化します。

    Args:
        path: 3 成分座標を N 個並べた経路点列です。

    Returns:
        NDArray[np.float64]: shape が (N, 3) の float64 配列を返します。

    Raises:
        ValueError: 入力が 2 次元でない場合、または各点が 3 成分でない場合に送出します。
    """
    array = np.asarray(path, dtype=np.float64)
    if array.ndim != 2 or array.shape[1] != 3:
        raise ValueError(f"Expected shape (N, 3), got {array.shape}")
    return array


def _as_indices(indices: IndexArray | np.ndarray | list[int] | None) -> IndexArray | None:
    """交点 index 列を 1 次元 int64 配列へ正規化します。

    関数の目的:
        不連続面交点 index を RayPath が扱う共通形式へ揃えます。

    Args:
        indices: 1 次元整数列または None です。None は未交差状態を表します。

    Returns:
        IndexArray | None: shape が (N,) の int64 配列、または None を返します。

    Raises:
        ValueError: None 以外の入力が 1 次元でない場合に送出します。
    """
    if indices is None:
        return None
    array = np.asarray(indices, dtype=np.int64)
    if array.ndim != 1:
        raise ValueError(f"Expected a 1-D array, got {array.shape}")
    return array


def _normalize_phase(phase: str) -> str:
    """位相名を正規化し、RayPath が扱える値だけを受け入れます。

    関数の目的:
        RayPath が保持する propagation phase を `P` または `S` に限定します。

    Args:
        phase: 位相名です。前後空白を含んでも構いません。

    Returns:
        str: 大文字化された `P` または `S` を返します。

    Raises:
        ValueError: `P` と `S` 以外の位相が与えられた場合に送出します。
    """
    normalized = str(phase).strip().upper()
    if normalized not in {"P", "S"}:
        raise ValueError(f"Unsupported phase: {phase}")
    return normalized


@dataclass(slots=True)
class RayPath:
    """receiver から source へ向かう 1 本の波線を保持します。

    クラスの責務:
        地震学でいう 1 本の理論波線について、端点、経路点列、不連続面交点、
        位相、理論走時を一貫した規約で保持し、EarthModel を用いた走時計算を提供します。

    ライフサイクル / 状態:
        インスタンス化時に phase・端点・経路点列・交点 index を正規化し、
        `ray_path[0] == receiver`、`ray_path[-1] == source` の規約を満たす状態へ整えます。
        その後は `update_path(...)` と `update_discontinuity_cross_index(...)` で状態更新できます。
        `travel_time` は初期値 0.0 で始まり、`cal_travel_time(...)` 呼び出し後に最新の理論走時を保持します。

    注意すべき仕様・制限:
        - 座標順は常に `(colatitude, longitude, depth)` です。
        - propagation phase は `P` または `S` に限定します。
        - 経路順序は常に receiver -> source です。
        - 不連続面上の頂点を含む場合、走時計算は区間内部側の one-sided 速度で評価します。

    Attributes:
        phase:
            Type: str.
            Default: 明示指定必須です。
            Constraints: `P` または `S` に正規化されます。
            Mutability: `__post_init__` で正規化後も更新可能です。
        receiver:
            Type: NDArray[np.float64].
            Default: ゼロベクトルです。
            Constraints: shape は (3,) で、ray_path の先頭点と一致する必要があります。
            Mutability: 可変です。
        source:
            Type: NDArray[np.float64].
            Default: ゼロベクトルです。
            Constraints: shape は (3,) で、ray_path の末尾点と一致する必要があります。
            Mutability: 可変です。
        discontinuity_cross_index:
            Type: IndexArray | None.
            Default: None です。
            Constraints: None は未交差、配列時は 1 次元 int64 index 列です。
            Mutability: 可変です。
        ray_path:
            Type: NDArray[np.float64].
            Default: shape が (0, 3) の空配列です。
            Constraints: shape は (N, 3) で、端点規約を満たす必要があります。
            Mutability: 可変です。
        travel_time:
            Type: float.
            Default: 0.0 秒です。
            Constraints: 正常系では 0 以上の有限値を想定します。
            Mutability: `cal_travel_time(...)` で更新されます。
    """
    
    COLATITUDE_INDEX = 0
    LONGITUDE_INDEX = 1
    DEPTH_INDEX = 2

    phase: str
    receiver: NDArray[np.float64] = field(default_factory=lambda: np.zeros(3, dtype=np.float64))
    source: NDArray[np.float64] = field(default_factory=lambda: np.zeros(3, dtype=np.float64))
    discontinuity_cross_index: IndexArray | None = None
    ray_path: NDArray[np.float64] = field(default_factory=lambda: np.empty((0, 3), dtype=np.float64))
    travel_time: float = 0.0

    def __post_init__(self) -> None:
        """インスタンス生成直後に入力を正規化し、端点順序規約を検証します。

        関数の目的:
            dataclass フィールドを RayPath の内部規約へ揃え、不正な初期状態を防ぎます。

        Args:
            Args はありません。

        Returns:
            None: インスタンス自身を更新します。

        Raises:
            ValueError: phase、端点 shape、交点 index shape、ray_path shape、
                または端点順序規約が不正な場合に送出します。
        """
        self.phase = _normalize_phase(self.phase)
        self.receiver = _as_point3(self.receiver)
        self.source = _as_point3(self.source)
        self.discontinuity_cross_index = _as_indices(self.discontinuity_cross_index)
        self.ray_path = _as_path3(self.ray_path)
        self._validate_path_order()

    @property
    def N(self) -> int:
        """経路点数を返します。

        関数の目的:
            `ray_path` を構成する頂点数を簡潔に参照できるようにします。

        Returns:
            int: `ray_path.shape[0]` を返します。
        """
        return int(self.ray_path.shape[0])

    @property
    def M(self) -> int:
        """不連続面交点数を返します。

        関数の目的:
            交点 index 列が未設定かどうかを意識せず、交点数を参照できるようにします。

        Returns:
            int: `discontinuity_cross_index` が None のとき 0、それ以外は要素数を返します。
        """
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
        """端点 2 点だけから最小 RayPath を構築します。

        関数の目的:
            seed path や最小ケース検証用の 2 点波線を簡潔に生成します。

        Args:
            source: 3 要素の震源座標です。
            receiver: 3 要素の観測点座標です。
            phase: `P` または `S` の位相です。

        Returns:
            RayPath: receiver と source だけを並べた 2 点経路を返します。

        Raises:
            ValueError: source または receiver の shape が (3,) でない場合、
                あるいは phase が `P` / `S` 以外の場合に送出します。
        """
        source_point = _as_point3(source)
        receiver_point = _as_point3(receiver)
        return cls(
            phase=phase,
            receiver=receiver_point,
            source=source_point,
            ray_path=np.vstack((receiver_point, source_point)),
        )

    def update_path(self, ray_path: NDArray[np.float64] | np.ndarray | list[list[float]]) -> None:
        """経路点列を差し替えます。

        関数の目的:
            反復計算や seed 再構築で、波線点列そのものを更新します。

        Args:
            ray_path: shape が (N, 3) の新しい経路点列です。

        Returns:
            None: インスタンスの `ray_path` を更新します。

        Raises:
            ValueError: 経路 shape が不正、または receiver -> source 規約を破る場合に送出します。
        """
        self.ray_path = _as_path3(ray_path)
        self._validate_path_order()

    def update_discontinuity_cross_index(
        self,
        discontinuity_cross_index: IndexArray | np.ndarray | list[int] | None,
    ) -> None:
        """不連続面交点 index を更新します。

        関数の目的:
            境界交点の再検出結果を RayPath へ反映します。

        Args:
            discontinuity_cross_index: 1 次元 int64 列、または未交差を表す None です。

        Returns:
            None: インスタンスの `discontinuity_cross_index` を更新します。

        Raises:
            ValueError: None 以外の入力が 1 次元配列へ正規化できない場合に送出します。
        """
        self.discontinuity_cross_index = _as_indices(discontinuity_cross_index)

    @classmethod
    def coordinate_labels(cls) -> tuple[str, str, str]:
        """座標軸ラベルを返します。

        関数の目的:
            viewer や report が RayPath の軸規約を共通ラベルで参照できるようにします。

        Returns:
            tuple[str, str, str]: `("colatitude", "longitude", "depth")` を返します。
        """
        return ("colatitude", "longitude", "depth")

    @property
    def first_point(self) -> NDArray[np.float64]:
        """経路先頭点を返します。

        Returns:
            NDArray[np.float64]: receiver に対応する先頭点を返します。
        """
        return self.ray_path[0]

    @property
    def last_point(self) -> NDArray[np.float64]:
        """経路末尾点を返します。

        Returns:
            NDArray[np.float64]: source に対応する末尾点を返します。
        """
        return self.ray_path[-1]

    def point_at(self, index: int) -> NDArray[np.float64]:
        """指定 index の経路点を返します。

        関数の目的:
            可視化やテストから特定頂点を参照しやすくします。

        Args:
            index: Python 配列規約に従う頂点 index です。

        Returns:
            NDArray[np.float64]: 指定頂点の 3 要素座標を返します。

        Raises:
            IndexError: index が範囲外の場合に NumPy から送出されます。
        """
        return self.ray_path[index]

    def colatitude_at(self, index: int) -> float:
        """指定頂点の余緯度を返します。

        Args:
            index: 参照する頂点 index です。

        Returns:
            float: 指定頂点の余緯度成分を返します。

        Raises:
            IndexError: index が範囲外の場合に NumPy から送出されます。
        """
        return float(self.point_at(index)[self.COLATITUDE_INDEX])

    def longitude_at(self, index: int) -> float:
        """指定頂点の経度を返します。

        Args:
            index: 参照する頂点 index です。

        Returns:
            float: 指定頂点の経度成分を返します。

        Raises:
            IndexError: index が範囲外の場合に NumPy から送出されます。
        """
        return float(self.point_at(index)[self.LONGITUDE_INDEX])

    def depth_at(self, index: int) -> float:
        """指定頂点の深さを返します。

        Args:
            index: 参照する頂点 index です。

        Returns:
            float: 指定頂点の深さ成分を返します。

        Raises:
            IndexError: index が範囲外の場合に NumPy から送出されます。
        """
        return float(self.point_at(index)[self.DEPTH_INDEX])

    def _validate_path_order(self) -> None:
        """経路点列が receiver -> source 規約を守るか検証します。

        関数の目的:
            波線を読む全コードが同じ順序規約に依存できるようにします。

        Returns:
            None: 規約を満たす場合は何も返しません。

        Raises:
            ValueError: 先頭点が receiver と一致しない、または末尾点が source と一致しない場合に送出します。
        """
        if self.N == 0:
            return
        if not np.allclose(self.first_point, self.receiver):
            raise ValueError("ray_path must start at receiver")
        if not np.allclose(self.last_point, self.source):
            raise ValueError("ray_path must end at source")

    def cal_travel_time(self, earth_model: EarthModel) -> float:
        """EarthModel 上で現在の波線の理論走時を計算します。

        関数の目的:
            経路を構成する各セグメントについて、端点速度から線形速度変化を仮定した
            厳密積分走時を合算し、RayPath に理論走時を保持させます。

        Args:
            earth_model: 速度場と不連続面を提供する EarthModel です。

        Returns:
            float: 現在の `ray_path` に対応する理論走時を秒単位で返します。
                `self.N == 0` の場合は 0.0 を返します。

        Raises:
            ValueError: 区間端点速度が 0 以下になるなど、走時計算が成立しない場合に送出します。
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
