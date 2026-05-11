import json
from pathlib import Path
from types import SimpleNamespace

import matplotlib
import numpy as np
from matplotlib import pyplot as plt

from seismic_tomography.experiments.bending_drawer import create_iteration_figure
from seismic_tomography.experiments.domain_layer.pseudo_bending_simulation_parameters import (
    build_default_pseudo_bending_simulation_parameters,
    load_pseudo_bending_simulation_parameters,
)
from seismic_tomography.experiments.domain_layer.pseudo_bending_visualize import (
    main as compatibility_main,
)

from seismic_tomography.experiments.domain_layer.pseudo_bending_visualizer import (
    build_demo_earth_model,
    build_demo_endpoints,
    build_argument_parser,
    build_experiments,
    build_headwave_anchor_polyline,
    build_initial_ray_path,
    build_experiment,
    main,
    run_pseudo_bending_experiment,
)

matplotlib.use("Agg")


def test_compatibility_entrypoint_reexports_visualizer_main() -> None:
    assert compatibility_main is main


def test_headwave_anchor_polyline_goes_down_across_up() -> None:
    earth_model = build_demo_earth_model()
    receiver, source = build_demo_endpoints()

    polyline = build_headwave_anchor_polyline(
        earth_model=earth_model,
        receiver=receiver,
        source=source,
        turning_depth_ratio=0.6,
    )

    np.testing.assert_allclose(polyline[0], receiver)
    np.testing.assert_allclose(polyline[-1], source)
    assert polyline.shape[0] == 4
    assert polyline[1, 0] == receiver[0]
    assert polyline[1, 1] == receiver[1]
    assert polyline[2, 0] == source[0]
    assert polyline[2, 1] == source[1]
    assert polyline[1, 2] == polyline[2, 2]
    assert polyline[1, 2] > max(receiver[2], source[2])


def test_initial_ray_path_starts_with_four_points() -> None:
    earth_model = build_demo_earth_model()

    ray_path = build_initial_ray_path(
        earth_model=earth_model,
        phase="P",
        turning_depth_ratio=0.6,
    )

    assert ray_path.N == 4


def test_demo_endpoints_use_five_times_source_depth_as_horizontal_offset() -> None:
    receiver, source = build_demo_endpoints()

    horizontal_distance = abs(source[0] - receiver[0])
    source_depth = source[2]

    assert horizontal_distance == 5.0 * source_depth


def test_demo_velocity_profile_has_velocity_jump_below_280km() -> None:
    """速度モデルは 280 km 以浅で低速、280 km 以深で高速 (P: 4.8 → 10.2 km/s) となる."""
    earth_model = build_demo_earth_model()
    sample_points = np.array(
        [
            [0.0, 0.0, 100.0],  # 浅部 (4.8 km/s)
            [0.0, 0.0, 350.0],  # 深部 (10.2 km/s)
        ],
        dtype=np.float64,
    )

    velocities = earth_model.velocities_at(sample_points, phase="P")
    assert velocities[1] > velocities[0]


def test_default_demo_setup_adds_middle_points() -> None:
    earth_model = build_demo_earth_model()
    initial_ray_path = build_initial_ray_path(
        earth_model=earth_model,
        phase="P",
        turning_depth_ratio=0.6,
    )
    observed_travel_time = initial_ray_path.cal_travel_time(earth_model)

    result = run_pseudo_bending_experiment(
        simulation_parameters=None,
        earth_model=earth_model,
        initial_ray_path=initial_ray_path,
        max_iterations=6,
        observed_travel_time=observed_travel_time,
        update_scale_start=1.2,
        update_scale_end=1.0,
        turning_depth_ratio=0.6,
        number_format="scientific",
    )

    assert any(snapshot.added_middle_points for snapshot in result.snapshots)
    assert max(snapshot.subdivision_count for snapshot in result.snapshots) > initial_ray_path.N - 1
def test_argument_parser_supports_number_format_and_update_scale_default() -> None:
    parser = build_argument_parser()

    default_args = parser.parse_args([])
    standard_args = parser.parse_args(["--number-format", "standard", "--simulation-parameters-json", "cases.json"])

    assert default_args.update_scale_end == 1.0
    assert default_args.number_format == "scientific"
    assert default_args.simulation_parameters_json is None
    assert standard_args.number_format == "standard"
    assert standard_args.simulation_parameters_json == Path("cases.json")


def test_build_experiment_contains_velocity_profile_for_side_panel() -> None:
    result = build_experiment(
        max_iterations=5,
        phase="P",
        turning_depth_ratio=0.6,
        update_scale_start=1.0,
        update_scale_end=1.0,
        in_japanese=True,
        number_format="standard",
    )

    assert result.velocity_profile_depths.shape == result.p_velocity_profile.shape
    assert result.velocity_profile_depths.shape == result.s_velocity_profile.shape
    assert result.velocity_profile_depths.ndim == 1


def test_build_experiments_returns_one_result_per_simulation_case() -> None:
    simulation_parameters_list = build_default_pseudo_bending_simulation_parameters()[:2]

    results = build_experiments(
        max_iterations=5,
        phase="P",
        turning_depth_ratio=0.6,
        update_scale_start=1.0,
        update_scale_end=1.0,
        in_japanese=True,
        number_format="standard",
        simulation_parameters_list=simulation_parameters_list,
    )

    assert len(results) == len(simulation_parameters_list)
    assert tuple(result.simulation_parameters.name for result in results) == tuple(
        simulation_parameters.name for simulation_parameters in simulation_parameters_list
    )


