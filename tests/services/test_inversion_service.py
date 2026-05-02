from seismic_tomography.domain.models import Picking, Source, TracedRay
from seismic_tomography.domain.ray_tracing.ray_path import RayPath
from seismic_tomography.services.inversion_service import InversionService
from seismic_tomography.settings import Settings


def build_traced_ray() -> TracedRay:
    ray_path = RayPath.from_endpoints(source=[10.0, 20.0, 300.0], receiver=[11.0, 21.0, 0.0], phase="P")
    ray_path.travel_time = 10.0
    return TracedRay(source_id="source-001", receiver_id="receiver-001", ray_path=ray_path)


def build_source() -> Source:
    return Source(identifier="source-001", location=[10.0, 20.0, 300.0])


def build_picking() -> Picking:
    return Picking(source_id="source-001", receiver_id="receiver-001", travel_time=12.5, phase="S")


def test_inversion_service_skips_when_no_flags_enabled() -> None:
    service = InversionService(settings=Settings())

    result = service.run(traced_rays=[build_traced_ray()], pickings=[build_picking()], sources=[build_source()])

    assert result.status == "skipped"


def test_inversion_service_builds_placeholder_outputs_when_enabled() -> None:
    service = InversionService(settings=Settings(solve_velocity=True, solve_hypocenters=True))

    traced_ray = build_traced_ray()
    traced_ray.ray_path.phase = "S"
    result = service.run(traced_rays=[traced_ray], pickings=[build_picking()], sources=[build_source()])

    assert result.status == "placeholder"
    assert result.residual_rms == 2.5
    assert len(result.velocity_updates) == 1
    assert result.velocity_updates[0].phase == "S"
    assert len(result.hypocenter_updates) == 1
