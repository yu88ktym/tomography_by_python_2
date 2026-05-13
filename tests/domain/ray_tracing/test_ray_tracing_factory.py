import numpy as np
import pytest

from seismic_tomography.domain.earth_model.earth_model import EarthModel, FixedDepthDiscontinuity
from seismic_tomography.domain.ray_path import RayPath
from seismic_tomography.domain.ray_tracing import InitialRayFamilyBuilder, InitialRayGenerationRule, InitialRayTemplateFactory
from seismic_tomography.domain.ray_tracing.ray_tracing_factory import PseudoBendingAndSnellRayTracingFactory
from seismic_tomography.settings import THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE


def _scalar_pseudo_bending_step(
    factory: PseudoBendingAndSnellRayTracingFactory,
    path: np.ndarray,
    phase: str,
    movable_mask: np.ndarray,
) -> np.ndarray:
    result = path.copy()
    path_velocities = factory.earth_model.velocities_at(path, phase)

    for local_index, global_index in enumerate(range(1, path.shape[0] - 1)):
        if not movable_mask[local_index]:
            continue

        previous_point = path[global_index - 1]
        current_point = path[global_index]
        next_point = path[global_index + 1]
        midpoint = 0.5 * (previous_point + next_point)
        chord = next_point - previous_point
        chord_length = float(np.linalg.norm(chord))
        if chord_length <= factory.pseudo_bending_epsilon:
            continue

        tangent = chord / chord_length
        midpoint_gradient = factory.earth_model.gradient_at(midpoint, phase)
        normal_gradient = midpoint_gradient - np.dot(midpoint_gradient, tangent) * tangent
        normal_gradient_norm = float(np.linalg.norm(normal_gradient))
        if normal_gradient_norm <= factory.pseudo_bending_epsilon:
            continue

        normal_direction = normal_gradient / normal_gradient_norm
        midpoint_velocity = float(factory.earth_model.velocity_at(midpoint, phase))
        normal_gradient_component = float(np.dot(midpoint_gradient, normal_direction))
        trial_velocity = max(float(path_velocities[global_index]), factory.pseudo_bending_epsilon)
        radius = 0.0

        for _ in range(factory.pseudo_bending_fixed_point_steps):
            c_value = float(path_velocities[global_index - 1] + path_velocities[global_index + 1]) / (2.0 * trial_velocity)
            denominator = 4.0 * c_value * normal_gradient_component
            if abs(denominator) <= factory.pseudo_bending_epsilon or abs(c_value) <= factory.pseudo_bending_epsilon:
                radius = 0.0
                break
            linear_term = -((c_value * midpoint_velocity) + 1.0) / denominator
            radicand = linear_term**2 + chord_length**2 / (2.0 * c_value * midpoint_velocity)
            radius = linear_term + np.sqrt(max(radicand, 0.0))
            trial_velocity = max(midpoint_velocity + normal_gradient_component * radius, factory.pseudo_bending_epsilon)

        result[global_index] = midpoint + normal_direction * radius
        if radius == 0.0:
            result[global_index] = current_point

    return result


def test_pseudo_bending_matches_scalar_formula_without_python_point_loop_in_solver() -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0, 300.0],
        p_velocities=[6.0, 7.0, 8.0, 9.0],
        s_velocities=[3.5, 4.0, 4.5, 5.0],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=1,
        update_scale_start=1.0,
        update_scale_end=1.0,
    )
    ray_path = RayPath(
        phase="P",
        receiver=np.array([10.0, 20.0, 0.0]),
        source=np.array([12.0, 20.8, 240.0]),
        discontinuity_cross_index=np.array([2], dtype=np.int64),
        ray_path=np.array(
            [
                [10.0, 20.0, 0.0],
                [10.5, 20.2, 60.0],
                [11.0, 20.4, 120.0],
                [11.5, 20.6, 180.0],
                [12.0, 20.8, 240.0],
            ],
            dtype=np.float64,
        ),
    )

    movable_mask = factory._movable_point_mask(ray_path)
    expected = _scalar_pseudo_bending_step(factory, ray_path.ray_path, ray_path.phase, movable_mask)

    factory._pseudo_bending(ray_path)

    np.testing.assert_allclose(ray_path.ray_path, expected)
    np.testing.assert_allclose(ray_path.ray_path[2], np.array([11.0, 20.4, 120.0]))
    assert not np.allclose(ray_path.ray_path[1], np.array([10.5, 20.2, 60.0]))


