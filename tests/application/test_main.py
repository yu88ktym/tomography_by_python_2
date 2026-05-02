from pathlib import Path

from seismic_tomography.main import build_argument_parser, build_tomography_service, main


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
