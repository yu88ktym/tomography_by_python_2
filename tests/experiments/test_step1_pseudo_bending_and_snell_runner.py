from pathlib import Path
from types import SimpleNamespace

import matplotlib
import numpy as np
from matplotlib import pyplot as plt

from experiments.test_step1.c_pseudo_bending_and_snell.run_case_visualizer import (
    create_case_figure,
    load_step1_case,
    run_case,
)

matplotlib.use("Agg")

DEFAULT_CASE_JSON_PATH = (
    Path(__file__).resolve().parents[2]
    / "experiments"
    / "test_step1"
    / "c_pseudo_bending_and_snell"
    / "cases"
    / "conrad_moho_seed_iteration.json"
)

BOUNDARY_SOURCE_CASE_JSON_PATH = (
    Path(__file__).resolve().parents[2]
    / "experiments"
    / "test_step1"
    / "c_pseudo_bending_and_snell"
    / "cases"
    / "conrad_boundary_source_branch_split.json"
)


def test_run_case_traces_each_seed_independently() -> None:
    result = run_case(DEFAULT_CASE_JSON_PATH)

    assert result.case.case_id == "step1_c_conrad_moho_seed_iteration"
    assert [candidate.candidate_name for candidate in result.candidate_results] == [
        "P direct",
        "P turning below Conrad",
        "P turning below Moho",
    ]
    assert all(candidate.snapshots[0].iteration == 0 for candidate in result.candidate_results)
    assert len(result.candidate_results[-1].snapshots) >= 11

    ranked_names = [
        candidate.candidate_name
        for candidate in sorted(result.candidate_results, key=lambda candidate: candidate.final_objective_residual)
    ]
    assert ranked_names[0] in {"P turning below Conrad", "P turning below Moho"}
    assert ranked_names[-1] == "P direct"
    assert any(any(snapshot.added_middle_points for snapshot in candidate.snapshots[1:]) for candidate in result.candidate_results[1:])
    assert max(max(snapshot.subdivision_count for snapshot in candidate.snapshots) for candidate in result.candidate_results[1:]) > 6

    via_moho = next(candidate for candidate in result.candidate_results if candidate.candidate_name == "P turning below Moho")
    segment_lengths = np.linalg.norm(
        via_moho.final_ray_path.ray_path[1:] - via_moho.final_ray_path.ray_path[:-1],
        axis=1,
    )
    assert float(np.max(segment_lengths)) < 5.0


def test_default_case_has_meaningful_velocity_jumps_across_discontinuities() -> None:
    case = load_step1_case(DEFAULT_CASE_JSON_PATH)
    earth_model = case.build_earth_model()

    conrad_up, conrad_down = earth_model.velocity_across_discontinuity("conrad", [0.0, 0.0, 15.0], "P")
    moho_up, moho_down = earth_model.velocity_across_discontinuity("moho", [0.0, 0.0, 35.0], "P")

    assert conrad_down - conrad_up > 0.3
    assert moho_down - moho_up > 0.5


def test_create_case_figure_renders_without_gui() -> None:
    result = run_case(DEFAULT_CASE_JSON_PATH)

    figure = create_case_figure(result)

    assert len(figure.axes) == 10
    viewer = figure._step1_candidate_iteration_viewer
    assert viewer.result.candidate_name == "P direct"
    assert "candidate: P direct" in viewer.info_text.get_text()
    assert "stop_reason: converged" in viewer.info_text.get_text()
    plt.close(figure)


def test_step1_c_boundary_source_case_shows_branch_split_in_viewer() -> None:
    result = run_case(BOUNDARY_SOURCE_CASE_JSON_PATH)

    assert [candidate.candidate_name for candidate in result.candidate_results[:2]] == [
        "P direct [source initialized above Conrad]",
        "P direct [source initialized below Conrad]",
    ]

    figure = create_case_figure(result)
    viewer = figure._step1_candidate_iteration_viewer

    assert viewer.result.candidate_name == "P direct [source initialized above Conrad]"
    assert "source_initialization: above Conrad" in viewer.info_text.get_text()
    assert "source_split_dist: 0.000500 km" in viewer.info_text.get_text()
    plt.close(figure)


def test_viewer_switches_seed_with_up_down_keys() -> None:
    result = run_case(DEFAULT_CASE_JSON_PATH)
    figure = create_case_figure(result)
    viewer = figure._step1_candidate_iteration_viewer

    viewer.on_key_press(SimpleNamespace(key="down"))
    assert viewer.current_result_index == 1
    assert viewer.result.candidate_name == "P turning below Conrad"

    viewer.on_key_press(SimpleNamespace(key="down"))
    assert viewer.current_result_index == 2
    assert "candidate: P turning below Moho" in viewer.info_text.get_text()

    viewer.on_key_press(SimpleNamespace(key="up"))
    assert viewer.current_result_index == 1
    plt.close(figure)


def test_viewer_moves_iterations_with_keys_and_shift_click() -> None:
    result = run_case(DEFAULT_CASE_JSON_PATH)
    figure = create_case_figure(result)
    viewer = figure._step1_candidate_iteration_viewer

    viewer.on_key_press(SimpleNamespace(key="down"))
    viewer.on_key_press(SimpleNamespace(key="down"))

    starting_index = viewer.current_index
    assert starting_index > 0

    viewer.on_key_press(SimpleNamespace(key="left"))
    assert viewer.current_index == starting_index - 1

    viewer.on_key_press(SimpleNamespace(key="right"))
    assert viewer.current_index == starting_index

    viewer.current_index = 0
    viewer.current_iteration_indices[viewer.current_result_index] = 0
    viewer.on_next_iteration(SimpleNamespace(key="shift"))
    assert viewer.current_index == min(10, len(viewer.result.snapshots) - 1)

    viewer.on_key_release(SimpleNamespace(key="shift"))
    assert viewer.shift_pressed is False
    plt.close(figure)