def test_load_pseudo_bending_simulation_parameters_from_json_file(tmp_path) -> None:
    json_path = tmp_path / "simulation_parameters.json"
    json_path.write_text(
        json.dumps(
            {
                "default_velocity_model": {
                    "depths": [0.0, 50.0, 150.0],
                    "p_velocities": [5.0, 5.0, 8.0],
                    "s_velocities": [3.0, 3.0, 4.5],
                },
                "simulation_parameters": [
                    {
                        "name": "custom-a",
                        "source_depth_km": 120.0,
                        "horizontal_distance_to_depth_ratio": 3.0,
                    },
                    {
                        "name": "custom-b",
                        "source_depth_km": 150.0,
                        "horizontal_distance_to_depth_ratio": 2.0,
                        "velocity_model": {
                            "depths": [0.0, 80.0, 200.0],
                            "p_velocities": [4.5, 6.0, 8.5],
                            "s_velocities": [2.5, 3.4, 4.7],
                        },
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    simulation_parameters_list = load_pseudo_bending_simulation_parameters(json_path)

    assert len(simulation_parameters_list) == 2
    assert simulation_parameters_list[0].name == "custom-a"
    assert simulation_parameters_list[0].horizontal_distance_km == 360.0
    assert simulation_parameters_list[1].name == "custom-b"
    np.testing.assert_allclose(
        simulation_parameters_list[0].build_endpoints()[1],
        np.array([360.0, 0.0, 120.0]),
    )


def test_build_experiments_supports_external_json_file(tmp_path) -> None:
    json_path = tmp_path / "simulation_parameters.json"
    json_path.write_text(
        json.dumps(
            {
                "default_velocity_model": {
                    "depths": [0.0, 40.0, 100.0],
                    "p_velocities": [4.8, 4.8, 7.8],
                    "s_velocities": [2.8, 2.8, 4.4],
                },
                "simulation_parameters": [
                    {
                        "name": "json-case",
                        "source_depth_km": 100.0,
                        "horizontal_distance_to_depth_ratio": 2.5,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    results = build_experiments(
        max_iterations=4,
        phase="P",
        turning_depth_ratio=0.6,
        update_scale_start=1.0,
        update_scale_end=1.0,
        in_japanese=True,
        number_format="standard",
        simulation_parameters_json_path=json_path,
    )

    assert len(results) == 1
    assert results[0].simulation_parameters.name == "json-case"
    assert results[0].simulation_parameters.horizontal_distance_km == 250.0


def test_iteration_figure_switches_case_with_up_down_keys() -> None:
    simulation_parameters_list = build_default_pseudo_bending_simulation_parameters()[:2]
    results = build_experiments(
        max_iterations=5,
        phase="P",
        turning_depth_ratio=0.6,
        update_scale_start=1.0,
        update_scale_end=1.0,
        in_japanese=True,
        number_format="standard",
        simulation_parameters_list=simulation_parameters_list,
    )

    figure = create_iteration_figure(results, in_japanese=True, number_format="standard")
    viewer = figure._pseudo_bending_iteration_viewer

    assert viewer.current_result_index == 0
    assert simulation_parameters_list[0].name in viewer.info_text.get_text()

    viewer.on_key_press(SimpleNamespace(key="down"))

    assert viewer.current_result_index == 1
    assert viewer.result.simulation_parameters.name == simulation_parameters_list[1].name
    assert simulation_parameters_list[1].name in viewer.info_text.get_text()

    viewer.on_key_press(SimpleNamespace(key="up"))

    assert viewer.current_result_index == 0
    plt.close(figure)


def test_iteration_figure_moves_iterations_with_left_right_keys() -> None:
    results = build_experiments(
        max_iterations=5,
        phase="P",
        turning_depth_ratio=0.6,
        update_scale_start=1.0,
        update_scale_end=1.0,
        in_japanese=True,
        number_format="standard",
        simulation_parameters_list=build_default_pseudo_bending_simulation_parameters()[:1],
    )

    figure = create_iteration_figure(results, in_japanese=True, number_format="standard")
    viewer = figure._pseudo_bending_iteration_viewer

    starting_index = viewer.current_index
    assert starting_index > 0

    viewer.on_key_press(SimpleNamespace(key="left"))
    assert viewer.current_index == starting_index - 1

    viewer.on_key_press(SimpleNamespace(key="right"))
    assert viewer.current_index == starting_index

    viewer.current_index = 0
    viewer.current_iteration_indices[viewer.current_result_index] = 0
    viewer.on_key_press(SimpleNamespace(key="shift+right"))
    assert viewer.current_index == min(10, len(viewer.result.snapshots) - 1)

    viewer.on_key_release(SimpleNamespace(key="shift"))
    assert viewer.shift_pressed is False
    plt.close(figure)


def test_iteration_figure_uses_standard_visualizer_template() -> None:
    results = build_experiments(
        max_iterations=5,
        phase="P",
        turning_depth_ratio=0.6,
        update_scale_start=1.0,
        update_scale_end=1.0,
        in_japanese=True,
        number_format="standard",
        simulation_parameters_list=build_default_pseudo_bending_simulation_parameters()[:1],
    )

    figure = create_iteration_figure(results, in_japanese=True, number_format="standard")
    viewer = figure._pseudo_bending_iteration_viewer

    assert len(figure.axes) == 8
    assert viewer.legend_axis.get_legend() is not None
    plt.close(figure)
