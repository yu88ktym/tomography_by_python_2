from types import SimpleNamespace
from pathlib import Path

from matplotlib import pyplot as plt

from experiments.test_step2.trace_candidates.initial_ray_trace_visualizer import create_figure, run_case
from seismic_tomography.settings import THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE


BOUNDARY_SOURCE_CASE_PATH = (
    Path(__file__).resolve().parents[2]
    / "experiments"
    / "test_step2"
    / "trace_candidates"
    / "cases"
    / "conrad_boundary_source_candidate_trace.json"
)


def test_step2_trace_candidates_visualizer_renders_case_driven_comparison() -> None:
    result = run_case()
    figure = create_figure()
    viewer = figure._step2_candidate_iteration_viewer
    info_text = figure.axes[3].texts[0].get_text()

    assert len(result.selection_result.traced_candidates) == 6
    assert result.case.solver.ray_tracing_convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE
    assert viewer.result.traced_candidate.name == "P direct"
    assert result.selection_result.selected_candidate.name == "P turning below Conrad"
    deepest_layer_bottom = result.case.velocity_model.depths[-1]
    residuals_by_name = {candidate.name: candidate for candidate in result.selection_result.traced_candidates}
    for candidate in result.selection_result.traced_candidates:
        assert float(candidate.final_ray_path.ray_path[:, 2].max()) <= deepest_layer_bottom + 1.0e-6
    assert float(residuals_by_name["P turning below Conrad"].final_ray_path.ray_path[:, 2].max()) < 35.0
    assert float(residuals_by_name["pP turning below Conrad"].final_ray_path.ray_path[:, 2].max()) < 35.0
    assert residuals_by_name["P turning below Conrad"].converged is False
    assert residuals_by_name["pP turning below Conrad"].converged is False
    assert residuals_by_name["P turning below Conrad"].stop_reason == "projected_no_progress_stall"
    assert len(figure.axes) == 6
    assert figure.axes[1].get_title() == "step2-b candidate trace + selection: step2_b_conrad_moho_candidate_trace"
    assert figure.axes[0].get_legend() is not None
    assert "candidate guide:" in info_text
    assert "stop_reason: converged" in info_text
    assert "state: converged" in info_text
    assert "source_split_dist: 0.000500 km" in info_text
    assert "selected: P turning below Conrad" in info_text
    assert "keys: up/down candidate" in info_text
    assert "keys: left/right iter" in info_text

    plt.close(figure)


def test_step2_b_viewer_switches_candidates_with_up_down_keys() -> None:
    figure = create_figure()
    viewer = figure._step2_candidate_iteration_viewer

    viewer.on_key_press(SimpleNamespace(key="down"))
    assert viewer.current_result_index == 1
    assert viewer.result.traced_candidate.name == "P turning below Conrad"
    assert "state: stalled after projected no progress (3)" in viewer.info_text.get_text()

    viewer.on_key_press(SimpleNamespace(key="down"))
    assert viewer.current_result_index == 2
    assert "candidate 3/6: P turning below Moho" in viewer.info_text.get_text()

    viewer.on_key_press(SimpleNamespace(key="up"))
    assert viewer.current_result_index == 1
    plt.close(figure)


def test_step2_b_viewer_moves_iterations_with_left_right_keys() -> None:
    figure = create_figure()
    viewer = figure._step2_candidate_iteration_viewer

    viewer.on_key_press(SimpleNamespace(key="down"))

    starting_index = viewer.current_index
    assert starting_index > 0

    viewer.on_key_press(SimpleNamespace(key="left"))
    assert viewer.current_index == starting_index - 1

    viewer.on_key_press(SimpleNamespace(key="right"))
    assert viewer.current_index == starting_index
    plt.close(figure)


def test_step2_b_boundary_source_case_shows_branch_split_candidates() -> None:
    result = run_case(BOUNDARY_SOURCE_CASE_PATH)
    figure = create_figure(BOUNDARY_SOURCE_CASE_PATH)
    viewer = figure._step2_candidate_iteration_viewer

    assert any("[source initialized above Conrad]" in candidate.name for candidate in result.selection_result.traced_candidates)
    assert any("[source initialized below Conrad]" in candidate.name for candidate in result.selection_result.traced_candidates)
    assert "[source initialized above Conrad]" in viewer.result.traced_candidate.name
    assert "source_initialization: above Conrad" in viewer.info_text.get_text()
    assert "source_split_dist: 0.000500 km" in viewer.info_text.get_text()
    plt.close(figure)
