from domain.raypath import RayPath

class RayTracingResult:
    def __init__(self, results: list[tuple[bool, RayPath]]):
        self.results = results

    def __repr__(self)->str:
        return str(self.results)
