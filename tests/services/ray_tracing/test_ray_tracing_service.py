from types import SimpleNamespace

import numpy as np
import pytest

from seismic_tomography.advanced_settings import RayTracingAdvancedSettings
from seismic_tomography.domain.earth_model.earth_model import EarthModel, FixedDepthDiscontinuity
from seismic_tomography.domain.ray_path import RayPath
from seismic_tomography.domain.ray_tracing.ray_tracing_factory import (
    PseudoBendingAndSnellRayTracingFactory,
    RayTracingFactory,
)
from seismic_tomography.settings import THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE
from seismic_tomography.settings import Settings
from seismic_tomography.services.ray_tracing_service import RayTracingService


def build_settings(
    ray_solver_algorithm: str = "pseudo_bending",
    max_iterations: int = 3,
    phase: str | None = None,
    update_scale_start: float = 1.2,
    update_scale_end: float = 1.0,
    convergence_tolerance: float = 1.0e-1,
    ray_tracing_convergence_mode: str = "observed_residual_delta",
    initial_turning_depth_ratio: float = 0.6,
    max_point_count: int = 198,
    pseudo_bending_epsilon: float = 1.0e-12,
    pseudo_bending_fixed_point_steps: int = 2,
    topology_violation_streak_limit: int = 3,
    min_subdividable_segment_length_km: float = 5.0e-4,
    boundary_source_split_distance_km: float = 5.0e-4,
) -> SimpleNamespace:
    return SimpleNamespace(
        ray_solver_algorithm=ray_solver_algorithm,
        max_iterations=max_iterations,
        phase=phase,
        update_scale_start=update_scale_start,
        update_scale_end=update_scale_end,
        convergence_tolerance=convergence_tolerance,
        ray_tracing_convergence_mode=ray_tracing_convergence_mode,
        initial_turning_depth_ratio=initial_turning_depth_ratio,
        max_point_count=max_point_count,
        ray_tracing_advanced_settings=RayTracingAdvancedSettings(
            pseudo_bending_epsilon=pseudo_bending_epsilon,
            pseudo_bending_fixed_point_steps=pseudo_bending_fixed_point_steps,
            topology_violation_streak_limit=topology_violation_streak_limit,
            min_subdividable_segment_length_km=min_subdividable_segment_length_km,
            boundary_source_split_distance_km=boundary_source_split_distance_km,
        ),
    )


def build_earth_model() -> EarthModel:
    # service テストでは EarthModel の詳細は不要なので、最小の 1 次元モデルで十分です。
    return EarthModel.from_depth_profile(
        depths=[0.0, 100.0],
        p_velocities=[6.0, 8.0],
        s_velocities=[3.5, 4.5],
    )


def test_build_ray_path_set_returns_all_source_receiver_pairs() -> None:
    # 震源と観測点の全組み合わせが後続の tracing 対象になります。
    service = RayTracingService(
        earth_model=build_earth_model(),
        ray_solver=None,
        sources=[],
        receivers=[],
        settings=build_settings(),
    )

    pairs = service.build_ray_path_set(
        source=[np.array([1.0, 2.0, 3.0]), np.array([4.0, 5.0, 6.0])],
        receiver=[np.array([7.0, 8.0, 0.0]), np.array([9.0, 10.0, 0.0])],
    )

    assert len(pairs) == 4
    np.testing.assert_allclose(pairs[0][0], np.array([1.0, 2.0, 3.0]))
    np.testing.assert_allclose(pairs[0][1], np.array([7.0, 8.0, 0.0]))
    np.testing.assert_allclose(pairs[-1][0], np.array([4.0, 5.0, 6.0]))
    np.testing.assert_allclose(pairs[-1][1], np.array([9.0, 10.0, 0.0]))