def test_pseudo_bending_converges_immediately_when_no_interior_points_exist() -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0],
        p_velocities=[6.0, 8.0],
        s_velocities=[3.5, 4.5],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(earth_model=earth_model, max_iterations=1)
    ray_path = RayPath.from_endpoints(
        source=np.array([12.0, 20.8, 240.0]),
        receiver=np.array([10.0, 20.0, 0.0]),
        phase="P",
    )

    factory._pseudo_bending(ray_path)

    assert factory.convergence is True


def test_pseudo_bending_update_scale_changes_with_iteration_index() -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 7.0, 8.0],
        s_velocities=[3.5, 4.0, 4.5],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=5,
        update_scale_start=1.4,
        update_scale_end=0.6,
    )

    assert factory._update_scale_for(0) == pytest.approx(1.4)
    assert factory._update_scale_for(2) == pytest.approx(1.0)
    assert factory._update_scale_for(4) == pytest.approx(0.6)


def test_pseudo_bending_applies_update_scale_to_internal_move() -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0, 300.0],
        p_velocities=[6.0, 7.0, 8.0, 9.0],
        s_velocities=[3.5, 4.0, 4.5, 5.0],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=3,
        update_scale_start=0.5,
        update_scale_end=0.5,
    )
    ray_path = RayPath(
        phase="P",
        receiver=np.array([10.0, 20.0, 0.0]),
        source=np.array([12.0, 20.8, 240.0]),
        discontinuity_cross_index=np.array([2], dtype=np.int64),
        ray_path=np.array(
            [
                [10.0, 20.0, 0.0],
                [10.5, 20.2, 60.0],
                [11.0, 20.4, 120.0],
                [11.5, 20.6, 180.0],
                [12.0, 20.8, 240.0],
            ],
            dtype=np.float64,
        ),
    )

    movable_mask = factory._movable_point_mask(ray_path)
    proposed = _scalar_pseudo_bending_step(factory, ray_path.ray_path, ray_path.phase, movable_mask)
    expected = ray_path.ray_path.copy()
    expected[1:-1][movable_mask] = ray_path.ray_path[1:-1][movable_mask] + 0.5 * (
        proposed[1:-1][movable_mask] - ray_path.ray_path[1:-1][movable_mask]
    )

    factory._pseudo_bending(ray_path, iteration_index=0)

    np.testing.assert_allclose(ray_path.ray_path, expected)
    assert factory.last_update_scale == pytest.approx(0.5)


def test_add_middle_points_inserts_midpoints_and_updates_discontinuity_indices() -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 7.0, 8.0],
        s_velocities=[3.5, 4.0, 4.5],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(earth_model=earth_model, max_iterations=3)
    ray_path = RayPath(
        phase="P",
        receiver=np.array([10.0, 20.0, 0.0]),
        source=np.array([12.0, 21.0, 240.0]),
        discontinuity_cross_index=np.array([2], dtype=np.int64),
        ray_path=np.array(
            [
                [10.0, 20.0, 0.0],
                [10.0, 20.0, 280.0],
                [12.0, 21.0, 280.0],
                [12.0, 21.0, 240.0],
            ],
            dtype=np.float64,
        ),
    )

    added = factory._add_middle_points(ray_path)

    assert added is True
    assert ray_path.N == 7
    np.testing.assert_allclose(ray_path.ray_path[1], np.array([10.0, 20.0, 140.0]))
    np.testing.assert_allclose(ray_path.ray_path[2], np.array([10.0, 20.0, 280.0]))
    np.testing.assert_allclose(ray_path.ray_path[3], np.array([11.0, 20.5, 280.0]))
    np.testing.assert_allclose(ray_path.ray_path[4], np.array([12.0, 21.0, 280.0]))
    np.testing.assert_allclose(ray_path.ray_path[5], np.array([12.0, 21.0, 260.0]))
    np.testing.assert_array_equal(ray_path.discontinuity_cross_index, np.array([4], dtype=np.int64))


