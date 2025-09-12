from __future__ import annotations
from dataclasses import dataclass
import math
from typing import Tuple

@dataclass(frozen=True)
class LatLonDepth:
    lat: float  # degrees
    lon: float  # degrees
    dep: float  # km (positive down)

@dataclass(frozen=True)
class Vec3:
    x: float
    y: float
    z: float

class Geometry:
    """Geodetic / Cartesian helpers; azimuths & distances.
    Maps Fortran CONAZ/AZIN/LENGTH responsibilities.
    """

    @staticmethod
    def llh_to_xyz(p: LatLonDepth) -> Vec3:
        # TODO: choose Earth model; for skeleton just use simple sphere
        R = 6371.0 - p.dep
        lat = math.radians(p.lat)
        lon = math.radians(p.lon)
        return Vec3(R*math.cos(lat)*math.cos(lon),
                    R*math.cos(lat)*math.sin(lon),
                    R*math.sin(lat))

    @staticmethod
    def length(a: Vec3, b: Vec3) -> float:
        return math.sqrt((a.x-b.x)**2 + (a.y-b.y)**2 + (a.z-b.z)**2)
