from seismic_tomography.domain.source import Source
from seismic_tomography.domain.picks_raypath import Picking
from seismic_tomography.domain.receiver import Receiver
from seismic_tomography.domain.geomodel import Geomodel

class EarthquakesMockReader():
    def __init__(self) -> None:
        pass
    def read_data(self) -> list[Source]:
        return [
            Source(
                id = "source-001",
                location=(10,0,0),
            ) # 実際のダミー地震の定義を記載する。
        ]
        
class PickingMockReader():
    def __init__(self) -> None:
        pass
    def read_data(self) -> list[Picking]:
        return [
            Picking(
                source_id="source-001",
                receiver_id="receiver-001",
                travel_time=1.0,
                phase="P"
            )
        ]

class ObservationsMockReader():
    def __init__(self) -> None:
        pass
    def read_data(self) -> list[Receiver]:
        return [
            Receiver(
                id="receiver-001",
                location=(0,0,0)
            )
        ]

class GeomodelMockReader():
    def __init__(self) -> None:
        pass
    def read_data(self) -> Geomodel:
        return Geomodel()
