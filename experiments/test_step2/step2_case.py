from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

import numpy as np
from numpy.typing import NDArray

from experiments.shared.ray_tracing_case import (
    DiscontinuityCase,
    SolverCaseSettings,
    _as_float,
    _as_mapping,
    _as_point3,
    _as_sequence,
)
from seismic_tomography.domain.earth_model import LayerVelocityAdjustments
from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.ray_tracing import InitialRayGenerationRule

Point3 = NDArray[np.float64]


def _as_float_tuple(values: object, field_name: str) -> tuple[float, ...]:
    if isinstance(values, (str, bytes)) or not isinstance(values, Sequence):
        raise ValueError(f"{field_name} must be a numeric sequence")
    return tuple(_as_float(value, field_name) for value in cast(Sequence[object], values))


def _normalize_phase_name(value: object) -> str:
    candidate = str(value).strip()
    if not candidate:
        raise ValueError("phase must not be empty")
    if candidate.upper() in {"P", "S"}:
        return candidate.upper()
    if candidate.lower() == "pp":
        return "pP"
    raise ValueError(f"Unsupported phase: {value}")


def propagation_phase_for(phase_name: str) -> str:
    normalized = _normalize_phase_name(phase_name)
    if normalized in {"P", "pP"}:
        return "P"
    return "S"


def _parse_layer_adjustments(raw: object, field_name: str) -> LayerVelocityAdjustments:
    if raw is None:
        return LayerVelocityAdjustments()

    payload = _as_mapping(raw, field_name)
    raw_perturbations = _as_mapping(payload.get("perturbations_by_layer", {}), f"{field_name}.perturbations_by_layer")
    perturbations_by_layer: dict[int, dict[str, float] | float] = {}
    for layer_key, perturbation in raw_perturbations.items():
        layer_index = int(str(layer_key).strip())
        if isinstance(perturbation, Mapping):
            perturbation_mapping = _as_mapping(perturbation, f"{field_name}.perturbations_by_layer[{layer_key}]")
            perturbations_by_layer[layer_index] = {
                _normalize_phase_name(phase): _as_float(value, f"{field_name}.perturbations_by_layer[{layer_key}].{phase}")
                for phase, value in perturbation_mapping.items()
            }
        else:
            perturbations_by_layer[layer_index] = _as_float(
                perturbation,
                f"{field_name}.perturbations_by_layer[{layer_key}]",
            )

    max_fraction = _as_float(payload.get("max_fraction", 0.10), f"{field_name}.max_fraction")
    return LayerVelocityAdjustments(perturbations_by_layer=perturbations_by_layer, max_fraction=max_fraction)


@dataclass(frozen=True, slots=True)
class DepthProfileVelocityModelCase:
    depths: tuple[float, ...]
    p_velocities: tuple[float, ...]
    s_velocities: tuple[float, ...]
    layer_adjustments: LayerVelocityAdjustments = field(default_factory=LayerVelocityAdjustments)

    def __post_init__(self) -> None:
        if len(self.depths) < 2:
            raise ValueError("velocity_model.depths must contain at least two samples")
        if len(self.depths) != len(self.p_velocities) or len(self.depths) != len(self.s_velocities):
            raise ValueError("depths, p_velocities, and s_velocities must have the same length")

        depth_array = np.asarray(self.depths, dtype=np.float64)
        p_velocity_array = np.asarray(self.p_velocities, dtype=np.float64)
        s_velocity_array = np.asarray(self.s_velocities, dtype=np.float64)
        if not np.all(np.isfinite(depth_array)):
            raise ValueError("velocity_model.depths must be finite")
        if not np.all(np.diff(depth_array) > 0.0):
            raise ValueError("velocity_model.depths must be strictly increasing")
        if np.any(p_velocity_array <= 0.0) or np.any(s_velocity_array <= 0.0):
            raise ValueError("velocity_model p/s velocities must be positive")

    def build_earth_model(self, discontinuities: tuple[DiscontinuityCase, ...]) -> EarthModel:
        return EarthModel.from_depth_profile(
            depths=self.depths,
            p_velocities=self.p_velocities,
            s_velocities=self.s_velocities,
            discontinuities=tuple(discontinuity.build_surface() for discontinuity in discontinuities),
            layer_adjustments=self.layer_adjustments,
        )

    def as_arrays(self) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
        return (
            np.asarray(self.depths, dtype=np.float64),
            np.asarray(self.p_velocities, dtype=np.float64),
            np.asarray(self.s_velocities, dtype=np.float64),
        )

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> DepthProfileVelocityModelCase:
        return cls(
            depths=_as_float_tuple(raw["depths"], "velocity_model.depths"),
            p_velocities=_as_float_tuple(raw["p_velocities"], "velocity_model.p_velocities"),
            s_velocities=_as_float_tuple(raw["s_velocities"], "velocity_model.s_velocities"),
            layer_adjustments=_parse_layer_adjustments(raw.get("layer_adjustments"), "velocity_model.layer_adjustments"),
        )


