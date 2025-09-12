from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import Optional

class Phase(str, Enum):
    P = "P"
    S = "S"

@dataclass
class Controls:
    # Iteration / stopping
    nitmax: int = 10
    rmstop: float = 0.02
    itmax_lsqr: int = 200
    atol: float = 1e-6
    btol: float = 1e-6
    conlim: float = 1e8

    # Model update
    dvmax: float = 0.1          # max fractional change per iter
    vdamp: float = 0.0          # optional global damping

    # Regularization
    lambda_damp: float = 0.1    # 0 => none
    lambda_smooth: float = 0.0  # optional spatial smoothing

    # Tracer
    max_bend_iter: int = 30
    bend_tol: float = 1e-4
    step_refine: int = 2        # segment refinement factor
    snell_max_iter: int = 10

    # Misc
    seed: Optional[int] = 0
