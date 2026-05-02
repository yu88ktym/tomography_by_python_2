
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.models import Picking, Receiver, Source, TracedRay
from seismic_tomography.port.earth_model_port import EarthModelPort
from seismic_tomography.port.receivers_port import ReceiversPort
from seismic_tomography.port.result_presenter_port import ResultPresenterPort
from seismic_tomography.port.sources_port import SourcesPort
from seismic_tomography.services.inversion_service import InversionResult, InversionService
from seismic_tomography.services.ray_tracing_service import RayTracingService
from seismic_tomography.settings import Settings


@dataclass(slots=True)
class LoadedInputs:
    """port 層からロードしたドメイン入力をまとめた DTO です."""

    earth_model: EarthModel
    sources: list[Source]
    receivers: list[Receiver]
    pickings: list[Picking] = field(default_factory=list)


@dataclass(slots=True)
class TomographyResult:
    """トモグラフィー実行結果を保持する DTO です."""

    traced_rays: list[TracedRay] = field(default_factory=list)
    pickings: list[Picking] = field(default_factory=list)
    inversion_result: InversionResult | None = None

    @property
    def ray_paths(self):
        return [traced_ray.ray_path for traced_ray in self.traced_rays]


class TomographyService:
    """トモグラフィー処理の application service です.

    infra 層で実装された port からドメイン入力をロードし、
    各ユースケースを順に起動して結果を output へ保存します。
    """

    def __init__(
        self,
        settings: Settings,
        earth_model_port: EarthModelPort,
        sources_port: SourcesPort,
        receivers_port: ReceiversPort,
        result_presenter: ResultPresenterPort | None = None,
    ) -> None:
        self.settings = settings
        self.earth_model_port = earth_model_port
        self.sources_port = sources_port
        self.receivers_port = receivers_port
        self.result_presenter = result_presenter
        self._latest_result: TomographyResult | None = None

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

    def build_inversion_service(self) -> InversionService:
        """設定に従って inversion のユースケースを組み立てます."""
        return InversionService(settings=self.settings)

    def run(self) -> TomographyResult:
        """現在実装済みのユースケースを順に実行します."""
        inputs = self.load_inputs()
        
        # 波線追跡の実行と、追跡結果を用いたインバージョンの実行を行います。
        traced_rays: list[TracedRay] = []
        if self.settings.enable_ray_tracing:
            # 震源-観測点のペアを作成して波線追跡を実行します。
            ray_tracing_service = self.build_ray_tracing_service(inputs)
            if inputs.pickings:
                source_by_id = {source.identifier: source.location for source in inputs.sources}
                receiver_by_id = {receiver.identifier: receiver.location for receiver in inputs.receivers}
                for picking in inputs.pickings:
                    if picking.source_id not in source_by_id:
                        raise KeyError(f"Unknown source_id in picking: {picking.source_id}")
                    if picking.receiver_id not in receiver_by_id:
                        raise KeyError(f"Unknown receiver_id in picking: {picking.receiver_id}")
                    ray_path = ray_tracing_service.trace_ray(
                        source=source_by_id[picking.source_id],
                        receiver=receiver_by_id[picking.receiver_id],
                        phase=picking.phase,
                    )
                    traced_rays.append(
                        TracedRay(
                            source_id=picking.source_id,
                            receiver_id=picking.receiver_id,
                            ray_path=ray_path,
                        )
                    )
            else:
                ray_paths = ray_tracing_service.create_rays(phase=self.settings.phase)
                source_receiver_pairs = [ # 追跡結果と観測データを突き合わせるためのキーを作成します
                    (source.identifier, receiver.identifier)
                    for source in inputs.sources
                    for receiver in inputs.receivers
                ]
                traced_rays = [ # 追跡結果をドメインオブジェクトの TracedRay に変換します
                    TracedRay(source_id=source_id, receiver_id=receiver_id, ray_path=ray_path)
                    for (source_id, receiver_id), ray_path in zip(source_receiver_pairs, ray_paths, strict=False)
                ]

        inversion_result = None
        if self.settings.solve_velocity or self.settings.solve_hypocenters:
            inversion_service = self.build_inversion_service()
            inversion_result = inversion_service.run(
                traced_rays=traced_rays,
                pickings=inputs.pickings,
                sources=inputs.sources,
            )

        result = TomographyResult(
            traced_rays=traced_rays,
            pickings=inputs.pickings,
            inversion_result=inversion_result,
        )
        self._latest_result = result
        return result

    def save_results(self, result: TomographyResult | None = None) -> dict[str, Path]:
        """直近の実行結果を presenter へ渡して保存します."""
        target = result or self._latest_result
        if target is None:
            raise ValueError("No tomography result is available to save")
        if self.result_presenter is None:
            raise ValueError("No result presenter is configured")
        return self.result_presenter.present(target, self.settings)
