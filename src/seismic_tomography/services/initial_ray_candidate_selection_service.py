from __future__ import annotations

import math
import numpy as np
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from seismic_tomography.domain.ray_path import RayPath
from seismic_tomography.domain.ray_tracing import InitialRayCandidate
from seismic_tomography.domain.ray_tracing.ray_tracing_factory import (
    PseudoBendingIterationDiagnostic,
    copy_ray_path,
)


class SeedRayTracer(Protocol):
    def create_ray_from_seed(
        self,
        initial_ray_path: RayPath,
        observed_travel_time: float | None = None,
    ) -> tuple[RayPath, tuple[PseudoBendingIterationDiagnostic, ...]]:
        ...


@dataclass(frozen=True, slots=True)
class TracedInitialRayCandidate:
    name: str
    template_kind: str
    initial_ray_path: RayPath
    final_ray_path: RayPath
    diagnostics: tuple[PseudoBendingIterationDiagnostic, ...]
    final_residual: float
    converged: bool
    stop_reason: str | None = None


@dataclass(frozen=True, slots=True)
class InitialRayCandidateSelectionResult:
    traced_candidates: tuple[TracedInitialRayCandidate, ...]
    selected_candidate: TracedInitialRayCandidate


class InitialRayCandidateSelectionService:
    def __init__(self, ray_tracer: SeedRayTracer):
        self.ray_tracer = ray_tracer

    def trace_candidates(
        self,
        candidates: Sequence[InitialRayCandidate],
        observed_travel_time: float,
    ) -> InitialRayCandidateSelectionResult:
        if not candidates:
            raise ValueError("candidates must not be empty")
        if not math.isfinite(float(observed_travel_time)):
            raise ValueError("observed_travel_time must be a finite number")

        traced_candidates: list[TracedInitialRayCandidate] = []
        for candidate in candidates:
            final_ray_path, diagnostics = self.ray_tracer.create_ray_from_seed(
                candidate.seed_ray_path,
                observed_travel_time=float(observed_travel_time),
            )
            last_diagnostic = diagnostics[-1] if diagnostics else None
            if last_diagnostic is not None and np.isfinite(last_diagnostic.objective_residual):
                final_residual = float(last_diagnostic.objective_residual)
            else:
                final_residual = abs(final_ray_path.travel_time - float(observed_travel_time))
            stop_reason = getattr(self.ray_tracer, "last_stop_reason", None)
            traced_candidates.append(
                TracedInitialRayCandidate(
                    name=candidate.name,
                    template_kind=candidate.template_kind,
                    initial_ray_path=copy_ray_path(candidate.seed_ray_path),
                    final_ray_path=copy_ray_path(final_ray_path),
                    diagnostics=tuple(diagnostics),
                    final_residual=final_residual,
                    converged=False if last_diagnostic is None else bool(last_diagnostic.converged),
                    stop_reason=None if stop_reason is None else str(stop_reason),
                )
            )

        traced_candidate_tuple = tuple(traced_candidates)
        selected_candidate = min(
            traced_candidate_tuple,
            key=lambda candidate: (
                candidate.final_residual,
                0 if candidate.converged else 1,
                candidate.final_ray_path.N,
                candidate.name,
            ),
        )
        return InitialRayCandidateSelectionResult(
            traced_candidates=traced_candidate_tuple,
            selected_candidate=selected_candidate,
        )
