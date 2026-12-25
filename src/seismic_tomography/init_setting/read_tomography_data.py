from typing import Protocol

from seismic_tomography.domain.earthquake_pick import Earthquakes, Pickings
from domain.observation import Observations
from domain.geomodel import Geomodel

class EarthquakeData(Protocol):
    def read_data(self) -> Earthquakes:...

class PickingData(Protocol):
    def read_data(self) -> Pickings:...

class ObservationData(Protocol):
    def read_data(self) -> Observations:...

class GeomodelData(Protocol):
    def read_data(self) -> Geomodel:...


def read_tomography_data(
    earthquakes_reader: EarthquakeData,
    pickings_reader: PickingData,
    observations_reader: ObservationData,
    geomodel_reader: GeomodelData
) -> tuple[Earthquakes, Pickings, Observations, Geomodel]:
    return (
        earthquakes_reader.read_data(),
        pickings_reader.read_data(),
        observations_reader.read_data(),
        geomodel_reader.read_data(),
    )
