from .source import Source
from .receiver import Receiver

class Picking:
    """
    震源、観測点、観測走時、観測相をもつ。
    """
    
    def __init__(
        self, 
        source_id: str, 
        receiver_id: str, 
        travel_time: float, 
        phase: str
    ):
        self.source_id = source_id
        self.receiver_id = receiver_id
        self.travel_time = travel_time
        self.phase = phase

class RayPath:
    """
    ある震源と観測点を結ぶ一つの波線を表す
    """
    def __init__(self, picking: Picking):
        self.picking = picking

class RayPathes:
    def __init__(self, raypath: list[RayPath]):
        self.raypath = raypath
    def __iter__(self):
        return iter(self.raypath)

def make_raypath(pickings: list[Picking]) -> list[RayPath]:
    picking = pickings[0]
    return [
        RayPath(
            picking=picking,
        )
    ]

