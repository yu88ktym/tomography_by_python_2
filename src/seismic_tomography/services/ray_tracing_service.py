"""ray tracing use case をまとめる application service です。"""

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
    """RayTracingService が依存する設定の最小契約です。"""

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
    """EarthModel と観測入力から波線を生成する use case です。

    クラスの責務:
        source / receiver / phase / observed travel time を受け取り、適切な solver と
        初期波線生成戦略を選んで最終 RayPath を返します。

    ライフサイクル / 状態:
        生成時に EarthModel、solver 依存、端点一覧、設定を保持します。
        実行中に永続状態は持たず、各 trace ごとに必要な solver と候補 family を解決します。

    注意すべき仕様・制限:
        - `observed_travel_time` があり、solver が `PseudoBendingAndSnellRayTracingFactory` の場合だけ
          step2 の candidate family tracing を使います。
        - `pP` は direct call でのみ受け付け、current workflow では `pS` / `sP` / `sS` を未対応とします。
    """

    def __init__(
        self,
        earth_model: EarthModel,
        ray_solver: RayTracingFactory | None,
        sources: Sequence[object],
        receivers: Sequence[object],
        settings: RayTracingSettings,
    ):
        """service の依存関係と入力一覧を受け取ります。

        Args:
            earth_model: 速度場と不連続面を提供する EarthModel です。
            ray_solver: 明示指定する solver です。None の場合は settings から組み立てます。
            sources: 既知の震源位置一覧です。
            receivers: 既知の観測点位置一覧です。
            settings: ray tracing 実行設定です。
        """
        self.earth_model = earth_model
        self.ray_solver = ray_solver
        self.sources = list(sources)
        self.receivers = list(receivers)
        self.settings = settings

    def build_ray_path_set(self, source, receiver) -> list:
        """source と receiver の全組み合わせを作ります。

        関数の目的:
            一括 tracing 用に、震源群と観測点群の直積ペア列を作成します。

        Args:
            source: 震源位置一覧です。
            receiver: 観測点位置一覧です。

        Returns:
            list: `(source, receiver)` タプルの一覧を返します。

        Raises:
            Raises はありません。
        """
        ray_path_set = []
        for s in source:
            for r in receiver:
                ray_path_set.append((s, r))
        return ray_path_set

    def trace_ray(self, source, receiver, phase: str, observed_travel_time: float | None = None) -> RayPath:
        """単一ペアに対して最終 RayPath を 1 本計算します。

        関数の目的:
            入力位相を解決し、必要なら初期波線候補群を生成して、最終採用波線を返します。

        Args:
            source: 震源座標です。
            receiver: 観測点座標です。
            phase: `P` / `S` / `pP` を想定する位相名です。
            observed_travel_time: 観測走時です。None の場合は solver の通常 tracing を使います。

        Returns:
            RayPath: solver または候補選択結果から得た最終波線を返します。

        Raises:
            ValueError: phase が未指定・未対応、または solver 構築に失敗した場合に送出します。
        """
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
        """複数端点ペアに対して波線を一括生成します。

        関数の目的:
            source 群と receiver 群の全組み合わせに `trace_ray(...)` を適用します。

        Args:
            observed_travel_time: 全ペア共通で使う観測走時です。通常 workflow では None を想定します。
            sources: 明示指定する震源一覧です。None の場合は service 保持値を使います。
            receivers: 明示指定する観測点一覧です。None の場合は service 保持値を使います。
            phase: 明示指定する位相です。None の場合は settings.phase を使います。

        Returns:
            list[RayPath]: 全ペアに対する RayPath 一覧を返します。

        Raises:
            ValueError: 位相が最終的に解決できない、または未対応位相の場合に送出します。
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
        """service が扱う位相名を解決します。

        関数の目的:
            settings.phase と引数 phase のどちらを使うか決め、current workflow で
            許容する位相名だけを通します。

        Args:
            phase: 呼び出し側が明示指定した位相名です。None の場合は settings.phase を使います。

        Returns:
            str: `P`、`S`、または `pP` を返します。

        Raises:
            ValueError: 位相が未指定、または current workflow 未対応位相の場合に送出します。
        """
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
        """位相名から propagation に使う基本波種を返します。

        関数の目的:
            `pP` のような複合名から、RayPath が内部で持つ `P` / `S` を解決します。

        Args:
            phase_name: service 層で解決済みの位相名です。

        Returns:
            str: `P` または `S` を返します。

        Raises:
            Raises はありません。
        """
        return "P" if phase_name in {"P", "pP"} else "S"

    def _build_default_initial_ray_generation_rules(
        self,
        source,
        phase_name: str,
    ) -> tuple[InitialRayGenerationRule, ...]:
        """step2 の既定候補 family 生成ルールを組み立てます。

        関数の目的:
            震源深さより深い各不連続面に対して、direct と layer-dive 候補群を生成します。

        Args:
            source: 震源座標です。
            phase_name: 解決済み位相名です。

        Returns:
            tuple[InitialRayGenerationRule, ...]: 既定候補ルール列を返します。

        Raises:
            ValueError: InitialRayGenerationRule の条件を満たさない入力があれば送出されます。
        """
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
        """settings に従って tracer を解決します。

        関数の目的:
            明示 solver があればそれを使い、なければ current setting から
            `PseudoBendingAndSnellRayTracingFactory` を組み立てます。

        Returns:
            RayTracingFactory: tracing に使う solver を返します。

        Raises:
            ValueError: 未対応アルゴリズム名が指定された場合に送出します。
        """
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