def test_insertable_segment_mask_keeps_refinement_available_around_discontinuity_points() -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 7.0, 8.0],
        s_velocities=[3.5, 4.0, 4.5],
        discontinuities=[
            FixedDepthDiscontinuity(name="moho", depth=20.0),
            FixedDepthDiscontinuity(name="lab", depth=50.0),
        ],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(earth_model=earth_model, max_iterations=3)
    ray_path = RayPath(
        phase="P",
        receiver=np.array([0.0, 0.0, 0.0]),
        source=np.array([10.0, 0.0, 10.0]),
        discontinuity_cross_index=np.array([1, 2, 5, 6], dtype=np.int64),
        ray_path=np.array(
            [
                [0.0, 0.0, 0.0],
                [0.0, 0.0, 20.0],
                [0.0, 0.0, 50.0],
                [0.0, 0.0, 60.0],
                [10.0, 0.0, 60.0],
                [10.0, 0.0, 50.0],
                [10.0, 0.0, 20.0],
                [10.0, 0.0, 10.0],
            ],
            dtype=np.float64,
        ),
    )

    np.testing.assert_array_equal(
        factory._insertable_segment_mask(ray_path),
        np.array([True, True, True, True, True, True, True]),
    )


def test_insertable_segment_mask_blocks_segments_that_follow_same_discontinuity_surface() -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 7.0, 8.0],
        s_velocities=[3.5, 4.0, 4.5],
        discontinuities=[
            FixedDepthDiscontinuity(name="moho", depth=20.0),
        ],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(earth_model=earth_model, max_iterations=3)
    ray_path = RayPath(
        phase="P",
        receiver=np.array([0.0, 0.0, 0.0]),
        source=np.array([10.0, 0.0, 10.0]),
        discontinuity_cross_index=np.array([1, 2], dtype=np.int64),
        ray_path=np.array(
            [
                [0.0, 0.0, 0.0],
                [0.0, 0.0, 20.0],
                [10.0, 0.0, 20.0],
                [10.0, 0.0, 10.0],
            ],
            dtype=np.float64,
        ),
    )

    np.testing.assert_array_equal(
        factory._insertable_segment_mask(ray_path),
        np.array([True, False, True]),
    )


def test_add_discontinuity_cross_points_inserts_fixed_points_in_path_order() -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 7.0, 8.0],
        s_velocities=[3.5, 4.0, 4.5],
        discontinuities=[
            FixedDepthDiscontinuity(name="moho", depth=20.0),
            FixedDepthDiscontinuity(name="lab", depth=50.0),
        ],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(earth_model=earth_model, max_iterations=3)
    ray_path = RayPath(
        phase="P",
        receiver=np.array([0.0, 0.0, 0.0]),
        source=np.array([10.0, 0.0, 10.0]),
        ray_path=np.array(
            [
                [0.0, 0.0, 0.0],
                [0.0, 0.0, 60.0],
                [10.0, 0.0, 60.0],
                [10.0, 0.0, 10.0],
            ],
            dtype=np.float64,
        ),
    )

    factory._add_discontinuities_cross_point(ray_path)

    np.testing.assert_allclose(
        ray_path.ray_path,
        np.array(
            [
                [0.0, 0.0, 0.0],
                [0.0, 0.0, 20.0],
                [0.0, 0.0, 50.0],
                [0.0, 0.0, 60.0],
                [10.0, 0.0, 60.0],
                [10.0, 0.0, 50.0],
                [10.0, 0.0, 20.0],
                [10.0, 0.0, 10.0],
            ],
            dtype=np.float64,
        ),
    )
    np.testing.assert_array_equal(ray_path.discontinuity_cross_index, np.array([1, 2, 5, 6], dtype=np.int64))
    np.testing.assert_array_equal(
        factory._movable_point_mask(ray_path),
        np.array([False, False, True, True, False, False]),
    )