def test_trace_ray_returns_ray_path_for_supported_algorithm() -> None:
    # 現時点の擬似曲げ法ファクトリは、少なくとも RayPath の契約を満たした結果を返す必要があります。
    service = RayTracingService(
        earth_model=build_earth_model(),
        ray_solver=None,
        sources=[],
        receivers=[],
        settings=build_settings(),
    )

    ray_path = service.trace_ray(
        source=np.array([10.0, 20.0, 300.0]),
        receiver=np.array([11.0, 21.0, 0.0]),
        phase="P",
        observed_travel_time=12.5,
    )

    assert isinstance(ray_path, RayPath)
    np.testing.assert_allclose(ray_path.first_point, np.array([11.0, 21.0, 0.0]))
    np.testing.assert_allclose(ray_path.last_point, np.array([10.0, 20.0, 300.0]))
    assert ray_path.discontinuity_cross_index is None
    assert ray_path.M == 0


def test_trace_ray_rejects_unsupported_algorithm() -> None:
    # サポート外アルゴリズムは早めに弾き、計算経路を曖昧にしません。
    service = RayTracingService(
        earth_model=build_earth_model(),
        ray_solver=None,
        sources=[],
        receivers=[],
        settings=build_settings(ray_solver_algorithm="unsupported"),
    )

    with pytest.raises(ValueError, match="Unsupported ray solver algorithm"):
        service.trace_ray(
            source=np.array([10.0, 20.0, 300.0]),
            receiver=np.array([11.0, 21.0, 0.0]),
            phase="P",
            observed_travel_time=12.5,
        )


def test_create_rays_requires_explicit_phase_when_settings_do_not_define_it() -> None:
    service = RayTracingService(
        earth_model=build_earth_model(),
        ray_solver=None,
        sources=[np.array([10.0, 20.0, 300.0])],
        receivers=[np.array([11.0, 21.0, 0.0])],
        settings=build_settings(phase=None),
    )

    with pytest.raises(ValueError, match="phase must be specified"):
        service.create_rays(observed_travel_time=12.5)


def test_trace_ray_forwards_observed_travel_time_to_solver() -> None:
    class SpyRaySolver(RayTracingFactory):
        def __init__(self, earth_model: EarthModel):
            super().__init__(earth_model=earth_model, max_iterations=1)
            self.last_observed_travel_time: float | None = None

        def create_ray(self, start_point, end_point, phase: str, observed_travel_time: float | None) -> RayPath:
            self.last_observed_travel_time = observed_travel_time
            return RayPath.from_endpoints(source=start_point, receiver=end_point, phase=phase)

    spy_solver = SpyRaySolver(build_earth_model())
    service = RayTracingService(
        earth_model=build_earth_model(),
        ray_solver=spy_solver,
        sources=[],
        receivers=[],
        settings=build_settings(),
    )

    service.trace_ray(
        source=np.array([10.0, 20.0, 300.0]),
        receiver=np.array([11.0, 21.0, 0.0]),
        phase="P",
        observed_travel_time=12.5,
    )

    assert spy_solver.last_observed_travel_time == pytest.approx(12.5)


def test_trace_ray_allows_missing_observed_travel_time_in_theoretical_mode() -> None:
    class SpyRaySolver(RayTracingFactory):
        def __init__(self, earth_model: EarthModel):
            super().__init__(earth_model=earth_model, max_iterations=1)
            self.last_observed_travel_time = "not called"

        def create_ray(self, start_point, end_point, phase: str, observed_travel_time: float | None) -> RayPath:
            self.last_observed_travel_time = observed_travel_time
            return RayPath.from_endpoints(source=start_point, receiver=end_point, phase=phase)

    spy_solver = SpyRaySolver(build_earth_model())
    service = RayTracingService(
        earth_model=build_earth_model(),
        ray_solver=spy_solver,
        sources=[],
        receivers=[],
        settings=build_settings(ray_tracing_convergence_mode=THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE),
    )

    ray_path = service.trace_ray(
        source=np.array([10.0, 20.0, 300.0]),
        receiver=np.array([11.0, 21.0, 0.0]),
        phase="P",
        observed_travel_time=None,
    )

    assert isinstance(ray_path, RayPath)
    assert spy_solver.last_observed_travel_time is None


