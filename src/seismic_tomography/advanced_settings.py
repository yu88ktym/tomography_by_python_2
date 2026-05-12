from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class RayTracingAdvancedSettings:
    """波線追跡の内部寄りパラメータをまとめた設定です."""

    pseudo_bending_epsilon: float = 1.0e-12
    pseudo_bending_fixed_point_steps: int = 2
    topology_violation_streak_limit: int = 3

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "RayTracingAdvancedSettings":
        """辞書形式の入力を RayTracingAdvancedSettings へ正規化します."""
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
        )

    def as_dict(self) -> dict[str, Any]:
        """ログや引数受け渡しに使いやすい辞書へ変換します."""
        return {
            "pseudo_bending_epsilon": self.pseudo_bending_epsilon,
            "pseudo_bending_fixed_point_steps": self.pseudo_bending_fixed_point_steps,
            "topology_violation_streak_limit": self.topology_violation_streak_limit,
        }