def test_snell_law_moves_boundary_point_along_surface_toward_local_travel_time_minimum() -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 35.0 - 1.0e-3, 35.0 + 1.0e-3, 120.0],
        p_velocities=[5.8, 5.8, 8.1, 8.1],
        s_velocities=[3.4, 3.4, 4.6, 4.6],
        discontinuities=[FixedDepthDiscontinuity(name="moho", depth=35.0)],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=1,
        update_scale_start=1.0,
        update_scale_end=1.0,
    )
    ray_path = RayPath(
        phase="P",
        receiver=np.array([0.0, 0.0, 0.0]),
        source=np.array([10.0, 0.0, 80.0]),
        discontinuity_cross_index=np.array([1], dtype=np.int64),
        ray_path=np.array(
            [
                [0.0, 0.0, 0.0],
                [8.0, 0.0, 35.0],
                [10.0, 0.0, 80.0],
            ],
            dtype=np.float64,
        ),
    )

    def local_segment_time(horizontal_coordinate: float) -> float:
        candidate = np.array([horizontal_coordinate, 0.0, 35.0], dtype=np.float64)
        local_ray_path = RayPath(
            phase="P",
            receiver=ray_path.receiver.copy(),
            source=ray_path.source.copy(),
            discontinuity_cross_index=np.array([1], dtype=np.int64),
            ray_path=np.array(
                [
                    ray_path.receiver,
                    candidate,
                    ray_path.source,
                ],
                dtype=np.float64,
            ),
        )
        return local_ray_path.cal_travel_time(earth_model)

    sample_coordinates = np.linspace(ray_path.receiver[0], ray_path.source[0], 4001, dtype=np.float64)
    expected_coordinate = float(sample_coordinates[np.argmin([local_segment_time(value) for value in sample_coordinates])])
    original_coordinate = float(ray_path.ray_path[1, 0])
    original_time = local_segment_time(original_coordinate)

    factory._snell_law(ray_path)

    updated_point = ray_path.ray_path[1]
    updated_time = local_segment_time(float(updated_point[0]))

    assert updated_point[2] == pytest.approx(35.0)
    assert updated_point[0] != pytest.approx(original_coordinate)
    assert updated_point[0] == pytest.approx(expected_coordinate, abs=2.0e-2)
    assert updated_time < original_time


def test_should_add_middle_points_on_even_iterations_after_first() -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 7.0, 8.0],
        s_velocities=[3.5, 4.0, 4.5],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=3,
        convergence_tolerance=1.0e-6,
    )
    ray_path = RayPath(
        phase="P",
        receiver=np.array([10.0, 20.0, 0.0]),
        source=np.array([12.0, 21.0, 240.0]),
        ray_path=np.array(
            [
                [10.0, 20.0, 0.0],
                [10.0, 20.0, 280.0],
                [12.0, 21.0, 280.0],
                [12.0, 21.0, 240.0],
            ],
            dtype=np.float64,
        ),
    )

    assert factory._should_add_middle_points(ray_path, iteration_number=1, convergence_metric=1.0e-2, convergence_metric_delta=np.inf) is False
    assert factory._should_add_middle_points(ray_path, iteration_number=2, convergence_metric=1.0e-2, convergence_metric_delta=1.0e-2) is True
    assert factory._should_add_middle_points(ray_path, iteration_number=3, convergence_metric=1.0e-2, convergence_metric_delta=1.0e-2) is False
    assert factory._should_add_middle_points(ray_path, iteration_number=2, convergence_metric=5.0e-7, convergence_metric_delta=5.0e-7) is False


def test_relative_residual_delta_uses_previous_residual_ratio() -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 7.0, 8.0],
        s_velocities=[3.5, 4.0, 4.5],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(earth_model=earth_model, max_iterations=3)

    assert factory._relative_residual_delta(None, 1.0e-3) == np.inf
    assert factory._relative_residual_delta(2.0e-2, 1.5e-2) == pytest.approx(7.5e-1)


def test_iterate_ray_path_adds_middle_points_on_second_iteration(monkeypatch: pytest.MonkeyPatch) -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 7.0, 8.0],
        s_velocities=[3.5, 4.0, 4.5],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=2,
        convergence_tolerance=1.0e-6,
    )
    ray_path = RayPath(
        phase="P",
        receiver=np.array([10.0, 20.0, 0.0]),
        source=np.array([12.0, 21.0, 240.0]),
        ray_path=np.array(
            [
                [10.0, 20.0, 0.0],
                [10.0, 20.0, 280.0],
                [12.0, 21.0, 280.0],
                [12.0, 21.0, 240.0],
            ],
            dtype=np.float64,
        ),
    )
    residuals = iter((1.0, 0.8, 0.8))

    monkeypatch.setattr(factory, "_snell_law", lambda _: None)
    monkeypatch.setattr(factory, "_pseudo_bending", lambda _ray_path, iteration_index=0: 0.0)
    monkeypatch.setattr(factory, "_travel_time_rms_residual", lambda ray_path, observed_travel_time: next(residuals))

    diagnostics = factory.iterate_ray_path(ray_path, observed_travel_time=12.5)

    assert len(diagnostics) == 2
    assert diagnostics[0].added_middle_points is False
    assert diagnostics[0].subdivision_count == 3
    assert diagnostics[1].added_middle_points is True
    assert diagnostics[1].subdivision_count == 6
    assert ray_path.N == 7


