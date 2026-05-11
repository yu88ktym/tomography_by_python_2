from pathlib import Path

import matplotlib
import numpy as np
from matplotlib import pyplot as plt

from experiments.shared.ray_tracing_case import load_ray_tracing_case
from experiments.test_step1.a_fixed_boundary.run_case_suite import run_case_suite
from experiments.test_step1.a_fixed_boundary.run_case_visualizer import create_case_figure, run_case

matplotlib.use("Agg")

DEFAULT_CASE_JSON_PATH = (
    Path(__file__).resolve().parents[2]
    / "experiments"
    / "test_step1"
    / "a_fixed_boundary"
    / "cases"
    / "two_layer_single_boundary.json"
)


def test_load_ray_tracing_case_builds_discontinuous_model_from_layers() -> None:
    case = load_ray_tracing_case(DEFAULT_CASE_JSON_PATH)
    earth_model = case.build_earth_model()

    above_velocity = earth_model.velocity_above_discontinuity("moho", [0.0, 0.0], phase="P")
    below_velocity = earth_model.velocity_below_discontinuity("moho", [0.0, 0.0], phase="P")

    assert case.case_id == "step1_a_two_layer_single_boundary"
    assert tuple(discontinuity.depth for discontinuity in case.discontinuities) == (15.0, 35.0)
    assert above_velocity < below_velocity


def test_run_case_inserts_and_keeps_fixed_boundary_points() -> None:
    result = run_case(DEFAULT_CASE_JSON_PATH)

    assert result.fixed_boundary_ray_path.discontinuity_cross_index is not None
    fixed_points = result.fixed_boundary_ray_path.ray_path[result.fixed_boundary_ray_path.discontinuity_cross_index]
    final_points = result.final_ray_path.ray_path[result.final_ray_path.discontinuity_cross_index]

    np.testing.assert_allclose(fixed_points[:, 2], np.array([15.0, 35.0]))
    np.testing.assert_allclose(final_points, fixed_points)
    assert np.max(result.final_ray_path.ray_path[:, 2]) < 100.0
    assert len(result.diagnostics) >= 1
    assert result.discontinuity_angle_report_lines[0] == "boundary-angle history [deg]"
    assert any("inc=" in line and "refr=" in line and "refl=" in line for line in result.discontinuity_angle_report_lines[1:])


def test_create_case_figure_renders_without_gui() -> None:
    result = run_case(DEFAULT_CASE_JSON_PATH)

    figure = create_case_figure(result)

    assert len(figure.axes) == 6
    plt.close(figure)


def test_run_case_suite_returns_summary_for_available_cases() -> None:
    summaries = run_case_suite(DEFAULT_CASE_JSON_PATH.parent)

    assert len(summaries) == 1
    assert summaries[0].case_id == "step1_a_two_layer_single_boundary"
    assert summaries[0].crossing_count == 2
