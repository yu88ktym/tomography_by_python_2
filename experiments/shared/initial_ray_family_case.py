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
    _as_float,
    _as_mapping,
    _as_point3,
    _as_sequence,
    _normalize_phase,
)
from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.ray_tracing import InitialRayGenerationRule

Point3 = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class TemplateRuleCase:
    name: str
    template_kind: str
    enabled: bool = True
    turning_depth_ratio: float | None = None
    anchor_discontinuity_name: str | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("template rule name must not be empty")

    def build_rule(self) -> InitialRayGenerationRule:
        return InitialRayGenerationRule(
            name=self.name,
            template_kind=self.template_kind,
            enabled=self.enabled,
            turning_depth_ratio=self.turning_depth_ratio,
            anchor_discontinuity_name=self.anchor_discontinuity_name,
        )

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object], index: int) -> TemplateRuleCase:
        enabled_raw = raw.get("enabled", True)
        if not isinstance(enabled_raw, bool):
            raise ValueError("template_rules.enabled must be a boolean")

        turning_depth_ratio_raw = raw.get("turning_depth_ratio")
        anchor_discontinuity_name_raw = raw.get("anchor_discontinuity_name")
        return cls(
            name=str(raw.get("name", f"template_rule_{index + 1}")).strip(),
            template_kind=str(raw["template_kind"]).strip(),
            enabled=enabled_raw,
            turning_depth_ratio=(
                None
                if turning_depth_ratio_raw is None
                else _as_float(turning_depth_ratio_raw, "template_rules.turning_depth_ratio")
            ),
            anchor_discontinuity_name=(
                None if anchor_discontinuity_name_raw is None else str(anchor_discontinuity_name_raw).strip()
            ),
        )


@dataclass(frozen=True, slots=True)
class InitialRayFamilyCase:
    case_id: str
    phase: str
    source: Point3
    receiver: Point3
    velocity_layers: tuple[VelocityLayerCase, ...]
    discontinuities: tuple[DiscontinuityCase, ...]
    template_rules: tuple[TemplateRuleCase, ...]

    def __post_init__(self) -> None:
        if not self.case_id.strip():
            raise ValueError("case_id must not be empty")
        if self.source.shape != (3,) or self.receiver.shape != (3,):
            raise ValueError("source and receiver must be 3-D points")
        if len(self.velocity_layers) == 0:
            raise ValueError("velocity_layers must not be empty")
        if len(self.template_rules) == 0:
            raise ValueError("template_rules must not be empty")

    def build_earth_model(self) -> EarthModel:
        depths, p_velocities, s_velocities = self._build_depth_profile_samples()
        return EarthModel.from_depth_profile(
            depths=depths,
            p_velocities=p_velocities,
            s_velocities=s_velocities,
            discontinuities=tuple(discontinuity.build_surface() for discontinuity in self.discontinuities),
        )

    def build_generation_rules(self) -> tuple[InitialRayGenerationRule, ...]:
        return tuple(rule.build_rule() for rule in self.template_rules)

    def _build_depth_profile_samples(self) -> tuple[list[float], list[float], list[float]]:
        self._validate_layer_sequence()
        if len(self.velocity_layers) == 1:
            layer = self.velocity_layers[0]
            return [layer.depth_top, layer.depth_bottom], [layer.vp, layer.vp], [layer.vs, layer.vs]

        min_thickness = min(layer.depth_bottom - layer.depth_top for layer in self.velocity_layers)
        epsilon = min(1.0e-2, min_thickness * 1.0e-3)
        epsilon = max(epsilon, 1.0e-6)

        first_layer = self.velocity_layers[0]
        depths = [first_layer.depth_top]
        p_velocities = [first_layer.vp]
        s_velocities = [first_layer.vs]

        for layer_index, layer in enumerate(self.velocity_layers[:-1]):
            next_layer = self.velocity_layers[layer_index + 1]
            boundary_depth = layer.depth_bottom
            depths.extend([boundary_depth - epsilon, boundary_depth + epsilon])
            p_velocities.extend([layer.vp, next_layer.vp])
            s_velocities.extend([layer.vs, next_layer.vs])

        final_layer = self.velocity_layers[-1]
        depths.append(final_layer.depth_bottom)
        p_velocities.append(final_layer.vp)
        s_velocities.append(final_layer.vs)
        return depths, p_velocities, s_velocities

    def _validate_layer_sequence(self) -> None:
        previous_bottom: float | None = None
        for layer in self.velocity_layers:
            if previous_bottom is not None and not np.isclose(previous_bottom, layer.depth_top):
                raise ValueError("velocity layers must be contiguous")
            previous_bottom = layer.depth_bottom

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> InitialRayFamilyCase:
        velocity_model_raw = _as_mapping(raw["velocity_model"], "velocity_model")
        raw_layers = _as_sequence(velocity_model_raw["layers"], "velocity_model.layers")
        velocity_layers = tuple(
            VelocityLayerCase.from_mapping(_as_mapping(layer, "velocity_model.layers")) for layer in raw_layers
        )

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

        return cls(
            case_id=str(raw["case_id"]).strip(),
            phase=_normalize_phase(raw["phase"]),
            source=_as_point3(raw["source"], "source"),
            receiver=_as_point3(raw["receiver"], "receiver"),
            velocity_layers=velocity_layers,
            discontinuities=discontinuities,
            template_rules=template_rules,
        )


def load_initial_ray_family_case(json_path: Path) -> InitialRayFamilyCase:
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping):
        raise ValueError("root must be an object")
    return InitialRayFamilyCase.from_mapping(cast(Mapping[str, object], payload))


def load_initial_ray_family_cases(case_directory: Path) -> tuple[InitialRayFamilyCase, ...]:
    return tuple(load_initial_ray_family_case(case_path) for case_path in sorted(case_directory.glob("*.json")))
