from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import numpy as np
from numpy.typing import NDArray

from seismic_tomography.domain.earth_model.earth_model import EarthModel, FixedDepthDiscontinuity
from seismic_tomography.domain.earth_model.velocity_models import PiecewiseConstantLayeredVelocityModel
from seismic_tomography.domain.ray_tracing.ray_tracing_factory import PseudoBendingAndSnellRayTracingFactory
from seismic_tomography.settings import (
    THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE,
    normalize_ray_tracing_convergence_mode,
)

Point3 = NDArray[np.float64]


def _as_float(value: object, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be numeric")
    return float(value)


def _as_int(value: object, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")
    return int(value)


def _as_mapping(value: object, field_name: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{field_name} must be an object")
    return cast(Mapping[str, object], value)


def _as_sequence(value: object, field_name: str) -> Sequence[object]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise ValueError(f"{field_name} must be a sequence")
    return cast(Sequence[object], value)


def _as_point3(value: object, field_name: str) -> Point3:
    raw = _as_mapping(value, field_name)
    point = np.array(
        [
            _as_float(raw["colatitude"], f"{field_name}.colatitude"),
            _as_float(raw["longitude"], f"{field_name}.longitude"),
            _as_float(raw["depth"], f"{field_name}.depth"),
        ],
        dtype=np.float64,
    )
    if not np.all(np.isfinite(point)):
        raise ValueError(f"{field_name} must contain finite values")
    return point


def _normalize_phase(value: object) -> str:
    normalized = str(value).strip().upper()
    if normalized not in {"P", "S"}:
        raise ValueError(f"Unsupported phase: {value}")
    return normalized


@dataclass(frozen=True, slots=True)
class VelocityLayerCase:
    depth_top: float
    depth_bottom: float
    vp: float
    vs: float

    def __post_init__(self) -> None:
        if not np.isfinite(self.depth_top) or not np.isfinite(self.depth_bottom):
            raise ValueError("layer depths must be finite")
        if self.depth_bottom <= self.depth_top:
            raise ValueError("depth_bottom must be greater than depth_top")
        if self.vp <= 0.0 or self.vs <= 0.0:
            raise ValueError("layer velocities must be positive")

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> VelocityLayerCase:
        return cls(
            depth_top=_as_float(raw["depth_top"], "velocity_model.layers.depth_top"),
            depth_bottom=_as_float(raw["depth_bottom"], "velocity_model.layers.depth_bottom"),
            vp=_as_float(raw["vp"], "velocity_model.layers.vp"),
            vs=_as_float(raw["vs"], "velocity_model.layers.vs"),
        )


@dataclass(frozen=True, slots=True)
class DiscontinuityCase:
    name: str
    depth: float

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("discontinuity name must not be empty")
        if not np.isfinite(self.depth) or self.depth <= 0.0:
            raise ValueError("discontinuity depth must be positive")

    def build_surface(self) -> FixedDepthDiscontinuity:
        return FixedDepthDiscontinuity(name=self.name, depth=self.depth)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object], index: int) -> DiscontinuityCase:
        return cls(
            name=str(raw.get("name", f"discontinuity_{index + 1}")).strip(),
            depth=_as_float(raw["depth"], "discontinuities.depth"),
        )


@dataclass(frozen=True, slots=True)
class SolverCaseSettings:
    max_iterations: int = 8
    update_scale_start: float = 1.2
    update_scale_end: float = 1.0
    convergence_tolerance: float = 5.0e-3
    ray_tracing_convergence_mode: str = THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE
    initial_turning_depth_ratio: float = 0.6
    max_point_count: int = 256
    pseudo_bending_epsilon: float = 1.0e-12
    pseudo_bending_fixed_point_steps: int = 3
    topology_violation_streak_limit: int = 3
    min_subdividable_segment_length_km: float = 5.0e-4
    boundary_source_split_distance_km: float = 5.0e-4

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "ray_tracing_convergence_mode",
            normalize_ray_tracing_convergence_mode(self.ray_tracing_convergence_mode),
        )

    def build_factory(self, earth_model: EarthModel) -> PseudoBendingAndSnellRayTracingFactory:
        return PseudoBendingAndSnellRayTracingFactory(
            earth_model=earth_model,
            max_iterations=self.max_iterations,
            update_scale_start=self.update_scale_start,
            update_scale_end=self.update_scale_end,
            convergence_tolerance=self.convergence_tolerance,
            ray_tracing_convergence_mode=self.ray_tracing_convergence_mode,
            initial_turning_depth_ratio=self.initial_turning_depth_ratio,
            max_point_count=self.max_point_count,
            pseudo_bending_epsilon=self.pseudo_bending_epsilon,
            pseudo_bending_fixed_point_steps=self.pseudo_bending_fixed_point_steps,
            topology_violation_streak_limit=self.topology_violation_streak_limit,
            min_subdividable_segment_length_km=self.min_subdividable_segment_length_km,
        )

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object] | None) -> SolverCaseSettings:
        if raw is None:
            return cls()
        defaults = cls()
        return cls(
            max_iterations=_as_int(raw.get("max_iterations", defaults.max_iterations), "solver.max_iterations"),
            update_scale_start=_as_float(raw.get("update_scale_start", defaults.update_scale_start), "solver.update_scale_start"),
            update_scale_end=_as_float(raw.get("update_scale_end", defaults.update_scale_end), "solver.update_scale_end"),
            convergence_tolerance=_as_float(
                raw.get("convergence_tolerance", defaults.convergence_tolerance),
                "solver.convergence_tolerance",
            ),
            ray_tracing_convergence_mode=normalize_ray_tracing_convergence_mode(
                raw.get("ray_tracing_convergence_mode", defaults.ray_tracing_convergence_mode)
            ),
            initial_turning_depth_ratio=_as_float(
                raw.get("initial_turning_depth_ratio", defaults.initial_turning_depth_ratio),
                "solver.initial_turning_depth_ratio",
            ),
            max_point_count=_as_int(raw.get("max_point_count", defaults.max_point_count), "solver.max_point_count"),
            pseudo_bending_epsilon=_as_float(
                raw.get("pseudo_bending_epsilon", defaults.pseudo_bending_epsilon),
                "solver.pseudo_bending_epsilon",
            ),
            pseudo_bending_fixed_point_steps=_as_int(
                raw.get("pseudo_bending_fixed_point_steps", defaults.pseudo_bending_fixed_point_steps),
                "solver.pseudo_bending_fixed_point_steps",
            ),
            topology_violation_streak_limit=_as_int(
                raw.get("topology_violation_streak_limit", defaults.topology_violation_streak_limit),
                "solver.topology_violation_streak_limit",
            ),
            min_subdividable_segment_length_km=_as_float(
                raw.get("min_subdividable_segment_length_km", defaults.min_subdividable_segment_length_km),
                "solver.min_subdividable_segment_length_km",
            ),
            boundary_source_split_distance_km=_as_float(
                raw.get("boundary_source_split_distance_km", defaults.boundary_source_split_distance_km),
                "solver.boundary_source_split_distance_km",
            ),
        )


