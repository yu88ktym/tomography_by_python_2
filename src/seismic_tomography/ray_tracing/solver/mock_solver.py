from typing import Protocol

from seismic_tomography.domain.picks_raypath import RayPath
from seismic_tomography.domain.geomodel import Geomodel
from seismic_tomography.domain.ray_tracing_result import RayTracingResult

class MockSolver:
    def solve(self, raypath: RayPath, geomodel: Geomodel) -> RayTracingResult:
        return RayTracingResult(True, raypath=raypath)
