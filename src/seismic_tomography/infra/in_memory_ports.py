from __future__ import annotations

from dataclasses import dataclass, field

from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.models import Picking, Receiver, Source


@dataclass(slots=True)
class InMemoryEarthModelPort:
    """テストや demo 実行向けの EarthModel adapter です."""

    earth_model: EarthModel

    def read_earth_model(self) -> EarthModel:
        return self.earth_model


@dataclass(slots=True)
class InMemorySourcesPort:
    """震源と pickings をメモリ上から返す adapter です."""

    sources: list[Source] = field(default_factory=list)
    pickings: list[Picking] = field(default_factory=list)

    def read_sources_and_pickings(self) -> tuple[list[Source], list[Picking]]:
        return (list(self.sources), list(self.pickings))


@dataclass(slots=True)
class InMemoryReceiversPort:
    """観測点をメモリ上から返す adapter です."""

    receivers: list[Receiver] = field(default_factory=list)

    def read_receivers(self) -> list[Receiver]:
        return list(self.receivers)