def test_iterate_ray_path_converges_from_travel_time_rms_when_observed_time_is_provided(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 7.0, 8.0],
        s_velocities=[3.5, 4.0, 4.5],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=3,
        convergence_tolerance=1.0e-6,
    )
    ray_path = RayPath(
        phase="P",
        receiver=np.array([10.0, 20.0, 0.0]),
        source=np.array([12.0, 21.0, 240.0]),
        ray_path=np.array(
            [
                [10.0, 20.0, 0.0],
                [10.0, 20.0, 280.0],
                [12.0, 21.0, 280.0],
                [12.0, 21.0, 240.0],
            ],
            dtype=np.float64,
        ),
    )

    rms_values = iter((1.0, 1.0 + 5.0e-7))

    monkeypatch.setattr(factory, "_snell_law", lambda _: None)
    monkeypatch.setattr(factory, "_pseudo_bending", lambda _ray_path, iteration_index=0: 0.0)
    def fake_evaluate_iteration_metrics(ray_path, observed_travel_time):
        residual = next(rms_values)
        return (residual, 8.0, residual)

    monkeypatch.setattr(factory, "_evaluate_iteration_metrics", fake_evaluate_iteration_metrics)
    monkeypatch.setattr(
        factory,
        "_should_add_middle_points",
        lambda _ray_path, iteration_number, convergence_metric, convergence_metric_delta: False,
    )

    diagnostics = factory.iterate_ray_path(ray_path, observed_travel_time=12.5)

    assert len(diagnostics) == 2
    assert diagnostics[0].converged is False
    assert diagnostics[0].residual_delta == np.inf
    assert diagnostics[1].converged is True
    assert diagnostics[1].residual_delta == pytest.approx(5.0e-7)


def test_iterate_ray_path_converges_from_theoretical_travel_time_delta_without_observed_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 7.0, 8.0],
        s_velocities=[3.5, 4.0, 4.5],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=3,
        convergence_tolerance=1.0e-6,
        ray_tracing_convergence_mode=THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE,
    )
    ray_path = RayPath(
        phase="P",
        receiver=np.array([10.0, 20.0, 0.0]),
        source=np.array([12.0, 21.0, 240.0]),
        ray_path=np.array(
            [
                [10.0, 20.0, 0.0],
                [10.0, 20.0, 280.0],
                [12.0, 21.0, 280.0],
                [12.0, 21.0, 240.0],
            ],
            dtype=np.float64,
        ),
    )

    travel_times = iter((8.0, 8.0 + 5.0e-7))

    monkeypatch.setattr(factory, "_snell_law", lambda _: None)
    monkeypatch.setattr(factory, "_pseudo_bending", lambda _ray_path, iteration_index=0: 0.0)
    def fake_evaluate_iteration_metrics(ray_path, observed_travel_time):
        travel_time = next(travel_times)
        return (travel_time, travel_time, np.nan)

    monkeypatch.setattr(factory, "_evaluate_iteration_metrics", fake_evaluate_iteration_metrics)
    monkeypatch.setattr(
        factory,
        "_should_add_middle_points",
        lambda _ray_path, iteration_number, convergence_metric, convergence_metric_delta: False,
    )

    diagnostics = factory.iterate_ray_path(ray_path, observed_travel_time=None)

    assert len(diagnostics) == 2
    assert diagnostics[0].converged is False
    assert diagnostics[0].residual == pytest.approx(8.0)
    assert diagnostics[0].objective_residual != diagnostics[0].objective_residual
    assert diagnostics[1].converged is True
    assert diagnostics[1].residual_delta == pytest.approx(5.0e-7)


