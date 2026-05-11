from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import numpy as np
from numpy.typing import NDArray

from experiments.shared.ray_tracing_case import (
    DiscontinuityCase,
    VelocityLayerCase,
    _as_mapping,
    _as_point3,
    _as_sequence,
    _normalize_phase,
)
from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.earth_model.velocity_models import PiecewiseConstantLayeredVelocityModel

Point3 = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class InitialRayControlCase:
    case_id: str
    phase: str
    source: Point3
    receiver: Point3
    velocity_layers: tuple[VelocityLayerCase, ...]
    discontinuities: tuple[DiscontinuityCase, ...]
    control_rows: tuple[Mapping[str, object], ...]

    def __post_init__(self) -> None:
        if not self.case_id.strip():
            raise ValueError("case_id must not be empty")
        if self.source.shape != (3,) or self.receiver.shape != (3,):
            raise ValueError("source and receiver must be 3-D points")
        if len(self.velocity_layers) == 0:
            raise ValueError("velocity_layers must not be empty")

    def build_earth_model(self) -> EarthModel:
        self._validate_layer_sequence()
        return EarthModel(
            velocity_model=PiecewiseConstantLayeredVelocityModel(
                depth_tops=np.asarray([layer.depth_top for layer in self.velocity_layers], dtype=np.float64),
                depth_bottoms=np.asarray([layer.depth_bottom for layer in self.velocity_layers], dtype=np.float64),
                p_velocities=np.asarray([layer.vp for layer in self.velocity_layers], dtype=np.float64),
                s_velocities=np.asarray([layer.vs for layer in self.velocity_layers], dtype=np.float64),
            ),
            discontinuities=tuple(discontinuity.build_surface() for discontinuity in self.discontinuities),
        )

    def _validate_layer_sequence(self) -> None:
        previous_bottom: float | None = None
        for layer in self.velocity_layers:
            if previous_bottom is not None and not np.isclose(previous_bottom, layer.depth_top):
                raise ValueError("velocity layers must be contiguous")
            previous_bottom = layer.depth_bottom

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> "InitialRayControlCase":
        velocity_model_raw = _as_mapping(raw["velocity_model"], "velocity_model")
        raw_layers = _as_sequence(velocity_model_raw["layers"], "velocity_model.layers")
        velocity_layers = tuple(
            VelocityLayerCase.from_mapping(_as_mapping(layer, "velocity_model.layers"))
            for layer in raw_layers
        )
        raw_discontinuities = _as_sequence(raw.get("discontinuities", ()), "discontinuities")
        discontinuities = tuple(
            DiscontinuityCase.from_mapping(_as_mapping(discontinuity, "discontinuities"), index)
            for index, discontinuity in enumerate(raw_discontinuities)
        )
        raw_control_rows = _as_sequence(raw["control_rows"], "control_rows")
        control_rows = tuple(_as_mapping(row, "control_rows") for row in raw_control_rows)
        return cls(
            case_id=str(raw["case_id"]).strip(),
            phase=_normalize_phase(raw["phase"]),
            source=_as_point3(raw["source"], "source"),
            receiver=_as_point3(raw["receiver"], "receiver"),
            velocity_layers=velocity_layers,
            discontinuities=discontinuities,
            control_rows=control_rows,
        )


def load_initial_ray_control_case(json_path: Path) -> InitialRayControlCase:
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping):
        raise ValueError("root must be an object")
    return InitialRayControlCase.from_mapping(cast(Mapping[str, object], payload))
