import numpy as np

from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.models import Receiver, Source
from seismic_tomography.infra.in_memory_ports import (
    InMemoryEarthModelPort,
    InMemoryReceiversPort,
    InMemorySourcesPort,
)
from seismic_tomography.main import SeismicTomographyApplication
from seismic_tomography.settings import Settings


def build_application() -> SeismicTomographyApplication:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0],
        p_velocities=[6.0, 8.0],
        s_velocities=[3.5, 4.5],
    )
    return SeismicTomographyApplication(
        settings=Settings(max_iterations=3),
        earth_model_port=InMemoryEarthModelPort(earth_model=earth_model),
        sources_port=InMemorySourcesPort(
            sources=[Source(identifier="source-001", location=np.array([10.0, 20.0, 300.0]))],
        ),
        receivers_port=InMemoryReceiversPort(
            receivers=[Receiver(identifier="receiver-001", location=np.array([11.0, 21.0, 0.0]))],
        ),
    )


def test_application_loads_ports_and_runs_ray_tracing() -> None:
    application = build_application()

    result = application.run()

    assert len(result.ray_paths) == 1
    np.testing.assert_allclose(result.ray_paths[0].first_point, np.array([11.0, 21.0, 0.0]))
    np.testing.assert_allclose(result.ray_paths[0].last_point, np.array([10.0, 20.0, 300.0]))


def test_application_returns_pickings_without_ray_tracing_when_disabled() -> None:
    application = build_application()
    application.settings.enable_ray_tracing = False

    result = application.run()

    assert result.ray_paths == []
