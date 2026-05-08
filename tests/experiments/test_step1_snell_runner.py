from pathlib import Path

import matplotlib
from matplotlib import pyplot as plt

from experiments.shared.ray_tracing_case import load_ray_tracing_case
from experiments.test_step1.b_snell.run_case_suite import run_case_suite
from experiments.test_step1.b_snell.run_case_visualizer import create_case_figure, run_case

matplotlib.use("Agg")

DEFAULT_CASE_JSON_PATH = (
    Path(__file__).resolve().parents[2]
    / "experiments"
    / "test_step1"
    / "b_snell"
    / "cases"
    / "two_layer_direct_single_boundary.json"
)


def test_load_step1_b_case_builds_direct_boundary_model() -> None:
    case = load_ray_tracing_case(DEFAULT_CASE_JSON_PATH)
    earth_model = case.build_earth_model()

    above_velocity = earth_model.velocity_above_discontinuity("moho", [0.0, 0.0], phase="P")
    below_velocity = earth_model.velocity_below_discontinuity("moho", [0.0, 0.0], phase="P")

    assert case.case_id == "step1_b_two_layer_direct_single_boundary"
    assert case.discontinuities[0].depth == 35.0
    assert above_velocity < below_velocity


def test_run_case_moves_boundary_point_and_improves_residual() -> None:
    result = run_case(DEFAULT_CASE_JSON_PATH)

    assert result.fixed_boundary_ray_path.discontinuity_cross_index is not None
    fixed_point = result.fixed_boundary_ray_path.ray_path[result.fixed_boundary_ray_path.discontinuity_cross_index[0]]
    final_point = result.final_ray_path.ray_path[result.final_ray_path.discontinuity_cross_index[0]]
    last_diagnostic = result.diagnostics[-1]

    assert fixed_point[2] == final_point[2] == 35.0
    assert final_point[0] != fixed_point[0]
    assert last_diagnostic.residual < result.fixed_boundary_residual


def test_create_case_figure_renders_without_gui() -> None:
    result = run_case(DEFAULT_CASE_JSON_PATH)

    figure = create_case_figure(result)

    assert len(figure.axes) == 6
    plt.close(figure)


def test_run_case_suite_returns_summary_for_available_cases() -> None:
    summaries = run_case_suite(DEFAULT_CASE_JSON_PATH.parent)

    assert len(summaries) == 1
    assert summaries[0].case_id == "step1_b_two_layer_direct_single_boundary"
    assert summaries[0].crossing_count == 1
    assert summaries[0].crossing_shift > 0.0
