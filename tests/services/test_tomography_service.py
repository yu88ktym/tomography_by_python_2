from pathlib import Path

import numpy as np

from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.models import Picking, Receiver, Source
from seismic_tomography.infra.in_memory_ports import (
    InMemoryEarthModelPort,
    InMemoryReceiversPort,
    InMemorySourcesPort,
)
from seismic_tomography.presenter.csv_tomography_result_presenter import CSVTomographyResultPresenter
from seismic_tomography.services.tomography_service import TomographyService
from seismic_tomography.settings import Settings


def build_service(tmp_path: Path) -> TomographyService:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0],
        p_velocities=[6.0, 8.0],
        s_velocities=[3.5, 4.5],
    )
    return TomographyService(
        settings=Settings(max_iterations=3),
        earth_model_port=InMemoryEarthModelPort(earth_model=earth_model),
        sources_port=InMemorySourcesPort(
            sources=[Source(identifier="source-001", location=np.array([10.0, 20.0, 300.0]))],
            pickings=[Picking(source_id="source-001", receiver_id="receiver-001", travel_time=12.5, phase="S")],
        ),
        receivers_port=InMemoryReceiversPort(
            receivers=[Receiver(identifier="receiver-001", location=np.array([11.0, 21.0, 0.0]))],
        ),
        result_presenter=CSVTomographyResultPresenter(output_dir=tmp_path / "output"),
    )


def test_tomography_service_runs_ray_tracing_and_saves_outputs(tmp_path: Path) -> None:
    service = build_service(tmp_path)

    result = service.run()
    saved_paths = service.save_results(result)

    assert len(result.ray_paths) == 1
    assert result.traced_rays[0].phase == "S"
    assert saved_paths["run_summary"].exists()
    assert saved_paths["ray_paths"].exists()
    assert saved_paths["pickings"].exists()


def test_tomography_service_can_skip_ray_tracing(tmp_path: Path) -> None:
    service = build_service(tmp_path)
    service.settings.enable_ray_tracing = False

    result = service.run()

    assert result.ray_paths == []
    assert len(result.pickings) == 1


def test_tomography_service_runs_placeholder_inversion_when_enabled(tmp_path: Path) -> None:
    service = build_service(tmp_path)
    service.settings.solve_velocity = True
    service.settings.solve_hypocenters = True

    result = service.run()
    saved_paths = service.save_results(result)

    assert result.inversion_result is not None
    assert result.inversion_result.status == "placeholder"
    assert saved_paths["inversion_summary"].exists()
    assert saved_paths["velocity_updates"].exists()
    assert saved_paths["hypocenter_updates"].exists()
