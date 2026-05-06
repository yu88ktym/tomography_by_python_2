from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import numpy as np
from numpy.typing import NDArray

from seismic_tomography.domain.earth_model.earth_model import EarthModel

Point3 = NDArray[np.float64]
DEFAULT_SIMULATION_PARAMETERS_JSON_PATH = Path(__file__).with_name("pseudo_bending_simulation_parameters.json")


def _as_float(value: object, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be numeric")
    return float(value)


def _as_float_tuple(values: object, field_name: str) -> tuple[float, ...]:
    if isinstance(values, (str, bytes)) or not isinstance(values, Sequence):
        raise ValueError(f"{field_name} must be a numeric sequence")
    return tuple(_as_float(value, field_name) for value in cast(Sequence[object], values))


@dataclass(frozen=True, slots=True)
class LayeredVelocityModelParameters:
    """1D 深さ速度構造を定義するパラメータです."""

    depths: tuple[float, ...]
    p_velocities: tuple[float, ...]
    s_velocities: tuple[float, ...]

    def __post_init__(self) -> None:
        if not self.depths:
            raise ValueError("depths must not be empty")
        if len(self.depths) != len(self.p_velocities) or len(self.depths) != len(self.s_velocities):
            raise ValueError("depths, p_velocities, and s_velocities must have the same length")

    def build_earth_model(self) -> EarthModel:
        return EarthModel.from_depth_profile(
            depths=list(self.depths),
            p_velocities=list(self.p_velocities),
            s_velocities=list(self.s_velocities),
        )

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> LayeredVelocityModelParameters:
        return cls(
            depths=_as_float_tuple(raw["depths"], "depths"),
            p_velocities=_as_float_tuple(raw["p_velocities"], "p_velocities"),
            s_velocities=_as_float_tuple(raw["s_velocities"], "s_velocities"),
        )


@dataclass(frozen=True, slots=True)
class PseudoBendingSimulationParameters:
    """1 組の震源・観測点と 1D 速度構造をまとめたシミュレーション条件です."""

    name: str
    source_depth_km: float
    horizontal_distance_to_depth_ratio: float
    velocity_model: LayeredVelocityModelParameters

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("name must not be empty")
        if self.source_depth_km <= 0.0:
            raise ValueError("source_depth_km must be positive")
        if self.horizontal_distance_to_depth_ratio <= 0.0:
            raise ValueError("horizontal_distance_to_depth_ratio must be positive")

    @property
    def horizontal_distance_km(self) -> float:
        return self.horizontal_distance_to_depth_ratio * self.source_depth_km

    def build_earth_model(self) -> EarthModel:
        return self.velocity_model.build_earth_model()

    def build_endpoints(self) -> tuple[Point3, Point3]:
        receiver = np.array([0.0, 0.0, 0.0], dtype=np.float64)
        source = np.array([self.horizontal_distance_km, 0.0, self.source_depth_km], dtype=np.float64)
        return receiver, source

    @classmethod
    def from_mapping(
        cls,
        raw: Mapping[str, object],
        *,
        default_velocity_model: LayeredVelocityModelParameters | None = None,
    ) -> PseudoBendingSimulationParameters:
        velocity_model_raw = raw.get("velocity_model")
        if velocity_model_raw is None:
            if default_velocity_model is None:
                raise ValueError("velocity_model is required when no default_velocity_model is provided")
            velocity_model = default_velocity_model
        else:
            if not isinstance(velocity_model_raw, Mapping):
                raise ValueError("velocity_model must be an object")
            velocity_model = LayeredVelocityModelParameters.from_mapping(velocity_model_raw)

        return cls(
            name=str(raw["name"]).strip(),
            source_depth_km=_as_float(raw["source_depth_km"], "source_depth_km"),
            horizontal_distance_to_depth_ratio=_as_float(
                raw["horizontal_distance_to_depth_ratio"],
                "horizontal_distance_to_depth_ratio",
            ),
            velocity_model=velocity_model,
        )


def load_pseudo_bending_simulation_parameters(
    json_path: Path | None = None,
) -> tuple[PseudoBendingSimulationParameters, ...]:
    """JSON ファイルから複数のシミュレーション条件を読み込みます."""
    resolved_json_path = DEFAULT_SIMULATION_PARAMETERS_JSON_PATH if json_path is None else json_path
    payload = json.loads(resolved_json_path.read_text(encoding="utf-8"))

    default_velocity_model: LayeredVelocityModelParameters | None = None
    if isinstance(payload, Mapping):
        raw_default_velocity_model = payload.get("default_velocity_model")
        if raw_default_velocity_model is not None:
            if not isinstance(raw_default_velocity_model, Mapping):
                raise ValueError("default_velocity_model must be an object")
            default_velocity_model = LayeredVelocityModelParameters.from_mapping(raw_default_velocity_model)
        raw_simulation_parameters = payload.get("simulation_parameters")
    elif isinstance(payload, list):
        raw_simulation_parameters = payload
    else:
        raise ValueError("simulation parameters JSON must be an object or a list")

    if not isinstance(raw_simulation_parameters, list):
        raise ValueError("simulation_parameters must be a list")

    return tuple(
        PseudoBendingSimulationParameters.from_mapping(
            raw_simulation_parameter,
            default_velocity_model=default_velocity_model,
        )
        for raw_simulation_parameter in raw_simulation_parameters
    )


def build_default_pseudo_bending_simulation_parameters() -> tuple[PseudoBendingSimulationParameters, ...]:
    """visualizer が既定で読み込む複数のシミュレーション条件を返します."""
    return load_pseudo_bending_simulation_parameters()
