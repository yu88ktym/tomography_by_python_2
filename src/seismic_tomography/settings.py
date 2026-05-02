from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


@dataclass(slots=True)
class Settings:
    """アプリケーション全体で共有する実行設定です."""

    enable_ray_tracing: bool = True
    phase: str | None = None
    solve_hypocenters: bool = False
    solve_velocity: bool = False
    ray_solver_algorithm: str = "pseudo_bending"
    inversion_algorithm: str = "lsqr"
    max_iterations: int = 100

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "Settings":
        """辞書形式の設定入力を Settings へ正規化します."""
        phase_value = values.get("phase", values.get("P_or_S"))
        return cls(
            enable_ray_tracing=bool(values.get("enable_ray_tracing", True)),
            phase=None if phase_value is None or str(phase_value).strip() == "" else str(phase_value),
            solve_hypocenters=bool(values.get("solve_hypocenters", False)),
            solve_velocity=bool(values.get("solve_velocity", False)),
            ray_solver_algorithm=str(values.get("ray_solver_algorithm", "pseudo_bending")),
            inversion_algorithm=str(values.get("inversion_algorithm", "lsqr")),
            max_iterations=int(values.get("max_iterations", 100)),
        )

    def as_dict(self) -> dict[str, Any]:
        """ログや引数受け渡しに使いやすい辞書へ変換します."""
        return {
            "enable_ray_tracing": self.enable_ray_tracing,
            "phase": self.phase,
            "solve_hypocenters": self.solve_hypocenters,
            "solve_velocity": self.solve_velocity,
            "ray_solver_algorithm": self.ray_solver_algorithm,
            "inversion_algorithm": self.inversion_algorithm,
            "max_iterations": self.max_iterations,
        }

    @property
    def P_or_S(self) -> str | None:
        """旧名との互換用プロパティです."""
        return self.phase
