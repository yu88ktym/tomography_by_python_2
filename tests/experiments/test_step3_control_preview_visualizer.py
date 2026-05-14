from pathlib import Path

import matplotlib
from matplotlib import pyplot as plt

from experiments.test_step3.control_preview.control_preview_visualizer import build_visualizer_spec, create_figure

matplotlib.use("Agg")

DEFAULT_CASE_PATH = (
    Path(__file__).resolve().parents[2]
    / "experiments"
    / "test_step3"
    / "control_preview"
    / "cases"
    / "two_boundary_control_preview.json"
)


def test_step3_control_preview_builds_accept_skip_summary_from_control_rows() -> None:
    spec = build_visualizer_spec(DEFAULT_CASE_PATH)

    assert spec.title == "step3-a control preview: step3_a_conrad_moho_control_preview"
    assert "accepted_rules: 2" in spec.info_lines
    assert "skipped_rules: 3" in spec.info_lines
    assert any(line == "accept[10]: P direct (direct)" for line in spec.info_lines)
    assert any(line == "accept[20]: P turning below Conrad (layer_dive)" for line in spec.info_lines)
    assert any(line == "skip[30]: P turning below Moho wrong phase (phase_gate)" for line in spec.info_lines)
    assert any(path_line.label.startswith("accepted: P direct") for path_line in spec.path_lines)
    assert any(path_line.label.startswith("skipped: P turning below Moho wrong phase") for path_line in spec.path_lines)


def test_step3_control_preview_visualizer_renders_without_gui() -> None:
    figure = create_figure()

    assert len(figure.axes) == 6
    plt.close(figure)
