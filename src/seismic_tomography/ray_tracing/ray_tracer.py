from domain.raypath import RayPathes
from typing import Protocol
from domain.raypath import RayPath, RayPathes
from domain.geomodel import Geomodel
from domain.ray_tracing_result import RayTracingResult

class RayTracingSolver(Protocol):
    def solve(self, raypath: RayPath, geomodel: Geomodel) -> tuple[bool, RayPath]:...

class RayTracer:
    def __init__(self, raypathes: RayPathes, geomodel: Geomodel, solver: RayTracingSolver):
        self.raypathes = raypathes
        self.geomodel = geomodel
        self.solver = solver
    
    def trace(self) -> RayTracingResult:
        ray_tracing_results = []
        for r in self.raypathes:
            try:
                result = self.solver.solve(r, self.geomodel)
                ray_tracing_results.append(result)  
            except:
                raise # 必ず正常な結果が返るようにする必要がある
        
        return RayTracingResult(ray_tracing_results)
