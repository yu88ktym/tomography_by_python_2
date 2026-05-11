from matplotlib import pyplot as plt

from experiments.test_step2.template_preview.initial_ray_family_visualizer import create_figure


def test_step2_initial_ray_family_visualizer_renders_case_driven_templates() -> None:
    figure = create_figure()
    info_text = figure.axes[3].texts[0].get_text()

    assert len(figure.axes) == 6
    assert figure.axes[1].get_title() == "step2-a initial ray family preview: two_boundary_template_family"
    assert figure.axes[0].get_legend() is not None
    legend_texts = [text.get_text() for text in figure.axes[0].get_legend().get_texts()]
    assert "P direct" in legend_texts
    assert "P via Conrad" in legend_texts
    assert "P via Moho" in legend_texts
    assert "default_model: Conrad 15 km / Moho 35 km" in info_text

    plt.close(figure)
