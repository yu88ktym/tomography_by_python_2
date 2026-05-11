from types import SimpleNamespace

from matplotlib import pyplot as plt

from experiments.test_step2.trace_candidates.initial_ray_trace_visualizer import create_figure, run_case
from seismic_tomography.settings import THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE


def test_step2_trace_candidates_visualizer_renders_case_driven_comparison() -> None:
    result = run_case()
    figure = create_figure()
    viewer = figure._step2_candidate_iteration_viewer
    info_text = figure.axes[3].texts[0].get_text()

    assert len(result.selection_result.traced_candidates) == 6
    assert result.case.solver.ray_tracing_convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE
    assert viewer.result.traced_candidate.name == "P direct"
    assert result.selection_result.selected_candidate.name == "pP via Moho"
    deepest_layer_bottom = result.case.velocity_model.depths[-1]
    for candidate in result.selection_result.traced_candidates:
        assert float(candidate.final_ray_path.ray_path[:, 2].max()) <= deepest_layer_bottom + 1.0e-6
    assert len(figure.axes) == 6
    assert figure.axes[1].get_title() == "step2-b candidate trace + selection: step2_b_conrad_moho_candidate_trace"
    assert figure.axes[0].get_legend() is not None
    assert "candidate guide:" in info_text
    assert "selected: pP via Moho" in info_text
    assert "keys: up/down candidate" in info_text
    assert "keys: left/right iter" in info_text

    plt.close(figure)


def test_step2_b_viewer_switches_candidates_with_up_down_keys() -> None:
    figure = create_figure()
    viewer = figure._step2_candidate_iteration_viewer

    viewer.on_key_press(SimpleNamespace(key="down"))
    assert viewer.current_result_index == 1
    assert viewer.result.traced_candidate.name == "P via Conrad"

    viewer.on_key_press(SimpleNamespace(key="down"))
    assert viewer.current_result_index == 2
    assert "candidate 3/6: P via Moho" in viewer.info_text.get_text()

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