def test_create_ray_from_seed_allows_missing_observed_time_in_theoretical_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0],
        p_velocities=[6.0, 8.0],
        s_velocities=[3.5, 4.5],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=1,
        ray_tracing_convergence_mode=THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE,
    )
    ray_path = RayPath.from_endpoints(
        source=np.array([12.0, 0.0, 100.0]),
        receiver=np.array([0.0, 0.0, 0.0]),
        phase="P",
    )

    monkeypatch.setattr(factory, "_add_discontinuities_cross_point", lambda _ray_path: None)
    monkeypatch.setattr(factory, "iterate_ray_path", lambda _ray_path, observed_travel_time=None: [])

    final_ray_path, diagnostics = factory.create_ray_from_seed(ray_path, observed_travel_time=None)

    assert diagnostics == ()
    np.testing.assert_allclose(final_ray_path.ray_path, ray_path.ray_path)


def test_pseudo_bending_ignores_non_finite_candidate_updates(monkeypatch: pytest.MonkeyPatch) -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 7.0, 8.0],
        s_velocities=[3.5, 4.0, 4.5],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=2,
        update_scale_start=1.0,
        update_scale_end=1.0,
    )
    ray_path = RayPath(
        phase="P",
        receiver=np.array([10.0, 20.0, 0.0]),
        source=np.array([12.0, 21.0, 240.0]),
        ray_path=np.array(
            [
                [10.0, 20.0, 0.0],
                [10.2, 20.1, 80.0],
                [11.2, 20.6, 160.0],
                [12.0, 21.0, 240.0],
            ],
            dtype=np.float64,
        ),
    )
    original_path = ray_path.ray_path.copy()

    def broken_updates(_path: np.ndarray, _phase: str) -> np.ndarray:
        return np.array(
            [
                [np.nan, np.inf, 90.0],
                [11.4, 20.7, 150.0],
            ],
            dtype=np.float64,
        )

    monkeypatch.setattr(factory, "_compute_pseudo_bending_points", broken_updates)

    residual = factory._pseudo_bending(ray_path)

    np.testing.assert_allclose(ray_path.ray_path[1], original_path[1])
    np.testing.assert_allclose(ray_path.ray_path[2], np.array([11.4, 20.7, 150.0]))
    assert residual == pytest.approx(np.linalg.norm(np.array([0.2, 0.1, -10.0])))


def test_travel_time_rms_avoids_overflow_for_large_values() -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0],
        p_velocities=[6.0, 8.0],
        s_velocities=[3.5, 4.5],
    )
    factory = PseudoBendingAndSnellRayTracingFactory(earth_model=earth_model, max_iterations=1)

    residual = factory._travel_time_rms(1.0e308, -1.0e308)

    assert residual == np.inf


def test_pseudo_bending_clamps_via_conrad_candidate_inside_conrad_moho_layer(monkeypatch: pytest.MonkeyPatch) -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 15.0, 35.0, 120.0],
        p_velocities=[5.3, 5.8, 7.7, 7.7],
        s_velocities=[3.0, 3.4, 4.4, 4.4],
        discontinuities=(
            FixedDepthDiscontinuity(name="conrad", depth=15.0),
            FixedDepthDiscontinuity(name="moho", depth=35.0),
        ),
    )
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=1,
        update_scale_start=1.0,
        update_scale_end=1.0,
    )
    templates = InitialRayTemplateFactory(earth_model).create_templates(
        source_point=np.array([320.0, 0.0, 10.0]),
        receiver_point=np.array([0.0, 0.0, 0.0]),
        rules=[
            InitialRayGenerationRule(
                name="pP via Conrad",
                template_kind="layer_dive",
                target_discontinuity_name="conrad",
                surface_reflection=True,
            )
        ],
    )
    candidate = InitialRayFamilyBuilder().build_candidates(templates, phase="P")[0]
    ray_path = candidate.seed_ray_path
    factory._add_discontinuities_cross_point(ray_path)

    def force_deeper_than_moho(_path: np.ndarray, _phase: str) -> np.ndarray:
        return np.array(
            [
                [96.0, 0.0, 18.0],
                [160.0, 0.0, 60.0],
                [224.0, 0.0, 18.0],
                [320.0, 0.0, 5.0],
            ],
            dtype=np.float64,
        )

    monkeypatch.setattr(factory, "_compute_pseudo_bending_points", force_deeper_than_moho)

    factory._pseudo_bending(ray_path)

    assert factory.last_constraint_violation_count >= 1
    movable_depths = ray_path.ray_path[1:-1, 2][factory._movable_point_mask(ray_path)]
    assert float(np.max(movable_depths)) < 35.0


