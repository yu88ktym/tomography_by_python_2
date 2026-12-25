from domain.earthquake_pick import Earthquake, Picking
from domain.observation import Observation

class RayPath:
    """
    ある震源と観測点を結ぶ一つの相を表す
    """
    def __init__(self, earthquake: Earthquake, picking: Picking, observation: Observation):
        self.earthquake = earthquake
        self.observation = observation
        self.picking = picking
        # あるpickingをキーとしたeq, obsの組をセットにしたdictを組む？

class RayPathes:
    def __init__(self, raypath: list[RayPath]):
        self.raypath = raypath
    def __iter__(self):
        return iter(self.raypath)
