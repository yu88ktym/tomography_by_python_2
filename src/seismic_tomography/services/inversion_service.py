from __future__ import annotations

from dataclasses import dataclass, field
from math import sqrt
from typing import Protocol, Sequence

from seismic_tomography.domain.models import Picking, Source, TracedRay


class InversionSettings(Protocol):
    inversion_algorithm: str
    solve_velocity: bool
    solve_hypocenters: bool
    phase: str | None


@dataclass(slots=True)
class TravelTimeResidual:
    """観測走時と計算走時の比較結果です."""

    source_id: str
    receiver_id: str
    phase: str
    observed_travel_time: float
    predicted_travel_time: float | None
    residual: float | None


@dataclass(slots=True)
class VelocityUpdate:
    """速度モデル更新のプレースホルダ結果です."""

    parameter: str
    phase: str
    delta_fraction: float
    basis: str


@dataclass(slots=True)
class HypocenterUpdate:
    """震源位置更新のプレースホルダ結果です."""

    source_id: str
    delta_colatitude: float
    delta_longitude: float
    delta_depth: float


@dataclass(slots=True)
class InversionResult:
    """インバージョン処理の結果 DTO です."""

    algorithm: str
    status: str
    observation_count: int
    ray_path_count: int
    solve_velocity: bool
    solve_hypocenters: bool
    residual_rms: float | None = None
    travel_time_residuals: list[TravelTimeResidual] = field(default_factory=list)
    velocity_updates: list[VelocityUpdate] = field(default_factory=list)
    hypocenter_updates: list[HypocenterUpdate] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


class InversionService:
    """観測方程式構築とインバージョン接続の入口です.

    現時点では solver 本体は未実装ですが、pickings と traced rays を突き合わせて
    残差表と更新対象の枠組みを返します。
    """

    def __init__(self, settings: InversionSettings) -> None:
        self.settings = settings

    def run(
        self,
        traced_rays: Sequence[TracedRay],
        pickings: Sequence[Picking],
        sources: Sequence[Source],
        solve_velocity: bool | None = None,
        solve_hypocenters: bool | None = None,
    ) -> InversionResult:
        if not (self.settings.solve_velocity or self.settings.solve_hypocenters):
            return InversionResult(
                algorithm=self.settings.inversion_algorithm,
                status="skipped",
                observation_count=len(pickings),
                ray_path_count=len(traced_rays),
                solve_velocity=self.settings.solve_velocity,
                solve_hypocenters=self.settings.solve_hypocenters,
                notes=["inversion is disabled by settings"],
            )

        predicted_by_key = {
            (traced_ray.source_id, traced_ray.receiver_id, traced_ray.phase): traced_ray.ray_path.travel_time
            for traced_ray in traced_rays
        }
        residuals: list[TravelTimeResidual] = []
        residual_values: list[float] = []
        missing_prediction_count = 0
        for picking in pickings:
            key = (picking.source_id, picking.receiver_id, picking.phase)
            predicted = predicted_by_key.get(key)
            residual = None if predicted is None else float(picking.travel_time - predicted)
            if residual is None:
                missing_prediction_count += 1
            else:
                residual_values.append(residual)
            residuals.append(
                TravelTimeResidual(
                    source_id=picking.source_id,
                    receiver_id=picking.receiver_id,
                    phase=picking.phase,
                    observed_travel_time=picking.travel_time,
                    predicted_travel_time=predicted,
                    residual=residual,
                )
            )

        residual_rms = None
        if residual_values:
            squared_sum = sum(value * value for value in residual_values)
            residual_rms = sqrt(squared_sum / len(residual_values))

        notes = [
            "current inversion result is a structural scaffold; the numerical solver itself is not implemented yet",
            "predicted travel times are taken from RayPath.travel_time",
        ]
        if missing_prediction_count:
            notes.append(f"{missing_prediction_count} pickings did not find a matching traced ray")

        velocity_updates: list[VelocityUpdate] = []
        if self.settings.solve_velocity:
            update_phases = sorted(
                {
                    picking.phase for picking in pickings
                }
                or {
                    traced_ray.phase for traced_ray in traced_rays
                }
                or (
                    {self.settings.phase}
                    if self.settings.phase is not None and str(self.settings.phase).strip()
                    else set()
                )
            )
            for phase in update_phases:
                velocity_updates.append(
                    VelocityUpdate(
                        parameter="global_phase_scale",
                        phase=phase,
                        delta_fraction=0.0,
                        basis="reserved for observation-equation solver output",
                    )
                )

        hypocenter_updates: list[HypocenterUpdate] = []
        if self.settings.solve_hypocenters:
            for source in sources:
                hypocenter_updates.append(
                    HypocenterUpdate(
                        source_id=source.identifier,
                        delta_colatitude=0.0,
                        delta_longitude=0.0,
                        delta_depth=0.0,
                    )
                )

        return InversionResult(
            algorithm=self.settings.inversion_algorithm,
            status="placeholder",
            observation_count=len(pickings),
            ray_path_count=len(traced_rays),
            solve_velocity=self.settings.solve_velocity,
            solve_hypocenters=self.settings.solve_hypocenters,
            residual_rms=residual_rms,
            travel_time_residuals=residuals,
            velocity_updates=velocity_updates,
            hypocenter_updates=hypocenter_updates,
            notes=notes,
        )
