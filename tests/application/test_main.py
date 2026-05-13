from pathlib import Path

from seismic_tomography.advanced_settings import RayTracingAdvancedSettings
from seismic_tomography.main import build_argument_parser, build_tomography_service, main
from seismic_tomography.settings import Settings, THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE


def write_csv(path: Path, header: str, rows: list[str]) -> None:
    path.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")


def test_build_tomography_service_from_cli_args_runs_workflow(tmp_path: Path) -> None:
    write_csv(tmp_path / "earth_model.csv", "depth,p_velocity,s_velocity", ["0,6.0,3.5", "100,8.0,4.5"])
    write_csv(tmp_path / "sources.csv", "source_id,colatitude,longitude,depth", ["source-001,10,20,300"])
    write_csv(tmp_path / "receivers.csv", "receiver_id,colatitude,longitude,depth", ["receiver-001,11,21,0"])
    write_csv(tmp_path / "pickings.csv", "source_id,receiver_id,travel_time,phase", ["source-001,receiver-001,12.5,P"])

    parser = build_argument_parser()
    args = parser.parse_args(
        [
            "--earth-model-csv",
            str(tmp_path / "earth_model.csv"),
            "--sources-csv",
            str(tmp_path / "sources.csv"),
            "--receivers-csv",
            str(tmp_path / "receivers.csv"),
            "--pickings-csv",
            str(tmp_path / "pickings.csv"),
            "--output-dir",
            str(tmp_path / "output"),
            "--solve-velocity",
            "--max-iterations",
            "3",
        ]
    )

    tomography_service = build_tomography_service(args)
    result = tomography_service.run()

    assert len(result.ray_paths) == 1
    assert result.inversion_result is not None


def test_main_runs_and_writes_output_csv(tmp_path: Path) -> None:
    write_csv(tmp_path / "earth_model.csv", "depth,p_velocity,s_velocity", ["0,6.0,3.5", "100,8.0,4.5"])
    write_csv(tmp_path / "sources.csv", "source_id,colatitude,longitude,depth", ["source-001,10,20,300"])
    write_csv(tmp_path / "receivers.csv", "receiver_id,colatitude,longitude,depth", ["receiver-001,11,21,0"])
    write_csv(tmp_path / "pickings.csv", "source_id,receiver_id,travel_time,phase", ["source-001,receiver-001,12.5,P"])

    exit_code = main(
        [
            "--earth-model-csv",
            str(tmp_path / "earth_model.csv"),
            "--sources-csv",
            str(tmp_path / "sources.csv"),
            "--receivers-csv",
            str(tmp_path / "receivers.csv"),
            "--pickings-csv",
            str(tmp_path / "pickings.csv"),
            "--output-dir",
            str(tmp_path / "output"),
            "--solve-velocity",
            "--solve-hypocenters",
            "--max-iterations",
            "3",
        ]
    )

    assert exit_code == 0
    assert (tmp_path / "output" / "run_summary.csv").exists()
    assert (tmp_path / "output" / "ray_paths.csv").exists()
    assert (tmp_path / "output" / "inversion_summary.csv").exists()


def test_build_argument_parser_keeps_settings_defaults_when_cli_omits_them() -> None:
    parser = build_argument_parser()

    args = parser.parse_args([])
    settings = build_tomography_service(args).settings
    default_settings = Settings()

    assert settings.enable_ray_tracing == default_settings.enable_ray_tracing
    assert settings.ray_solver_algorithm == default_settings.ray_solver_algorithm
    assert settings.inversion_algorithm == default_settings.inversion_algorithm
    assert settings.max_iterations == default_settings.max_iterations
    assert settings.ray_tracing_convergence_mode == default_settings.ray_tracing_convergence_mode
    assert settings.ray_tracing_advanced_settings == default_settings.ray_tracing_advanced_settings


def test_settings_from_mapping_reads_nested_ray_tracing_advanced_settings() -> None:
    settings = Settings.from_mapping(
        {
            "max_iterations": 12,
            "ray_tracing_advanced_settings": {
                "pseudo_bending_epsilon": 1.0e-10,
                "pseudo_bending_fixed_point_steps": 4,
                "topology_violation_streak_limit": 6,
                "min_subdividable_segment_length_km": 2.5e-4,
                "boundary_source_split_distance_km": 7.5e-4,
            },
        }
    )

    assert settings.max_iterations == 12
    assert settings.ray_tracing_advanced_settings == RayTracingAdvancedSettings(
        pseudo_bending_epsilon=1.0e-10,
        pseudo_bending_fixed_point_steps=4,
        topology_violation_streak_limit=6,
        min_subdividable_segment_length_km=2.5e-4,
        boundary_source_split_distance_km=7.5e-4,
    )


def test_build_tomography_service_from_cli_args_reads_ray_tracing_convergence_mode(tmp_path: Path) -> None:
    write_csv(tmp_path / "earth_model.csv", "depth,p_velocity,s_velocity", ["0,6.0,3.5", "100,8.0,4.5"])
    write_csv(tmp_path / "sources.csv", "source_id,colatitude,longitude,depth", ["source-001,10,20,300"])
    write_csv(tmp_path / "receivers.csv", "receiver_id,colatitude,longitude,depth", ["receiver-001,11,21,0"])
    write_csv(tmp_path / "pickings.csv", "source_id,receiver_id,travel_time,phase", ["source-001,receiver-001,12.5,P"])

    parser = build_argument_parser()
    args = parser.parse_args(
        [
            "--earth-model-csv",
            str(tmp_path / "earth_model.csv"),
            "--sources-csv",
            str(tmp_path / "sources.csv"),
            "--receivers-csv",
            str(tmp_path / "receivers.csv"),
            "--pickings-csv",
            str(tmp_path / "pickings.csv"),
            "--ray-tracing-convergence-mode",
            THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE,
        ]
    )

    settings = build_tomography_service(args).settings

    assert settings.ray_tracing_convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE
