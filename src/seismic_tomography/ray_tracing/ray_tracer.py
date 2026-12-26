from typing import Protocol

from seismic_tomography.domain.geomodel import Geomodel
from seismic_tomography.domain.ray_tracing_result import RayTracingResult
from seismic_tomography.domain.picks_raypath import RayPath

class RayTracingSolver(Protocol):
    def solve(self, raypath: RayPath, geomodel: Geomodel) -> RayTracingResult:...

class RayTracer:
    def __init__(self, raypathes: list[RayPath], geomodel: Geomodel, solver: RayTracingSolver):
        self.raypathes = raypathes
        self.geomodel = geomodel
        self.solver = solver
    
    def trace(self) -> tuple[list[RayTracingResult], list[RayTracingResult]]:
        success_raypath = []
        faild_raypath = []
                
        for r in self.raypathes:
            try:
                result = self.solver.solve(r, self.geomodel)
                if result.success:
                    success_raypath.append(result)
                else:
                    faild_raypath.append(result)
            except:
                raise # 必ず正常な結果が返るようにする必要がある
        
        return (success_raypath, faild_raypath)
