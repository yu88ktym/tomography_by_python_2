import matplotlib
import pytest
from matplotlib import pyplot as plt

from experiments.test_step2.trace_candidates.initial_ray_trace_visualizer import create_figure as create_step2_trace_figure
from experiments.test_step3.control_preview.control_preview_visualizer import create_figure as create_step3_control_figure
from experiments.test_step4.sampling_preview.real_data_sampling_visualizer import create_figure as create_step4_sampling_figure

matplotlib.use("Agg")


@pytest.mark.parametrize(
    ("create_figure", "expected_title"),
    [
        (create_step2_trace_figure, "step2-b trace candidate comparison (skeleton)"),
        (create_step3_control_figure, "step3 control preview visualizer (skeleton)"),
        (create_step4_sampling_figure, "step4 real-data sampling preview (skeleton)"),
    ],
)
def test_placeholder_visualizer_skeleton_renders_standard_layout(create_figure, expected_title: str) -> None:
    figure = create_figure()

    assert len(figure.axes) == 6
    assert figure.axes[1].get_title() == expected_title
    assert figure.axes[0].get_legend() is not None

    plt.close(figure)
