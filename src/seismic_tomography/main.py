from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.models import Picking, Receiver, Source
from seismic_tomography.domain.ray_tracing.ray_path import RayPath
from seismic_tomography.infra.in_memory_ports import (
    InMemoryEarthModelPort,
    InMemoryReceiversPort,
    InMemorySourcesPort,
)
from seismic_tomography.port.earth_model_port import EarthModelPort
from seismic_tomography.port.receivers_port import ReceiversPort
from seismic_tomography.port.sources_port import SourcesPort
from seismic_tomography.services.ray_tracing_service import RayTracingService
from seismic_tomography.settings import Settings


@dataclass(slots=True)
class LoadedInputs:
    """port 層からロードしたドメイン入力をまとめた application DTO です."""

    earth_model: EarthModel
    sources: list[Source]
    receivers: list[Receiver]
    pickings: list[Picking] = field(default_factory=list)


@dataclass(slots=True)
class ApplicationResult:
    """アプリケーション実行結果を外へ返すための DTO です."""

    ray_paths: list[RayPath] = field(default_factory=list)
    pickings: list[Picking] = field(default_factory=list)


class SeismicTomographyApplication:
    """アプリケーションの composition root です.

    infra 層で実装された port を受け取り、domain object をロードし、
    各サービスを組み立ててユースケースを実行します。
    """

    def __init__(
        self,
        settings: Settings,
        earth_model_port: EarthModelPort,
        sources_port: SourcesPort,
        receivers_port: ReceiversPort,
    ) -> None:
        self.settings = settings
        self.earth_model_port = earth_model_port
        self.sources_port = sources_port
        self.receivers_port = receivers_port

    def load_inputs(self) -> LoadedInputs:
        """port 経由で必要な domain object 群をロードします."""
        earth_model = self.earth_model_port.read_earth_model()
        sources, pickings = self.sources_port.read_sources_and_pickings()
        receivers = self.receivers_port.read_receivers()
        return LoadedInputs(
            earth_model=earth_model,
            sources=sources,
            receivers=receivers,
            pickings=pickings,
        )

    def build_ray_tracing_service(self, inputs: LoadedInputs) -> RayTracingService:
        """ロード済み入力から ray tracing のユースケースを組み立てます."""
        return RayTracingService(
            earth_model=inputs.earth_model,
            ray_solver=None,
            sources=[source.location for source in inputs.sources],
            receivers=[receiver.location for receiver in inputs.receivers],
            settings=self.settings,
        )

    def run(self) -> ApplicationResult:
        """現在実装済みのユースケースを順に実行します."""
        inputs = self.load_inputs()
        if not self.settings.enable_ray_tracing:
            return ApplicationResult(pickings=inputs.pickings)

        ray_tracing_service = self.build_ray_tracing_service(inputs)
        ray_paths = ray_tracing_service.create_rays()
        return ApplicationResult(ray_paths=ray_paths, pickings=inputs.pickings)


def build_demo_application(settings: Settings | None = None) -> SeismicTomographyApplication:
    """CSV adapter 実装前でも流れを確認できる demo 用アプリケーションを構築します."""
    resolved_settings = settings or Settings()
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 8.0, 10.0],
        s_velocities=[3.5, 4.5, 5.5],
    )
    earth_model_port = InMemoryEarthModelPort(earth_model=earth_model)
    sources_port = InMemorySourcesPort(
        sources=[Source(identifier="source-001", location=np.array([10.0, 20.0, 300.0]))],
        pickings=[],
    )
    receivers_port = InMemoryReceiversPort(
        receivers=[Receiver(identifier="receiver-001", location=np.array([11.0, 21.0, 0.0]))],
    )
    return SeismicTomographyApplication(
        settings=resolved_settings,
        earth_model_port=earth_model_port,
        sources_port=sources_port,
        receivers_port=receivers_port,
    )


if __name__ == "__main__":
    application = build_demo_application()
    result = application.run()
    print(f"Generated {len(result.ray_paths)} ray path(s).")
