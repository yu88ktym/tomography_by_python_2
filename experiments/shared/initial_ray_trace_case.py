from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import numpy as np

from experiments.shared.initial_ray_family_case import InitialRayFamilyCase
from experiments.shared.ray_tracing_case import SolverCaseSettings, _as_float, _as_mapping


@dataclass(frozen=True, slots=True)
class InitialRayTraceCase(InitialRayFamilyCase):
    observed_travel_time: float
    solver: SolverCaseSettings

    def __post_init__(self) -> None:
        InitialRayFamilyCase.__post_init__(self)
        if not np.isfinite(self.observed_travel_time) or self.observed_travel_time <= 0.0:
            raise ValueError("observed_travel_time must be positive")

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> InitialRayTraceCase:
        family_case = InitialRayFamilyCase.from_mapping(raw)
        solver_raw = raw.get("solver")
        return cls(
            case_id=family_case.case_id,
            phase=family_case.phase,
            source=family_case.source,
            receiver=family_case.receiver,
            velocity_layers=family_case.velocity_layers,
            discontinuities=family_case.discontinuities,
            template_rules=family_case.template_rules,
            observed_travel_time=_as_float(raw["observed_travel_time"], "observed_travel_time"),
            solver=SolverCaseSettings.from_mapping(None if solver_raw is None else _as_mapping(solver_raw, "solver")),
        )


def load_initial_ray_trace_case(json_path: Path) -> InitialRayTraceCase:
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping):
        raise ValueError("root must be an object")
    return InitialRayTraceCase.from_mapping(cast(Mapping[str, object], payload))