def test_build_ray_tracer_uses_ray_tracing_constants_from_settings() -> None:
    settings = Settings(
        max_iterations=7,
        update_scale_start=0.8,
        update_scale_end=0.6,
        convergence_tolerance=1.0e-4,
        ray_tracing_convergence_mode=THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE,
        initial_turning_depth_ratio=0.4,
        max_point_count=32,
        ray_tracing_advanced_settings=RayTracingAdvancedSettings(
            pseudo_bending_epsilon=1.0e-10,
            pseudo_bending_fixed_point_steps=5,
            topology_violation_streak_limit=7,
            min_subdividable_segment_length_km=2.5e-4,
        ),
    )
    service = RayTracingService(
        earth_model=build_earth_model(),
        ray_solver=None,
        sources=[],
        receivers=[],
        settings=settings,
    )

    tracer = service._build_ray_tracer()

    assert isinstance(tracer, PseudoBendingAndSnellRayTracingFactory)
    assert tracer.max_iterations == 7
    assert tracer.update_scale_start == pytest.approx(0.8)
    assert tracer.update_scale_end == pytest.approx(0.6)
    assert tracer.convergence_tolerance == pytest.approx(1.0e-4)
    assert tracer.ray_tracing_convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE
    assert tracer.initial_turning_depth_ratio == pytest.approx(0.4)
    assert tracer.max_point_count == 32
    assert tracer.pseudo_bending_epsilon == pytest.approx(1.0e-10)
    assert tracer.pseudo_bending_fixed_point_steps == 5
    assert tracer.topology_violation_streak_limit == 7
    assert tracer.min_subdividable_segment_length_km == pytest.approx(2.5e-4)


def test_trace_ray_uses_step2_candidate_family_for_pseudo_bending_solver() -> None:
    class SpyStep2Tracer(PseudoBendingAndSnellRayTracingFactory):
        def __init__(self, earth_model: EarthModel):
            super().__init__(earth_model=earth_model, max_iterations=1)
            self.seed_paths: list[RayPath] = []

        def create_ray_from_seed(self, initial_ray_path: RayPath, observed_travel_time: float | None = None):
            self.seed_paths.append(initial_ray_path)
            final_ray_path = RayPath(
                phase=initial_ray_path.phase,
                receiver=initial_ray_path.receiver.copy(),
                source=initial_ray_path.source.copy(),
                discontinuity_cross_index=None if initial_ray_path.discontinuity_cross_index is None else initial_ray_path.discontinuity_cross_index.copy(),
                ray_path=initial_ray_path.ray_path.copy(),
                travel_time=float(observed_travel_time) - {2: 0.2, 5: 0.5, 7: 0.8}[initial_ray_path.N],
            )
            return final_ray_path, ()

    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 15.0, 35.0, 120.0],
        p_velocities=[5.3, 5.8, 7.7, 7.7],
        s_velocities=[3.0, 3.4, 4.4, 4.4],
        discontinuities=(
            FixedDepthDiscontinuity(name="conrad", depth=15.0),
            FixedDepthDiscontinuity(name="moho", depth=35.0),
        ),
    )
    spy_solver = SpyStep2Tracer(earth_model)
    service = RayTracingService(
        earth_model=earth_model,
        ray_solver=spy_solver,
        sources=[],
        receivers=[],
        settings=build_settings(),
    )

    ray_path = service.trace_ray(
        source=np.array([12.0, 0.0, 10.0]),
        receiver=np.array([0.0, 0.0, 0.0]),
        phase="P",
        observed_travel_time=12.5,
    )

    assert isinstance(ray_path, RayPath)
    assert len(spy_solver.seed_paths) == 3
    assert [seed.N for seed in spy_solver.seed_paths] == [2, 5, 7]


