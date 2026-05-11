from matplotlib import pyplot as plt
import pytest

from experiments.test_step2.trace_candidates.initial_ray_trace_visualizer import create_figure, run_case
from seismic_tomography.settings import THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE


def test_step2_trace_candidates_visualizer_renders_case_driven_comparison() -> None:
    result = run_case()
    figure = create_figure()
    info_text = figure.axes[3].texts[0].get_text()

    assert len(result.selection_result.traced_candidates) == 3
    assert result.case.solver.ray_tracing_convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE
    assert result.selection_result.selected_candidate.name == "P direct"
    assert result.selection_result.selected_candidate.final_residual == pytest.approx(0.0, abs=1.0e-6)
    deepest_layer_bottom = result.case.velocity_layers[-1].depth_bottom
    for candidate in result.selection_result.traced_candidates:
        assert float(candidate.final_ray_path.ray_path[:, 2].max()) <= deepest_layer_bottom + 1.0e-6
    assert len(figure.axes) == 6
    assert figure.axes[1].get_title() == "step2-b trace candidate comparison: step2_b_conrad_moho_candidate_trace"
    assert figure.axes[0].get_legend() is not None
    assert "candidate meaning:" in info_text
    assert "P direct    : straight seed from receiver to source" in info_text
    assert "P via Conrad: one dive into the layer below Conrad" in info_text
    assert "P via Moho  : one dive into the layer below Moho" in info_text
    assert "this case   : Conrad = 1 layer down, Moho = 2 layers down" in info_text

    plt.close(figure)
