########################################
#
# 単一震源・単一観測点のドメイン層実験コード
# このコードは、単一の震源と単一の観測点を使用して、各クラスや関数の挙動を確認するための実験用プログラムです。
# ・地震波の走時を計算し、観測された走時との残差を求める簡単なドメイン層実験を行います。
# ・地震モデル、観測データ、波線の構築方法を示し、各クラスや関数の基本的な動作を確認します。
#
# 外部モジュール：
# - numpy: 数値計算ライブラリ。配列操作や数値計算に使用します。内部実装は C 言語で書かれており、fortran同様に高速な数値計算が可能です。
# 主要な内部モジュール：
# - seismic_tomography.domain.earth_model.earth_model: 地震モデル関連のクラスを提供します。
# - seismic_tomography.domain.models: 震源、観測点、ピッキングデータ、トレースされた波線のクラスを提供します。
# - seismic_tomography.domain.ray_tracing.ray_path: 波線の経路を表すクラスを提供します。
########################################

from __future__ import annotations # 型ヒントの前方参照を有効にするために使用しています。（Python 3.10 以降では不要ですが、互換性のために残しています。）

from typing import TypeAlias # Python 3.10 以降で導入された TypeAlias を使用して、型エイリアスを定義します。

import numpy as np
from numpy.typing import NDArray # NumPy の配列の型ヒントを提供するために、NDArray をインポートします。

from seismic_tomography.domain.earth_model.earth_model import (
    EarthModel,
    FixedDepthDiscontinuity,
    LayerVelocityAdjustments,
)
from seismic_tomography.domain.models import Picking, Receiver, Source, TracedRay
from seismic_tomography.domain.ray_path import RayPath


Point3: TypeAlias = NDArray[np.float64]


def build_demo_earth_model() -> EarthModel:
    """
    単一震源・単一観測点の確認に十分な簡易 EarthModel を返します。
    ※このプログラム内のシミュレーション用関数であり、本体プログラムには影響しません。
    """
    return EarthModel.from_depth_profile(
        # 関数処理内容：深さ方向の速度構造を定義する EarthModel を構築します。
        # ここでは、3 層のモデルを作成し、モホ面（moho）を 35 km の深さに設定しています。
        # 各層の深さ、P 波速度、S 波速度を指定し、モホ面の上下で P 波速度が 5% 増加するように調整しています。
        depths=[0.0, 35.0, 80.0],
        p_velocities=[6.0, 6.4, 7.2],
        s_velocities=[3.4, 3.7, 4.2],
        discontinuities=[FixedDepthDiscontinuity(name="moho", depth=35.0)], # クラスのリストとして記入します。
        layer_adjustments=LayerVelocityAdjustments({1: {"P": 0.05}}), # モデル各層に対する初期速度偏差を指定します。
    )


def build_demo_observation() -> tuple[Source, Receiver, Picking]:
    """
    単一震源・単一観測点・単一 pick を返します。
    ※このプログラム内のシミュレーション用関数であり、本体プログラムには影響しません。
    """
    source = Source(
        # 関数処理内容：単一の震源を定義します。
        # 震源は、識別子と位置（緯度、経度、深さ）を持ちます。
        identifier="source-001",
        location=np.array([30.0, 140.0, 80.0], dtype=np.float64), # 複数震源の場合、N×3 の配列で指定します。
    )
    receiver = Receiver(
        # 関数処理内容：単一の観測点を定義します。
        # 観測点は、識別子と位置（緯度、経度、深さ）を持ちます。
        # ここでは、震源の真上に位置する観測点を設定しています。
        identifier="receiver-001",
        location=np.array([30.0, 140.0, 0.0], dtype=np.float64), # 複数観測点の場合、M×3 の配列で指定します。
    )
    picking = Picking(
        # 関数処理内容：単一のピッキングデータを定義します。
        # ピッキングは、震源と観測点の識別子、観測された走時、および位相を持ちます。
        # ここでは、観測された走時を 12 秒と仮定していますが、これは実際のモデルに基づいて適切に調整する必要があります。
        source_id=source.identifier, # 震源の識別子を指定します。
        receiver_id=receiver.identifier, # 観測点の識別子を指定します。
        travel_time=12.0, # 観測された走時を指定します。
        phase="P", # 観測された位相を指定します。
    )
    return source, receiver, picking


def interpolate_point_at_depth(receiver: Point3, source: Point3, target_depth: float) -> Point3:
    """
    receiver と source を結ぶ直線上で、指定深さにある点を返すテスト
    汎用性はないですが、単純なケースでの動作確認用です。
    ※このプログラム内のシミュレーション用関数であり、本体プログラムには影響しません。
    """
    receiver_depth = float(receiver[2])
    source_depth = float(source[2])
    if np.isclose(receiver_depth, source_depth):
        # np.isclose: 浮動小数点の近似比較をboolで返す。精度＝絶対誤差 1e-09、相対誤差 1e-09 
        raise ValueError("receiver and source must have different depths")

    ratio = (target_depth - receiver_depth) / (source_depth - receiver_depth)
    if not 0.0 < ratio < 1.0:
        raise ValueError("target_depth must lie between receiver and source depths")

    return np.asarray(receiver + ratio * (source - receiver), dtype=np.float64)

