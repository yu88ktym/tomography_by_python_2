from __future__ import annotations
from dataclasses import dataclass
from typing import Sequence, Tuple

@dataclass
class RectilinearGrid:
    """Rectilinear grid with monotonic axes (x, y, z) in km or Cartesian.
    Maps /GRINET/ and related utilities.
    """
    x: Sequence[float]
    y: Sequence[float]
    z: Sequence[float]

    def shape(self) -> Tuple[int, int, int]:
        return (len(self.x), len(self.y), len(self.z))

    def locate_cell(self, px: float, py: float, pz: float) -> Tuple[int, int, int]:
        """Return (i,j,k) index of cell containing the point (nearest lower indices).
        TODO: bounds checks; binary search for speed.
        """
        def idx(ax, v):
            for i in range(len(ax)-1):
                if ax[i] <= v <= ax[i+1]:
                    return i
            return -1
        return idx(self.x, px), idx(self.y, py), idx(self.z, pz)
