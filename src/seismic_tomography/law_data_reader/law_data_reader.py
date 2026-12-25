from seismic_tomography.domain.earthquake_pick import Earthquakes, Earthquake, Picking, Pickings
from domain.observation import Observations, Observation
from domain.geomodel import Geomodel

class EarthquakesMockReader():
    def __init__(self) -> None:
        pass
    def read_data(self) -> Earthquakes:
        return Earthquakes(
            [
                Earthquake() # 実際のダミー地震の定義を記載する。
            ]
        )

class PickingMockReader():
    def __init__(self) -> None:
        pass
    def read_data(self) -> Pickings:
        return Pickings(
            [
                Picking() # 実際のダミー相の定義を記載する。
            ]
        )

class ObservationsMockReader():
    def __init__(self) -> None:
        pass
    def read_data(self) -> Observations:
        return Observations(
            [
                Observation() # 実際のダミー観測点の定義を記載する。
            ]
        )

class GeomodelMockReader():
    def __init__(self) -> None:
        pass
    def read_data(self) -> Geomodel:
        return Geomodel()
