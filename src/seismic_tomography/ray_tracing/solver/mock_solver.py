from domain.raypath import RayPath
from domain.geomodel import Geomodel
from typing import Protocol

class MockSolver:
    def solve(self, raypath: RayPath, geomodel: Geomodel):
        return True, raypath
