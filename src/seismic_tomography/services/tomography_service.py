
"""Tomography workflow を直列実行する application service です。"""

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
    """port 層からロードした入力群を束ねる DTO です。

    クラスの責務:
        EarthModel、Source、Receiver、Picking を一度に次段へ渡せる形へまとめます。
    """

    earth_model: EarthModel
    sources: list[Source]
    receivers: list[Receiver]
    pickings: list[Picking] = field(default_factory=list)


@dataclass(slots=True)
class TomographyResult:
    """Tomography workflow の出力 DTO です。

    クラスの責務:
        tracing 結果、pickings、inversion 結果を presenter へ渡す単位で保持します。
    """

    traced_rays: list[TracedRay] = field(default_factory=list)
    pickings: list[Picking] = field(default_factory=list)
    inversion_result: InversionResult | None = None

    @property
    def ray_paths(self):
        """traced ray から RayPath 一覧だけを取り出します。"""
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
        """workflow 実行に必要な settings と port 実装を受け取ります。"""
        self.settings = settings
        self.earth_model_port = earth_model_port
        self.sources_port = sources_port
        self.receivers_port = receivers_port
        self.result_presenter = result_presenter
        self._latest_result: TomographyResult | None = None

    def load_inputs(self) -> LoadedInputs:
        """port 経由で tracing / inversion に必要な入力をロードします。"""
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
        """ロード済み入力から ray tracing 用 service を組み立てます。"""
        return RayTracingService(
            earth_model=inputs.earth_model,
            ray_solver=None,
            sources=[source.location for source in inputs.sources],
            receivers=[receiver.location for receiver in inputs.receivers],
            settings=self.settings,
        )

    def build_inversion_service(self) -> InversionService:
        """settings に従って inversion service を組み立てます。"""
        return InversionService(settings=self.settings)

    def run(self) -> TomographyResult:
        """現在実装済みの tracing / inversion workflow を順に実行します。

        関数の目的:
            入力ロード、picking 単位の ray tracing、必要に応じた inversion を直列に実行します。

        Returns:
            TomographyResult: 実行結果をまとめた DTO を返します。
        """
        inputs = self.load_inputs()

        traced_rays: list[TracedRay] = []
        if self.settings.enable_ray_tracing:
            ray_tracing_service = self.build_ray_tracing_service(inputs)

            source_by_id = {source.identifier: source.location for source in inputs.sources}
            receiver_by_id = {receiver.identifier: receiver.location for receiver in inputs.receivers}
            for picking in inputs.pickings:
                if picking.source_id not in source_by_id:
                    print(f"Unknown source_id in picking: {picking.source_id}")
                if picking.receiver_id not in receiver_by_id:
                    print(f"Unknown receiver_id in picking: {picking.receiver_id}")
                ray_path = ray_tracing_service.trace_ray(
                    source=source_by_id[picking.source_id],
                    receiver=receiver_by_id[picking.receiver_id],
                    phase=picking.phase,
                    observed_travel_time=picking.travel_time,
                )
                traced_rays.append(
                    TracedRay(
                        source_id=picking.source_id,
                        receiver_id=picking.receiver_id,
                        ray_path=ray_path,
                    )
                )

        inversion_result = None
        if self.settings.solve_velocity or self.settings.solve_hypocenters:
            inversion_service = self.build_inversion_service()
            inversion_result = inversion_service.run(
                traced_rays=traced_rays,
                pickings=inputs.pickings,
                sources=inputs.sources,
                solve_velocity=self.settings.solve_velocity,
                solve_hypocenters=self.settings.solve_hypocenters,
            )

        result = TomographyResult(
            traced_rays=traced_rays,
            pickings=inputs.pickings,
            inversion_result=inversion_result,
        )
        self._latest_result = result
        return result

    def save_results(self, result: TomographyResult | None = None) -> dict[str, Path]:
        """実行結果を presenter へ渡して保存します。

        Args:
            result: 明示保存したい結果です。省略時は直近の `run()` 結果を使います。

        Returns:
            dict[str, Path]: 出力種別ごとの保存先 path を返します。

        Raises:
            ValueError: 保存対象結果または presenter が未設定の場合に送出します。
        """
        target = result or self._latest_result
        if target is None:
            raise ValueError("No tomography result is available to save")
        if self.result_presenter is None:
            raise ValueError("No result presenter is configured")
        return self.result_presenter.present(target, self.settings)