def build_demo_ray_path(source: Source, receiver: Receiver, picking: Picking, earth_model: EarthModel) -> RayPath:
    """
    不連続面交点を 1 点だけ含む単純な RayPath を返します。
    ※このプログラム内のシミュレーション用関数であり、本体プログラムには影響しません。
    """
    ray_path = RayPath.from_endpoints(
        source=source.location,
        receiver=receiver.location,
        phase=picking.phase,
    )
    moho_depth = earth_model.discontinuity_depth("moho", receiver.location)
    moho_cross_point = interpolate_point_at_depth(receiver.location, source.location, moho_depth)
    ray_path.update_path(np.vstack((receiver.location, moho_cross_point, source.location)))
    ray_path.update_discontinuity_cross_index([1])
    return ray_path


def approximate_travel_time(ray_path: RayPath, earth_model: EarthModel) -> float:
    """
    各セグメントの中点速度で割る単純な走時近似を返します。
    ※このプログラム内のシミュレーション用関数であり、本体プログラムには影響しません。
    """
    segment_points = ray_path.ray_path
    segment_lengths = np.linalg.norm(segment_points[1:] - segment_points[:-1], axis=1)
    segment_midpoints = 0.5 * (segment_points[1:] + segment_points[:-1])
    segment_velocities = np.asarray(
        [earth_model.velocity_at(midpoint, ray_path.phase) for midpoint in segment_midpoints],
        dtype=np.float64,
    )
    return float(np.sum(segment_lengths / segment_velocities))


def format_point(point: Point3) -> str:
    """
    座標を表示用文字列へ整形します。
    ※このプログラム内のシミュレーション用関数であり、本体プログラムには影響しません。
    """
    return np.array2string(point, precision=3, suppress_small=True)


def summarize_segments(ray_path: RayPath, earth_model: EarthModel) -> list[str]:
    """
    各区間の長さ・速度・層番号を表示用文字列として返します。
    ※このプログラム内のシミュレーション用関数であり、本体プログラムには影響しません。
    """
    summary_lines: list[str] = []
    for index, (start, end) in enumerate(zip(ray_path.ray_path[:-1], ray_path.ray_path[1:], strict=True)):
        midpoint = 0.5 * (start + end)
        segment_length = float(np.linalg.norm(end - start))
        velocity = earth_model.velocity_at(midpoint, ray_path.phase)
        layer_index = earth_model.layer_index_at(midpoint)
        summary_lines.append(
            "  - segment "
            f"{index}: start={format_point(start)}, end={format_point(end)}, "
            f"midpoint_depth={midpoint[2]:.3f}, layer={layer_index}, velocity={velocity:.3f}, "
            f"length={segment_length:.3f}"
        )
    return summary_lines


def main() -> None:
    """単一震源・単一観測点のドメイン層実験の実行関数です。
    EarthModel、Source、Receiver、Picking、RayPath を構築し、走時を近似計算して観測された走時との残差を求めます。
    ※このプログラム内のシミュレーション用関数であり、本体プログラムには影響しません。
    """
    earth_model = build_demo_earth_model()
    source, receiver, picking = build_demo_observation()
    ray_path = build_demo_ray_path(source, receiver, picking, earth_model)
    ray_path.travel_time = approximate_travel_time(ray_path, earth_model)
    traced_ray = TracedRay(
        source_id=source.identifier,
        receiver_id=receiver.identifier,
        ray_path=ray_path,
    )

    moho_depth = earth_model.discontinuity_depth("moho", receiver.location)
    velocity_above, velocity_below = earth_model.velocity_across_discontinuity("moho", receiver.location, traced_ray.phase)
    residual = picking.travel_time - traced_ray.ray_path.travel_time

    print("=== Domain layer experiment: single source / single receiver ===")
    print(f"source: id={source.identifier}, location={format_point(source.location)}")
    print(f"receiver: id={receiver.identifier}, location={format_point(receiver.location)}")
    print(f"observed picking: phase={picking.phase}, travel_time={picking.travel_time:.3f}")
    print(f"discontinuity depth (moho): {moho_depth:.3f}")
    print(f"velocity above moho: {velocity_above:.3f}")
    print(f"velocity below moho: {velocity_below:.3f}")
    print(f"ray_path points: {ray_path.N}")
    print(f"ray_path discontinuity indices: {ray_path.discontinuity_cross_index}")
    print("segments:")
    for line in summarize_segments(ray_path, earth_model):
        print(line)
    print(f"calculated travel_time: {traced_ray.ray_path.travel_time:.3f}")
    print(f"observed - calculated residual: {residual:.3f}")


if __name__ == "__main__": # このファイルが直接実行された時にのみ main() を呼び出します。
    main()