def test_iterate_ray_path_stops_after_repeated_projected_no_progress(monkeypatch: pytest.MonkeyPatch) -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 15.0, 35.0, 120.0],
        p_velocities=[5.3, 5.8, 7.7, 7.7],
        s_velocities=[3.0, 3.4, 4.4, 4.4],
        discontinuities=(
            FixedDepthDiscontinuity(name="conrad", depth=15.0),
            FixedDepthDiscontinuity(name="moho", depth=35.0),
        ),
    )
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=10,
        update_scale_start=1.0,
        update_scale_end=1.0,
        ray_tracing_convergence_mode=THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE,
        topology_violation_streak_limit=2,
    )
    templates = InitialRayTemplateFactory(earth_model).create_templates(
        source_point=np.array([320.0, 0.0, 10.0]),
        receiver_point=np.array([0.0, 0.0, 0.0]),
        rules=[
            InitialRayGenerationRule(
                name="pP via Conrad",
                template_kind="layer_dive",
                target_discontinuity_name="conrad",
                surface_reflection=True,
            )
        ],
    )
    ray_path = InitialRayFamilyBuilder().build_candidates(templates, phase="P")[0].seed_ray_path
    factory._add_discontinuities_cross_point(ray_path)

    monkeypatch.setattr(factory, "_snell_law", lambda _ray_path: None)
    monkeypatch.setattr(
        factory,
        "_compute_pseudo_bending_points",
        lambda _path, _phase: np.array(
            [
                [96.0, 0.0, 18.0],
                [160.0, 0.0, 60.0],
                [224.0, 0.0, 18.0],
                [320.0, 0.0, 5.0],
            ],
            dtype=np.float64,
        ),
    )

    diagnostics = factory.iterate_ray_path(ray_path, observed_travel_time=50.6)

    assert len(diagnostics) == 3
    assert all(diagnostic.converged is False for diagnostic in diagnostics)
    assert factory.last_stop_reason == "projected_no_progress_stall"
    movable_depths = ray_path.ray_path[1:-1, 2][factory._movable_point_mask(ray_path)]
    assert float(np.max(movable_depths)) < 35.0


def test_insertable_segment_mask_skips_short_source_boundary_leg() -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 15.0, 35.0, 120.0],
        p_velocities=[5.3, 5.8, 7.7, 7.7],
        s_velocities=[3.0, 3.4, 4.4, 4.4],
        discontinuities=(
            FixedDepthDiscontinuity(name="conrad", depth=15.0),
            FixedDepthDiscontinuity(name="moho", depth=35.0),
        ),
    )
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=1,
        min_subdividable_segment_length_km=1.0e-3,
    )
    ray_path = RayPath.from_endpoints(
        source=np.array([10.0, 0.0, 15.0003]),
        receiver=np.array([0.0, 0.0, 0.0]),
        phase="P",
    )

    factory._add_discontinuities_cross_point(ray_path)

    insertable_mask = factory._insertable_segment_mask(ray_path)

    assert ray_path.N == 3
    assert insertable_mask.tolist() == [True, False]


def test_movable_point_mask_freezes_points_inside_short_source_boundary_leg() -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 15.0, 35.0, 120.0],
        p_velocities=[5.3, 5.8, 7.7, 7.7],
        s_velocities=[3.0, 3.4, 4.4, 4.4],
        discontinuities=(
            FixedDepthDiscontinuity(name="conrad", depth=15.0),
            FixedDepthDiscontinuity(name="moho", depth=35.0),
        ),
    )
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=1,
        min_subdividable_segment_length_km=1.0e-3,
    )
    ray_path = RayPath(
        phase="P",
        receiver=np.array([0.0, 0.0, 0.0]),
        source=np.array([10.0, 0.0, 15.0003]),
        discontinuity_cross_index=np.array([1], dtype=np.int64),
        ray_path=np.array(
            [
                [0.0, 0.0, 0.0],
                [9.99980000399992, 0.0, 15.0],
                [9.99990000199996, 0.0, 15.00015],
                [10.0, 0.0, 15.0003],
            ],
            dtype=np.float64,
        ),
    )

    movable_mask = factory._movable_point_mask(ray_path)

    assert movable_mask.tolist() == [False, False]
