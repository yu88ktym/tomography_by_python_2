"""ray tracing の内部パラメータをまとめる設定モジュールです。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class RayTracingAdvancedSettings:
    """PseudoBendingAndSnellRayTracingFactory の詳細挙動を制御します。

    クラスの責務:
        通常の Settings より solver 内部に近いパラメータ群を保持し、
        JSON/CLI/experiment 間で同じ意味の設定を受け渡します。

    ライフサイクル / 状態:
        インスタンス生成時は既定値で初期化でき、`from_mapping(...)` で
        外部入力を読み込んだ設定へ変換できます。原則として設定値オブジェクトとして
        read-only に扱う前提です。

    注意すべき仕様・制限:
        各値の妥当性検証は最終的に solver 側でも行います。

    Attributes:
        pseudo_bending_epsilon:
            Type: float.
            Default: 1.0e-12.
            Constraints: 0 より大きい微小量を想定します。
            Mutability: 可変です。
        pseudo_bending_fixed_point_steps:
            Type: int.
            Default: 2.
            Constraints: 1 以上を想定します。
            Mutability: 可変です。
        topology_violation_streak_limit:
            Type: int.
            Default: 3.
            Constraints: 1 以上を想定します。
            Mutability: 可変です。
        min_subdividable_segment_length_km:
            Type: float.
            Default: 5.0e-4.
            Constraints: 0 以上の距離です。
            Mutability: 可変です。
        boundary_source_split_distance_km:
            Type: float.
            Default: 5.0e-4.
            Constraints: 0 以上の距離です。
            Mutability: 可変です。
    """

    pseudo_bending_epsilon: float = 1.0e-12
    pseudo_bending_fixed_point_steps: int = 2
    topology_violation_streak_limit: int = 3
    min_subdividable_segment_length_km: float = 5.0e-4
    boundary_source_split_distance_km: float = 5.0e-4

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "RayTracingAdvancedSettings":
        """辞書入力を高度設定オブジェクトへ変換します。

        関数の目的:
            JSON や外部設定から読み込んだ値を既定値込みで正規化します。

        Args:
            values: 設定名から値への Mapping です。未指定項目は既定値を使います。

        Returns:
            RayTracingAdvancedSettings: 正規化済み設定を返します。

        Raises:
            ValueError: 数値変換不能な値が与えられた場合に Python 標準変換から送出されます。
            TypeError: Mapping 互換でない入力を呼び出し側が渡した場合に送出されます。
        """
        defaults = cls()
        return cls(
            pseudo_bending_epsilon=float(
                values.get("pseudo_bending_epsilon", defaults.pseudo_bending_epsilon)
            ),
            pseudo_bending_fixed_point_steps=int(
                values.get(
                    "pseudo_bending_fixed_point_steps",
                    defaults.pseudo_bending_fixed_point_steps,
                )
            ),
            topology_violation_streak_limit=int(
                values.get(
                    "topology_violation_streak_limit",
                    defaults.topology_violation_streak_limit,
                )
            ),
            min_subdividable_segment_length_km=float(
                values.get(
                    "min_subdividable_segment_length_km",
                    defaults.min_subdividable_segment_length_km,
                )
            ),
            boundary_source_split_distance_km=float(
                values.get(
                    "boundary_source_split_distance_km",
                    defaults.boundary_source_split_distance_km,
                )
            ),
        )

    def as_dict(self) -> dict[str, Any]:
        """設定をシリアライズしやすい辞書へ変換します。

        関数の目的:
            ログ出力、experiment info 表示、設定受け渡しに使える平坦な辞書を返します。

        Returns:
            dict[str, Any]: すべての高度設定値を含む辞書を返します。

        Raises:
            Raises はありません。
        """
        return {
            "pseudo_bending_epsilon": self.pseudo_bending_epsilon,
            "pseudo_bending_fixed_point_steps": self.pseudo_bending_fixed_point_steps,
            "topology_violation_streak_limit": self.topology_violation_streak_limit,
            "min_subdividable_segment_length_km": self.min_subdividable_segment_length_km,
            "boundary_source_split_distance_km": self.boundary_source_split_distance_km,
        }
