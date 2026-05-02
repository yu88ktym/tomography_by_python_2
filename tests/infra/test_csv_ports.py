from pathlib import Path

import pytest

from seismic_tomography.infra.csv_ports import CSVEarthModelPort, CSVReceiversPort, CSVSourcesPort


def write_csv(path: Path, header: str, rows: list[str]) -> None:
    path.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")


def test_csv_earth_model_port_builds_depth_profile_model(tmp_path: Path) -> None:
    write_csv(tmp_path / "earth_model.csv", "depth,p_velocity,s_velocity", ["0,6.0,3.5", "100,8.0,4.5"])
    write_csv(tmp_path / "discontinuities.csv", "name,depth", ["moho,35.0"])

    port = CSVEarthModelPort(
        earth_model_csv_path=tmp_path / "earth_model.csv",
        discontinuities_csv_path=tmp_path / "discontinuities.csv",
    )

    earth_model = port.read_earth_model()

    assert earth_model.velocity_at([10.0, 20.0, 50.0], "P") == pytest.approx(7.0)
    assert earth_model.discontinuity_depth("moho", [10.0, 20.0]) == pytest.approx(35.0)


def test_csv_sources_and_receivers_ports_load_domain_models(tmp_path: Path) -> None:
    write_csv(tmp_path / "sources.csv", "source_id,colatitude,longitude,depth", ["source-001,10,20,300"])
    write_csv(tmp_path / "pickings.csv", "source_id,receiver_id,travel_time,phase", ["source-001,receiver-001,12.5,P"])
    write_csv(tmp_path / "receivers.csv", "receiver_id,colatitude,longitude,depth", ["receiver-001,11,21,0"])

    sources_port = CSVSourcesPort(
        sources_csv_path=tmp_path / "sources.csv",
        pickings_csv_path=tmp_path / "pickings.csv",
    )
    receivers_port = CSVReceiversPort(receivers_csv_path=tmp_path / "receivers.csv")

    sources, pickings = sources_port.read_sources_and_pickings()
    receivers = receivers_port.read_receivers()

    assert sources[0].identifier == "source-001"
    assert pickings[0].receiver_id == "receiver-001"
    assert pickings[0].phase == "P"
    assert receivers[0].identifier == "receiver-001"


def test_csv_sources_port_rejects_pickings_without_phase(tmp_path: Path) -> None:
    write_csv(tmp_path / "sources.csv", "source_id,colatitude,longitude,depth", ["source-001,10,20,300"])
    write_csv(tmp_path / "pickings.csv", "source_id,receiver_id,travel_time", ["source-001,receiver-001,12.5"])

    sources_port = CSVSourcesPort(
        sources_csv_path=tmp_path / "sources.csv",
        pickings_csv_path=tmp_path / "pickings.csv",
    )

    with pytest.raises(ValueError, match="pickings CSV requires non-empty 'phase'"):
        sources_port.read_sources_and_pickings()
