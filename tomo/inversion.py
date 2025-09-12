from __future__ import annotations
from dataclasses import dataclass
from typing import List
import numpy as np

@dataclass
class InversionController:
    controls: Controls
    tracer: PseudoBendingTracer
    forward: TravelTimeForward
    assembler: TTDerivativeAssembler
    regularizer: Regularizer
    solver: LSQRSolver

    def run(self, obs: ObservationSet, model: VelocityModel3D, phase: Phase):
        """High-level inversion loop (velocity only in this skeleton)."""
        rng = np.random.default_rng(self.controls.seed)
        picks = obs.picks

        for it in range(self.controls.nitmax):
            # 1) Trace rays
            rays: List[RayPath] = []
            for pk in picks:
                ev = obs.events[pk.event_id]
                st = obs.stations[pk.station_code]
                # Convert to working Cartesian for skeleton (TODO: consistent frame)
                src = np.array([ev.lat, ev.lon, -ev.dep])
                rcv = np.array([st.lat, st.lon, st.elev])
                rays.append(self.tracer.trace_pair(src, rcv, model, pk.phase))

            # 2) Forward times & residuals
            t_cal = self.forward.compute_times(rays, model, phase)
            t_obs = np.array([pk.t_obs for pk in picks])
            w = np.array([pk.weight for pk in picks])
            resid = w * (t_obs - t_cal)
            rms = float(np.sqrt(np.mean(resid**2))) if resid.size else 0.0
            # Stopping
            if rms < self.controls.rmstop:
                break

            # 3) Build sparse G
            builder = SparseBuilder.with_capacity(m=len(picks), n=model.vp.size)
            for ray in rays:
                idx, val = self.assembler.assemble_ray(ray, model, phase)
                builder.append_row(idx, val)
            G = builder.to_csr()
            b = resid

            # 4) Regularize & solve
            G, b = self.regularizer.augment(G, b, model_size=model.vp.size)
            dx, stats = self.solver.solve(G, b)

            # 5) Update model
            dv = dx.reshape(model.vp.shape)
            model.update_from_increment(dv, phase=phase, clip=self.controls.dvmax)

            # 6) Logging (replace with proper logger)
            print(f"iter={it} rms={rms:.4f} itn={stats['itn']} conda={stats['conda']:.2e}")

        return model
