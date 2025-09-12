from __future__ import annotations
from typing import Tuple, List
import numpy as np

class ModelIO:
    @staticmethod
    def load_initial_model(path: str) -> Tuple[RectilinearGrid, VelocityModel3D]:
        """Parse user format to RectilinearGrid + VelocityModel3D. TODO."""
        raise NotImplementedError

    @staticmethod
    def save_model(path: str, model: VelocityModel3D) -> None:
        """Write model and (optionally) uncertainties/hit counts. TODO."""
        raise NotImplementedError

class ObsIO:
    @staticmethod
    def load_observations(path: str) -> ObservationSet:
        """Load stations, events, picks from text/CSV. TODO."""
        raise NotImplementedError

# --- file: app.py (example runner)
if __name__ == "__main__":
    # Minimal wiring example (PLACEHOLDER DATA)
    from tomo.config import Controls, Phase
    from tomo.grid import RectilinearGrid
    from tomo.model import VelocityModel3D
    from tomo.obs import Station, Event, Pick, ObservationSet
    from tomo.ray import PseudoBendingTracer
    from tomo.forward import TravelTimeForward, TTDerivativeAssembler
    from tomo.linear import Regularizer, LSQRSolver
    from tomo.inversion import InversionController
    import numpy as np

    # 1) Grid & model
    grid = RectilinearGrid(x=[0, 10, 20], y=[0, 10, 20], z=[0, 10, 20])
    vp = np.full((3,3,3), 6.0)
    model = VelocityModel3D(grid=grid, vp=vp)

    # 2) Observations (toy)
    stations = [Station(code="STA", lat=5.0, lon=5.0, elev=0.1)]
    events = [Event(id="E1", origin_time=0.0, lat=2.0, lon=2.0, dep=5.0)]
    picks = [Pick(event_id="E1", station_code="STA", phase=Phase.P, t_obs=1.0, weight=1.0)]
    obs = ObservationSet(stations, events, picks)

    # 3) Components
    ctrl = Controls()
    tracer = PseudoBendingTracer(ctrl)
    forward = TravelTimeForward()
    assembler = TTDerivativeAssembler(grid)
    regularizer = Regularizer(lambda_damp=0.1)
    solver = LSQRSolver(atol=ctrl.atol, btol=ctrl.btol, conlim=ctrl.conlim, itmax=ctrl.itmax_lsqr)

    # 4) Controller
    inv = InversionController(ctrl, tracer, forward, assembler, regularizer, solver)

    # 5) Run (no real math yet)
    model_out = inv.run(obs, model, phase=Phase.P)
    print("Done. Model vp min/max:", model_out.vp.min(), model_out.vp.max())
