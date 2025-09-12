from __future__ import annotations
from dataclasses import dataclass
from typing import List, Tuple, TYPE_CHECKING
import numpy as np

if TYPE_CHECKING:
    from .ray import RayPath
    from .model import VelocityModel3D
    from .config import Phase
    from .grid import RectilinearGrid

@dataclass
class TravelTimeForward:
    def compute_times(self, rays: List[RayPath], model: VelocityModel3D, phase: Phase) -> np.ndarray:
        """Compute modeled travel times for rays.
        TODO: integrate 1/v along each segment.
        """
        t = np.zeros(len(rays))
        return t

class TTDerivativeAssembler:
    """Assemble sparse sensitivity rows for each ray.
    Maps TTMDER and related routines.
    """
    def __init__(self, grid: RectilinearGrid):
        self.grid = grid

    def assemble_ray(self, ray: RayPath, model: VelocityModel3D, phase: Phase) -> Tuple[np.ndarray, np.ndarray]:
        """Return (indices, values) for one row of G in CSR-like form.
        indices: flat indices into model cells; values: dT/dv contribution.
        TODO: implement line integral and trilinear shape functions.
        """
        return np.array([], dtype=int), np.array([], dtype=float)
