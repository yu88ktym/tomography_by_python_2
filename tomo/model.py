from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Tuple
import numpy as np

@dataclass
class VelocityModel3D:
    """3D velocity model (e.g., VP or VS) on RectilinearGrid.
    Provides sampling & gradients used by tracer/forward operator.
    Maps VEL1D/VEL3/VEL33 responsibilities.
    """
    grid: RectilinearGrid
    vp: np.ndarray  # shape=(nx,ny,nz)
    vs: Optional[np.ndarray] = None

    def sample(self, x: float, y: float, z: float, phase: Phase) -> float:
        """Trilinear interpolation of velocity at (x,y,z). TODO: implement.
        """
        # Placeholder: nearest neighbor for skeleton
        i, j, k = self.grid.locate_cell(x, y, z)
        if min(i,j,k) < 0:
            raise ValueError("Point outside grid")
        vol = self.vp if phase == Phase.P else (self.vs if self.vs is not None else self.vp)
        return float(vol[i, j, k])

    def gradient(self, x: float, y: float, z: float, phase: Phase) -> Tuple[float, float, float]:
        """Finite-difference gradient ∇v at (x,y,z). TODO: implement.
        """
        return (0.0, 0.0, 0.0)

    def update_from_increment(self, dv: np.ndarray, phase: Phase, clip: float) -> None:
        """Apply additive update dv (same shape as model). Clip by fractional limit.
        TODO: shape checks; optional positivity constraints.
        """
        if phase == Phase.P:
            base = self.vp
        else:
            base = self.vs if self.vs is not None else self.vp
        max_delta = clip * np.maximum(1e-6, np.abs(base))
        base[...] = np.clip(base + dv, base - max_delta, base + max_delta)
