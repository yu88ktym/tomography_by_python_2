from domain.raypath import RayPath, RayPathes
from domain.earthquake_pick import Earthquakes, Pickings
from domain.observation import Observations

def make_raypathes(earthquakes: Earthquakes, pickings: Pickings, observations: Observations) -> RayPathes:
    earthquake = earthquakes.earthquakes[0]
    picking = pickings.pickings[0]
    observation = observations.observations[0]
    return RayPathes(
        [
            RayPath(
                earthquake=earthquake,
                picking=picking,
                observation=observation
            )
        ]
        
    )