@dataclass(frozen=True, slots=True)
class TemplateRuleCase:
    name: str
    template_kind: str
    enabled: bool = True
    target_discontinuity_name: str | None = None
    turning_depth_ratio: float | None = None
    anchor_discontinuity_name: str | None = None
    surface_reflection: bool = False

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("template rule name must not be empty")

    def build_rule(self) -> InitialRayGenerationRule:
        return InitialRayGenerationRule(
            name=self.name,
            template_kind=self.template_kind,
            enabled=self.enabled,
            target_discontinuity_name=self.target_discontinuity_name,
            turning_depth_ratio=self.turning_depth_ratio,
            anchor_discontinuity_name=self.anchor_discontinuity_name,
            surface_reflection=self.surface_reflection,
        )

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object], index: int) -> TemplateRuleCase:
        enabled_raw = raw.get("enabled", True)
        if not isinstance(enabled_raw, bool):
            raise ValueError("template_rules.enabled must be a boolean")
        turning_depth_ratio_raw = raw.get("turning_depth_ratio")
        target_discontinuity_name_raw = raw.get("target_discontinuity_name", raw.get("anchor_discontinuity_name"))
        surface_reflection_raw = raw.get("surface_reflection", False)
        if not isinstance(surface_reflection_raw, bool):
            raise ValueError("template_rules.surface_reflection must be a boolean")
        return cls(
            name=str(raw.get("name", f"template_rule_{index + 1}")).strip(),
            template_kind=str(raw["template_kind"]).strip(),
            enabled=enabled_raw,
            target_discontinuity_name=(
                None if target_discontinuity_name_raw is None else str(target_discontinuity_name_raw).strip()
            ),
            turning_depth_ratio=(
                None if turning_depth_ratio_raw is None else _as_float(turning_depth_ratio_raw, "template_rules.turning_depth_ratio")
            ),
            anchor_discontinuity_name=(
                None if target_discontinuity_name_raw is None else str(target_discontinuity_name_raw).strip()
            ),
            surface_reflection=surface_reflection_raw,
        )


@dataclass(frozen=True, slots=True)
class Step2Case:
    case_id: str
    phase: str
    source: Point3
    receiver: Point3
    velocity_model: DepthProfileVelocityModelCase
    discontinuities: tuple[DiscontinuityCase, ...]
    template_rules: tuple[TemplateRuleCase, ...]
    observed_travel_time: float | None = None
    solver: SolverCaseSettings = field(default_factory=SolverCaseSettings)

    def __post_init__(self) -> None:
        if not self.case_id.strip():
            raise ValueError("case_id must not be empty")
        if self.source.shape != (3,) or self.receiver.shape != (3,):
            raise ValueError("source and receiver must be 3-D points")
        if len(self.template_rules) == 0:
            raise ValueError("template_rules must not be empty")
        if self.observed_travel_time is not None and (
            not np.isfinite(self.observed_travel_time) or self.observed_travel_time <= 0.0
        ):
            raise ValueError("observed_travel_time must be positive when provided")

    @property
    def propagation_phase(self) -> str:
        return propagation_phase_for(self.phase)

    def build_earth_model(self) -> EarthModel:
        return self.velocity_model.build_earth_model(self.discontinuities)

    def build_generation_rules(self) -> tuple[InitialRayGenerationRule, ...]:
        return tuple(rule.build_rule() for rule in self.template_rules)

    @property
    def velocity_profile_arrays(self) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
        earth_model = self.build_earth_model()
        raw_depths, _, _ = self.velocity_model.as_arrays()
        horizontal_point = 0.5 * (self.receiver[:2] + self.source[:2])
        discontinuities_by_depth = {
            float(discontinuity.depth): discontinuity.name
            for discontinuity in self.discontinuities
        }

        display_depths: list[float] = []
        p_display: list[float] = []
        s_display: list[float] = []
        for depth in raw_depths:
            discontinuity_name = discontinuities_by_depth.get(float(depth))
            if discontinuity_name is None:
                point = np.array([horizontal_point[0], horizontal_point[1], depth], dtype=np.float64)
                display_depths.append(float(depth))
                p_display.append(float(earth_model.velocity_at(point, "P")))
                s_display.append(float(earth_model.velocity_at(point, "S")))
                continue

            boundary_point = np.array([horizontal_point[0], horizontal_point[1], depth], dtype=np.float64)
            p_above, p_below = earth_model.velocity_across_discontinuity(discontinuity_name, boundary_point, "P")
            s_above, s_below = earth_model.velocity_across_discontinuity(discontinuity_name, boundary_point, "S")
            display_depths.extend((float(depth), float(depth)))
            p_display.extend((float(p_above), float(p_below)))
            s_display.extend((float(s_above), float(s_below)))

        return (
            np.asarray(display_depths, dtype=np.float64),
            np.asarray(p_display, dtype=np.float64),
            np.asarray(s_display, dtype=np.float64),
        )

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> Step2Case:
        velocity_model_raw = _as_mapping(raw["velocity_model"], "velocity_model")
        raw_discontinuities = _as_sequence(raw.get("discontinuities", ()), "discontinuities")
        discontinuities = tuple(
            DiscontinuityCase.from_mapping(_as_mapping(discontinuity, "discontinuities"), index)
            for index, discontinuity in enumerate(raw_discontinuities)
        )
        raw_rules = _as_sequence(raw["template_rules"], "template_rules")
        template_rules = tuple(
            TemplateRuleCase.from_mapping(_as_mapping(rule, "template_rules"), index)
            for index, rule in enumerate(raw_rules)
        )
        solver_raw = raw.get("solver")
        observed_travel_time_raw = raw.get("observed_travel_time")
        return cls(
            case_id=str(raw["case_id"]).strip(),
            phase=_normalize_phase_name(raw["phase"]),
            source=_as_point3(raw["source"], "source"),
            receiver=_as_point3(raw["receiver"], "receiver"),
            velocity_model=DepthProfileVelocityModelCase.from_mapping(velocity_model_raw),
            discontinuities=discontinuities,
            template_rules=template_rules,
            observed_travel_time=(
                None if observed_travel_time_raw is None else _as_float(observed_travel_time_raw, "observed_travel_time")
            ),
            solver=SolverCaseSettings.from_mapping(None if solver_raw is None else _as_mapping(solver_raw, "solver")),
        )


def load_step2_case(json_path: Path) -> Step2Case:
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping):
        raise ValueError("root must be an object")
    return Step2Case.from_mapping(cast(Mapping[str, object], payload))
