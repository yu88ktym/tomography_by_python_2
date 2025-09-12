from __future__ import annotations
from dataclasses import dataclass
from typing import List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from .config import Phase

@dataclass(frozen=True)
class Station:
    code: str
    lat: float
    lon: float
    elev: float  # km, positive up

@dataclass(frozen=True)
class Event:
    id: str
    origin_time: float  # epoch seconds or relative
    lat: float
    lon: float
    dep: float  # km positive down

@dataclass(frozen=True)
class Pick:
    event_id: str
    station_code: str
    phase: Phase
    t_obs: float
    weight: float = 1.0
    flags: int = 0

class ObservationSet:
    def __init__(self, stations: List[Station], events: List[Event], picks: List[Pick]):
        self.stations = {s.code: s for s in stations}
        self.events = {e.id: e for e in events}
        self.picks = picks

    def apply_ellipticity_correction(self) -> None:
        """Optional: apply ELLIPSE-like correction to observed times. TODO."""
        pass
