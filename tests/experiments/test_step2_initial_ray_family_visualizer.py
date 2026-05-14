from types import SimpleNamespace

from matplotlib import pyplot as plt

from experiments.test_step2.template_preview.initial_ray_family_visualizer import create_figure, run_case


def test_step2_initial_ray_family_visualizer_renders_case_driven_templates() -> None:
    result = run_case()
    figure = create_figure()
    viewer = figure._step2_initial_ray_family_viewer
    info_text = figure.axes[3].texts[0].get_text()
    legend_texts = [text.get_text() for text in figure.axes[0].get_legend().get_texts()]

    assert len(result.templates) == 6
    assert len(figure.axes) == 6
    assert viewer.current_phase_name == "P"
    assert figure.axes[1].get_title() == "step2-a initial ray family preview: two_boundary_template_family [P]"
    assert figure.axes[0].get_legend() is not None
    assert "P direct" in legend_texts
    assert "P turning below Conrad" in legend_texts
    assert "P turning below Moho" in legend_texts
    assert "pP direct" not in legend_texts
    assert "controls: up/down to switch phase family" in info_text

    viewer.on_key_press(SimpleNamespace(key="down"))
    switched_legend_texts = [text.get_text() for text in figure.axes[0].get_legend().get_texts()]

    assert viewer.current_phase_name == "pP"
    assert figure.axes[1].get_title() == "step2-a initial ray family preview: two_boundary_template_family [pP]"
    assert "pP direct" in switched_legend_texts
    assert "P direct" not in switched_legend_texts
    assert "surface reflection: pP uses source-above-surface point, then boundary crossings toward receiver" in figure.axes[3].texts[0].get_text()

    plt.close(figure)