def test_trace_ray_accepts_pp_phase_and_generates_surface_reflection_family() -> None:
    class SpyStep2Tracer(PseudoBendingAndSnellRayTracingFactory):
        def __init__(self, earth_model: EarthModel):
            super().__init__(earth_model=earth_model, max_iterations=1)
            self.seed_paths: list[RayPath] = []

        def create_ray_from_seed(self, initial_ray_path: RayPath, observed_travel_time: float | None = None):
            self.seed_paths.append(initial_ray_path)
            final_ray_path = RayPath(
                phase=initial_ray_path.phase,
                receiver=initial_ray_path.receiver.copy(),
                source=initial_ray_path.source.copy(),
                discontinuity_cross_index=None if initial_ray_path.discontinuity_cross_index is None else initial_ray_path.discontinuity_cross_index.copy(),
                ray_path=initial_ray_path.ray_path.copy(),
                travel_time=float(observed_travel_time) - {3: 0.4, 6: 0.7, 8: 0.9}[initial_ray_path.N],
            )
            return final_ray_path, ()

    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 15.0, 35.0, 120.0],
        p_velocities=[5.3, 5.8, 7.7, 7.7],
        s_velocities=[3.0, 3.4, 4.4, 4.4],
        discontinuities=(
            FixedDepthDiscontinuity(name="conrad", depth=15.0),
            FixedDepthDiscontinuity(name="moho", depth=35.0),
        ),
    )
    spy_solver = SpyStep2Tracer(earth_model)
    service = RayTracingService(
        earth_model=earth_model,
        ray_solver=spy_solver,
        sources=[],
        receivers=[],
        settings=build_settings(),
    )

    ray_path = service.trace_ray(
        source=np.array([12.0, 0.0, 10.0]),
        receiver=np.array([0.0, 0.0, 0.0]),
        phase="pP",
        observed_travel_time=12.5,
    )

    assert isinstance(ray_path, RayPath)
    assert len(spy_solver.seed_paths) == 3
    assert all(seed.phase == "P" for seed in spy_solver.seed_paths)
    assert [seed.N for seed in spy_solver.seed_paths] == [3, 6, 8]
    assert all(any(np.isclose(seed.ray_path[1:-1, 2], 0.0)) for seed in spy_solver.seed_paths)


def test_trace_ray_uses_boundary_source_split_distance_for_candidate_generation() -> None:
    class SpyStep2Tracer(PseudoBendingAndSnellRayTracingFactory):
        def __init__(self, earth_model: EarthModel):
            super().__init__(earth_model=earth_model, max_iterations=1)
            self.seed_paths: list[RayPath] = []

        def create_ray_from_seed(self, initial_ray_path: RayPath, observed_travel_time: float | None = None):
            self.seed_paths.append(initial_ray_path)
            return initial_ray_path, ()

    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 15.0, 35.0, 120.0],
        p_velocities=[5.3, 5.8, 7.7, 7.7],
        s_velocities=[3.0, 3.4, 4.4, 4.4],
        discontinuities=(
            FixedDepthDiscontinuity(name="conrad", depth=15.0),
            FixedDepthDiscontinuity(name="moho", depth=35.0),
        ),
    )
    spy_solver = SpyStep2Tracer(earth_model)
    service = RayTracingService(
        earth_model=earth_model,
        ray_solver=spy_solver,
        sources=[],
        receivers=[],
        settings=build_settings(boundary_source_split_distance_km=5.0e-4),
    )

    ray_path = service.trace_ray(
        source=np.array([12.0, 0.0, 15.0]),
        receiver=np.array([0.0, 0.0, 0.0]),
        phase="P",
        observed_travel_time=12.5,
    )

    assert isinstance(ray_path, RayPath)
    assert len(spy_solver.seed_paths) == 4
