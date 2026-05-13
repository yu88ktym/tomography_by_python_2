from __future__ import annotations

from typing import Protocol, Sequence

from seismic_tomography.advanced_settings import RayTracingAdvancedSettings
from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.ray_tracing import (
    InitialRayFamilyBuilder,
    InitialRayGenerationRule,
    InitialRayTemplateFactory,
)
from seismic_tomography.domain.ray_tracing.ray_tracing_factory import (
    PseudoBendingAndSnellRayTracingFactory,
    RayTracingFactory,
)
from seismic_tomography.domain.ray_path import RayPath
from seismic_tomography.services.initial_ray_candidate_selection_service import InitialRayCandidateSelectionService


class RayTracingSettings(Protocol):
    ray_solver_algorithm: str
    max_iterations: int
    phase: str | None
    update_scale_start: float
    update_scale_end: float
    convergence_tolerance: float
    ray_tracing_convergence_mode: str
    initial_turning_depth_ratio: float
    max_point_count: int
    ray_tracing_advanced_settings: RayTracingAdvancedSettings


class RayTracingService:
    """
    既にロード済みの EarthModel、震源一覧、観測点一覧を使って波線経路を生成するユースケースです。

    データ取得そのものは port/infra 層の責務とし、このサービスは tracing の実行だけに集中します。
    """

    def __init__(
        self,
        earth_model: EarthModel,
        ray_solver: RayTracingFactory | None,
        sources: Sequence[object],
        receivers: Sequence[object],
        settings: RayTracingSettings,
    ):
        self.earth_model = earth_model
        self.ray_solver = ray_solver
        self.sources = list(sources)
        self.receivers = list(receivers)
        self.settings = settings

    def build_ray_path_set(self, source, receiver) -> list:
        """
        source: 震源の位置情報一覧
        receiver: 観測点の位置情報一覧
        震源-観測点を結ぶペアをその掛け合わせ分作成します。
        """
        ray_path_set = []
        for s in source:
            for r in receiver:
                ray_path_set.append((s, r))
        return ray_path_set

    def trace_ray(self, source, receiver, phase: str, observed_travel_time: float | None = None) -> RayPath:
        """単一の震源と観測点に対して波線を 1 本計算します。"""
        tracer = self._build_ray_tracer()
        resolved_phase_name = self._resolve_phase_name(phase)
        normalized_observed_travel_time = None if observed_travel_time is None else float(observed_travel_time)

        if (
            normalized_observed_travel_time is not None
            and isinstance(tracer, PseudoBendingAndSnellRayTracingFactory)
        ):
            rules = self._build_default_initial_ray_generation_rules(source=source, phase_name=resolved_phase_name)
            templates = InitialRayTemplateFactory(
                self.earth_model,
                boundary_source_split_distance_km=self.settings.ray_tracing_advanced_settings.boundary_source_split_distance_km,
            ).create_templates(
                source_point=source,
                receiver_point=receiver,
                rules=rules,
            )
            candidates = InitialRayFamilyBuilder().build_candidates(
                templates,
                phase=self._propagation_phase_for(resolved_phase_name),
            )
            selection_result = InitialRayCandidateSelectionService(tracer).trace_candidates(
                candidates,
                observed_travel_time=normalized_observed_travel_time,
            )
            return selection_result.selected_candidate.final_ray_path

        return tracer.create_ray(
            source,
            receiver,
            self._propagation_phase_for(resolved_phase_name),
            observed_travel_time=normalized_observed_travel_time,
        )

    def create_rays(
        self,
        observed_travel_time: float | None = None,
        sources=None,
        receivers=None,
        phase: str | None = None,
    ) -> list[RayPath]:
        """
        input:
            sources: 震源の位置情報一覧
            receivers: 観測点の位置情報一覧
        output:
            list[RayPath]: 計算された地震波の全経路のリスト
        
        地震波の経路を計算するためのアルゴリズムを提供するクラスを使用して、
        与えられた地震×観測点の全波線経路を計算した結果を返却します。
        複数の波線決定法が存在することを考え、settingsで指定されたアルゴリズムを使用して計算を行います。
        """

        source_points = self.sources if sources is None else list(sources)
        receiver_points = self.receivers if receivers is None else list(receivers)
        tracing_phase = self._resolve_phase_name(phase)

        ray_path_set = self.build_ray_path_set(source_points, receiver_points)
        return [
            self.trace_ray(source, receiver, tracing_phase, observed_travel_time=observed_travel_time)
            for source, receiver in ray_path_set
        ]

    def _resolve_phase_name(self, phase: str | None) -> str:
        """波線追跡に使う位相を解決します."""
        candidate = self.settings.phase if phase is None else phase
        if candidate is None or not str(candidate).strip():
            raise ValueError("phase must be specified for ray tracing")
        stripped = str(candidate).strip()
        normalized = stripped.upper()
        if normalized in {"P", "S"}:
            return normalized
        if stripped.lower() == "pp":
            return "pP"
        if stripped == "pP":
            return stripped
        if stripped.lower() == "sp" or stripped.lower() == "ps" or stripped.lower() == "ss":
            raise ValueError(f"Unsupported reflected or converted phase for current step2 workflow: {candidate}")
        if normalized not in {"P", "S"}:
            raise ValueError(f"Unsupported phase: {candidate}")
        return normalized

    def _propagation_phase_for(self, phase_name: str) -> str:
        return "P" if phase_name in {"P", "pP"} else "S"

    def _build_default_initial_ray_generation_rules(
        self,
        source,
        phase_name: str,
    ) -> tuple[InitialRayGenerationRule, ...]:
        source_depth = float(source[2])
        surface_reflection = phase_name == "pP"
        candidate_prefix = phase_name
        rules = [
            InitialRayGenerationRule(
                name=f"{candidate_prefix} direct",
                template_kind="direct",
                surface_reflection=surface_reflection,
            )
        ]
        for surface in self.earth_model.discontinuities:
            if float(surface.depth_at(source[:2])) <= source_depth:
                continue
            rules.append(
                InitialRayGenerationRule(
                    name=f"{candidate_prefix} via {surface.name.title()}",
                    template_kind="layer_dive",
                    target_discontinuity_name=surface.name,
                    surface_reflection=surface_reflection,
                )
            )
        return tuple(rules)

    def _build_ray_tracer(self) -> RayTracingFactory:
        """設定に従って tracing アルゴリズムを解決します."""
        if self.ray_solver is not None:
            return self.ray_solver

        if self.settings.ray_solver_algorithm == "pseudo_bending":
            return PseudoBendingAndSnellRayTracingFactory(
                earth_model=self.earth_model,
                max_iterations=self.settings.max_iterations,
                update_scale_start=self.settings.update_scale_start,
                update_scale_end=self.settings.update_scale_end,
                convergence_tolerance=self.settings.convergence_tolerance,
                ray_tracing_convergence_mode=self.settings.ray_tracing_convergence_mode,
                initial_turning_depth_ratio=self.settings.initial_turning_depth_ratio,
                max_point_count=self.settings.max_point_count,
                pseudo_bending_epsilon=self.settings.ray_tracing_advanced_settings.pseudo_bending_epsilon,
                pseudo_bending_fixed_point_steps=self.settings.ray_tracing_advanced_settings.pseudo_bending_fixed_point_steps,
                topology_violation_streak_limit=self.settings.ray_tracing_advanced_settings.topology_violation_streak_limit,
                min_subdividable_segment_length_km=self.settings.ray_tracing_advanced_settings.min_subdividable_segment_length_km,
            )

        raise ValueError(f"Unsupported ray solver algorithm: {self.settings.ray_solver_algorithm}")