@dataclass(frozen=True, slots=True)
class RayTracingCase:
    case_id: str
    phase: str
    source: Point3
    receiver: Point3
    velocity_layers: tuple[VelocityLayerCase, ...]
    discontinuities: tuple[DiscontinuityCase, ...]
    observed_travel_time: float
    solver: SolverCaseSettings

    def __post_init__(self) -> None:
        if not self.case_id.strip():
            raise ValueError("case_id must not be empty")
        if self.source.shape != (3,) or self.receiver.shape != (3,):
            raise ValueError("source and receiver must be 3-D points")
        if len(self.velocity_layers) == 0:
            raise ValueError("velocity_layers must not be empty")
        if not np.isfinite(self.observed_travel_time) or self.observed_travel_time <= 0.0:
            raise ValueError("observed_travel_time must be positive")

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
    def from_mapping(cls, raw: Mapping[str, object]) -> RayTracingCase:
        velocity_model_raw = _as_mapping(raw["velocity_model"], "velocity_model")
        raw_layers = _as_sequence(velocity_model_raw["layers"], "velocity_model.layers")
        velocity_layers = tuple(VelocityLayerCase.from_mapping(_as_mapping(layer, "velocity_model.layers")) for layer in raw_layers)

        raw_discontinuities = _as_sequence(raw.get("discontinuities", ()), "discontinuities")
        discontinuities = tuple(
            DiscontinuityCase.from_mapping(_as_mapping(discontinuity, "discontinuities"), index)
            for index, discontinuity in enumerate(raw_discontinuities)
        )

        solver_raw = raw.get("solver")
        return cls(
            case_id=str(raw["case_id"]).strip(),
            phase=_normalize_phase(raw["phase"]),
            source=_as_point3(raw["source"], "source"),
            receiver=_as_point3(raw["receiver"], "receiver"),
            velocity_layers=velocity_layers,
            discontinuities=discontinuities,
            observed_travel_time=_as_float(raw["observed_travel_time"], "observed_travel_time"),
            solver=SolverCaseSettings.from_mapping(None if solver_raw is None else _as_mapping(solver_raw, "solver")),
        )


def load_ray_tracing_case(json_path: Path) -> RayTracingCase:
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    return RayTracingCase.from_mapping(_as_mapping(payload, "root"))


def load_ray_tracing_cases(case_directory: Path) -> tuple[RayTracingCase, ...]:
    return tuple(load_ray_tracing_case(case_path) for case_path in sorted(case_directory.glob("*.json")))
