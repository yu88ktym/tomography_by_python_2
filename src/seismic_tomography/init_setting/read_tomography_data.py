from typing import Protocol

from seismic_tomography.domain.source import Source
from seismic_tomography.domain.picks_raypath import Picking
from seismic_tomography.domain.receiver import Receiver
from seismic_tomography.domain.geomodel import Geomodel

class EarthquakeData(Protocol):
    def read_data(self) -> list[Source]:...

class PickingData(Protocol):
    def read_data(self) -> list[Picking]:...

class ObservationData(Protocol):
    def read_data(self) -> list[Receiver]:...

class GeomodelData(Protocol):
    def read_data(self) -> Geomodel:...


def read_tomography_data(
    earthquakes_reader: EarthquakeData,
    pickings_reader: PickingData,
    observations_reader: ObservationData,
    geomodel_reader: GeomodelData
) -> tuple[list[Source], list[Picking], list[Receiver], Geomodel]:
    return (
        earthquakes_reader.read_data(),
        pickings_reader.read_data(),
        observations_reader.read_data(),
        geomodel_reader.read_data(),
    )
