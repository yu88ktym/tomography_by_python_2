from matplotlib import pyplot as plt

from experiments.test_step2.template_preview.initial_ray_family_visualizer import create_figure


def test_step2_initial_ray_family_visualizer_renders_case_driven_templates() -> None:
    figure = create_figure()

    assert len(figure.axes) == 6
    assert figure.axes[1].get_title() == "step2-a initial ray family preview: two_boundary_template_family"
    assert figure.axes[0].get_legend() is not None
    legend_texts = [text.get_text() for text in figure.axes[0].get_legend().get_texts()]
    assert "direct candidate" in legend_texts
    assert "turning candidate" in legend_texts
    assert "headwave candidate" in legend_texts

    plt.close(figure)
