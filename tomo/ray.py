from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Iterable, TYPE_CHECKING
import numpy as np

if TYPE_CHECKING:
    from .config import Controls, Phase
    from .model import VelocityModel3D

@dataclass
class RayPath:
    nodes: np.ndarray  # shape=(M,3) xyz
    seg_len: np.ndarray  # shape=(M-1,)
    travel_time: float

    @property
    def M(self) -> int:
        return self.nodes.shape[0]

class PseudoBendingTracer:
    """Pseudo-bending ray tracer with optional Snell's law at interfaces.
    Maps FIND/INIPATH/BEND/SNELL/TRAVEL responsibilities.
    """
    def __init__(self, controls: Controls):
        self.ctrl = controls

    def initial_path(self, src_xyz: np.ndarray, rcv_xyz: np.ndarray) -> RayPath:
        nodes = np.vstack([src_xyz, rcv_xyz])
        seg_len = np.array([np.linalg.norm(rcv_xyz - src_xyz)])
        return RayPath(nodes, seg_len, travel_time=0.0)

    def iterate(self, path: RayPath, model: VelocityModel3D, phase: Phase) -> RayPath:
        """Perform pseudo-bending iterations to minimize travel time.
        TODO: implement middle-point bending with gradient guidance; refine segments.
        """
        return path

    def trace_pair(self, src_xyz: np.ndarray, rcv_xyz: np.ndarray,
                   model: VelocityModel3D, phase: Phase) -> RayPath:
        path = self.initial_path(src_xyz, rcv_xyz)
        path = self.iterate(path, model, phase)
        # TODO: compute travel_time from segment speeds
        return path
