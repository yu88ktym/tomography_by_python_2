from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from seismic_tomography.advanced_settings import RayTracingAdvancedSettings

OBSERVED_RESIDUAL_DELTA_CONVERGENCE = "observed_residual_delta"
THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE = "theoretical_travel_time_delta"


def normalize_ray_tracing_convergence_mode(value: object) -> str:
    normalized = str(value).strip().lower()
    aliases = {
        OBSERVED_RESIDUAL_DELTA_CONVERGENCE: OBSERVED_RESIDUAL_DELTA_CONVERGENCE,
        "observed": OBSERVED_RESIDUAL_DELTA_CONVERGENCE,
        "observed_residual": OBSERVED_RESIDUAL_DELTA_CONVERGENCE,
        THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE: THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE,
        "theoretical": THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE,
        "theoretical_travel_time": THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE,
    }
    if normalized not in aliases:
        raise ValueError(f"Unsupported ray tracing convergence mode: {value}")
    return aliases[normalized]


@dataclass(slots=True)
class Settings:
    """アプリケーション全体で共有する通常設定です."""

    enable_ray_tracing: bool = True
    dumped_ray_tracing_result: bool = True # ファイル名：output/traced_rays{dumped_id}_{yyyymmdd}_{tomography_identifier}.csv.gz
    phase: str | None = None                     # 解析対象の位相。P 波と S 波の両方を解析する場合は None にします。個別に指定する場合は "P" または "S" を指定します。
    solve_hypocenters: bool = False              # 震源再配置を行うかどうか。震源位置を固定する場合は False にします。
    solve_velocity: bool = False                 # 速度インバージョンを行うかどうか。速度構造を固定する場合は False にします。
    ray_solver_algorithm: str = "pseudo_bending" # 波線追跡のアルゴリズム。現状 "pseudo_bending" のみサポートしていますが、将来的に他のアルゴリズムも追加することを想定しています。
    inversion_algorithm: str = "lsqr"            # インバージョンのアルゴリズム。現状 "lsqr" のみサポート
    max_iterations: int = 100                    # 波線追跡とインバージョンの両方で使用する最大反復回数の上限。個別に設定する引数も用意していますが、両方に同じ値を使いたい場合はこの引数だけ指定すれば良いようにしています。
    update_scale_start: float = 1.2              # 波線追跡の更新量のスケーリングの初期値。大きいほど最初は大胆に更新しますが、収束しないリスクも高まります。
    update_scale_end: float = 1.0                # 波線追跡の更新量のスケーリングの最終値。収束に近づくほど更新量を減らすことで、安定した収束を促します。
    convergence_tolerance: float = 0.5e-2        # 波線追跡の収束判定閾値。単位は秒で、連続 2 反復の「走時 RMS 更新量」がこの値以下なら収束とみなします。
    ray_tracing_convergence_mode: str = OBSERVED_RESIDUAL_DELTA_CONVERGENCE
    initial_turning_depth_ratio: float = 0.6     # 波線追跡の初期値の設定に使用するパラメータ。震源と観測点を結ぶ線分上の点のうち、震源からの距離がこの比率になる点を初期の屈曲点として使用します。
    max_point_count: int = 512                   # 波線追跡で使用する点の最大数。点の数が多いほど複雑な経路を表現できますが、計算コストも高くなります。
    ray_tracing_advanced_settings: RayTracingAdvancedSettings = field(default_factory=RayTracingAdvancedSettings)

    def __post_init__(self) -> None:
        self.ray_tracing_convergence_mode = normalize_ray_tracing_convergence_mode(
            self.ray_tracing_convergence_mode,
        )

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "Settings":
        """辞書形式の設定入力を Settings へ正規化します."""
        defaults = cls()
        phase_value = values.get("phase", values.get("P_or_S"))
        advanced_values = values.get("ray_tracing_advanced_settings")
        ray_tracing_advanced_settings = RayTracingAdvancedSettings.from_mapping(
            advanced_values if isinstance(advanced_values, Mapping) else values
        )
        return cls(
            enable_ray_tracing=bool(values.get("enable_ray_tracing", defaults.enable_ray_tracing)),
            phase=None if phase_value is None or str(phase_value).strip() == "" else str(phase_value),
            solve_hypocenters=bool(values.get("solve_hypocenters", defaults.solve_hypocenters)),
            solve_velocity=bool(values.get("solve_velocity", defaults.solve_velocity)),
            ray_solver_algorithm=str(values.get("ray_solver_algorithm", defaults.ray_solver_algorithm)),
            inversion_algorithm=str(values.get("inversion_algorithm", defaults.inversion_algorithm)),
            max_iterations=int(values.get("max_iterations", defaults.max_iterations)),
            update_scale_start=float(values.get("update_scale_start", defaults.update_scale_start)),
            update_scale_end=float(values.get("update_scale_end", defaults.update_scale_end)),
            convergence_tolerance=float(values.get("convergence_tolerance", defaults.convergence_tolerance)),
            ray_tracing_convergence_mode=normalize_ray_tracing_convergence_mode(
                values.get("ray_tracing_convergence_mode", defaults.ray_tracing_convergence_mode)
            ),
            initial_turning_depth_ratio=float(
                values.get("initial_turning_depth_ratio", defaults.initial_turning_depth_ratio)
            ),
            max_point_count=int(values.get("max_point_count", defaults.max_point_count)),
            ray_tracing_advanced_settings=ray_tracing_advanced_settings,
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
            "update_scale_start": self.update_scale_start,
            "update_scale_end": self.update_scale_end,
            "convergence_tolerance": self.convergence_tolerance,
            "ray_tracing_convergence_mode": self.ray_tracing_convergence_mode,
            "initial_turning_depth_ratio": self.initial_turning_depth_ratio,
            "max_point_count": self.max_point_count,
            "ray_tracing_advanced_settings": self.ray_tracing_advanced_settings.as_dict(),
        }

    @property
    def P_or_S(self) -> str | None:
        """旧名との互換用プロパティです."""
        return self.phase
