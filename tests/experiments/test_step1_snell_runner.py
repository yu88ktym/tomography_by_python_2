from pathlib import Path

import matplotlib
import pytest
from matplotlib import pyplot as plt
from scipy.optimize import minimize_scalar

from experiments.shared.ray_tracing_case import load_ray_tracing_case
from experiments.test_step1.b_snell.run_case_suite import run_case_suite
from experiments.test_step1.b_snell.run_case_visualizer import create_case_figure, run_case
from seismic_tomography.settings import THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE

matplotlib.use("Agg")

DEFAULT_CASE_JSON_PATH = (
    Path(__file__).resolve().parents[2]
    / "experiments"
    / "test_step1"
    / "b_snell"
    / "cases"
    / "two_layer_direct_single_boundary.json"
)


def _analytic_boundary_solution() -> tuple[float, float]:
    case = load_ray_tracing_case(DEFAULT_CASE_JSON_PATH)
    earth_model = case.build_earth_model()
    interface_depth = case.discontinuities[0].depth
    receiver_offset = float(case.receiver[0])
    receiver_depth = float(case.receiver[2])
    source_offset = float(case.source[0])
    source_depth = float(case.source[2])
    above_velocity = earth_model.velocity_above_discontinuity(case.discontinuities[0].name, [receiver_offset, 0.0], phase="P")
    below_velocity = earth_model.velocity_below_discontinuity(case.discontinuities[0].name, [receiver_offset, 0.0], phase="P")

    def travel_time(boundary_offset: float) -> float:
        upper_distance = ((boundary_offset - receiver_offset) ** 2 + (interface_depth - receiver_depth) ** 2) ** 0.5
        lower_distance = ((source_offset - boundary_offset) ** 2 + (source_depth - interface_depth) ** 2) ** 0.5
        return upper_distance / above_velocity + lower_distance / below_velocity

    optimum = minimize_scalar(
        travel_time,
        bounds=(min(receiver_offset, source_offset), max(receiver_offset, source_offset)),
        method="bounded",
    )
    assert optimum.success
    return float(optimum.x), float(optimum.fun)


def test_load_step1_b_case_builds_direct_boundary_model() -> None:
    case = load_ray_tracing_case(DEFAULT_CASE_JSON_PATH)
    earth_model = case.build_earth_model()

    above_velocity = earth_model.velocity_above_discontinuity("discon1", [0.0, 0.0], phase="P")
    below_velocity = earth_model.velocity_below_discontinuity("discon1", [0.0, 0.0], phase="P")

    assert case.case_id == "step1_b_two_layer_direct_single_boundary"
    assert case.discontinuities[0].depth == 5.0
    assert case.solver.ray_tracing_convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE
    assert above_velocity < below_velocity


def test_run_case_moves_boundary_point_and_improves_residual() -> None:
    result = run_case(DEFAULT_CASE_JSON_PATH)
    expected_crossing_offset, expected_travel_time = _analytic_boundary_solution()

    assert result.fixed_boundary_ray_path.discontinuity_cross_index is not None
    assert result.final_ray_path.discontinuity_cross_index is not None
    fixed_point = result.fixed_boundary_ray_path.ray_path[result.fixed_boundary_ray_path.discontinuity_cross_index[0]]
    final_point = result.final_ray_path.ray_path[result.final_ray_path.discontinuity_cross_index[0]]
    assert fixed_point[2] == final_point[2] == 5.0
    assert final_point[0] != fixed_point[0]
    assert final_point[0] == pytest.approx(expected_crossing_offset, rel=0.0, abs=1.0e-3)
    assert result.final_ray_path.travel_time == pytest.approx(expected_travel_time, rel=0.0, abs=1.0e-5)
    assert result.final_objective_residual < result.fixed_boundary_residual
    assert result.discontinuity_angle_report_lines[0] == "boundary-angle history [deg]"
    assert any("iter0 discon1@5.0km" in line for line in result.discontinuity_angle_report_lines[1:])
    assert any("iter1 discon1@5.0km" in line for line in result.discontinuity_angle_report_lines[1:])
    assert any("inc=" in line and "refr=" in line and "refl=" in line for line in result.discontinuity_angle_report_lines[1:])


def test_create_case_figure_renders_without_gui() -> None:
    result = run_case(DEFAULT_CASE_JSON_PATH)

    figure = create_case_figure(result)

    assert len(figure.axes) == 6
    info_text = figure.axes[3].texts[0].get_text()
    assert "final_residual: unknown (theoretical mode)" in info_text
    assert "objective_residual:" in info_text
    assert "\n  iter1 discon1@5.0km\n    inc=" in info_text
    plt.close(figure)


def test_run_case_suite_returns_summary_for_available_cases() -> None:
    summaries = run_case_suite(DEFAULT_CASE_JSON_PATH.parent)

    assert len(summaries) == 1
    assert summaries[0].case_id == "step1_b_two_layer_direct_single_boundary"
    assert summaries[0].crossing_count == 1
    assert summaries[0].crossing_shift > 0.0
