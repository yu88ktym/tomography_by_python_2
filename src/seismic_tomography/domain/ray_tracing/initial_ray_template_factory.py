from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, cast

import numpy as np
from numpy.typing import NDArray

from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.models import Point3
from seismic_tomography.domain.ray_path import RayPath

Path3 = NDArray[np.float64]
InitialRayTemplateKind = Literal["direct", "turning", "headwave"]


def _as_point3(point: Point3) -> NDArray[np.float64]:
    array = np.asarray(point, dtype=np.float64)
    if array.shape != (3,):
        raise ValueError(f"Expected shape (3,), got {array.shape}")
    if not np.all(np.isfinite(array)):
        raise ValueError("point must contain finite values")
    return array


def _as_path3(path: Path3) -> NDArray[np.float64]:
    array = np.asarray(path, dtype=np.float64)
    if array.ndim != 2 or array.shape[1] != 3:
        raise ValueError(f"Expected shape (N, 3), got {array.shape}")
    if array.shape[0] < 2:
        raise ValueError("initial ray template must contain at least two points")
    if not np.all(np.isfinite(array)):
        raise ValueError("initial ray template points must be finite")
    return array


def _normalize_template_kind(value: str) -> InitialRayTemplateKind:
    normalized = str(value).strip().lower()
    if normalized not in {"direct", "turning", "headwave"}:
        raise ValueError(f"Unsupported initial ray template kind: {value}")
    return cast(InitialRayTemplateKind, normalized)


def _model_max_depth(earth_model: EarthModel, fallback_depth: float) -> float:
    velocity_model_depths = getattr(earth_model.velocity_model, "depths", None)
    if velocity_model_depths is None:
        return float(fallback_depth)
    return float(max(np.max(np.asarray(velocity_model_depths, dtype=np.float64)), fallback_depth))


def _collapse_consecutive_duplicate_points(points: NDArray[np.float64]) -> NDArray[np.float64]:
    if points.shape[0] <= 1:
        return points

    kept_points = [points[0]]
    for point in points[1:]:
        if np.allclose(point, kept_points[-1]):
            continue
        kept_points.append(point)
    return np.asarray(kept_points, dtype=np.float64)


@dataclass(frozen=True, slots=True)
class InitialRayGenerationRule:
    name: str
    template_kind: InitialRayTemplateKind
    enabled: bool = True
    turning_depth_ratio: float | None = None
    anchor_discontinuity_name: str | None = None

    def __post_init__(self) -> None:
        normalized_name = str(self.name).strip()
        if not normalized_name:
            raise ValueError("Initial ray rule name must not be empty")
        object.__setattr__(self, "name", normalized_name)

        normalized_kind = _normalize_template_kind(self.template_kind)
        object.__setattr__(self, "template_kind", normalized_kind)

        if normalized_kind == "turning":
            if self.turning_depth_ratio is None:
                raise ValueError("turning template requires turning_depth_ratio")
            if not 0.0 <= float(self.turning_depth_ratio) <= 1.0:
                raise ValueError("turning_depth_ratio must be between 0.0 and 1.0")
        elif self.turning_depth_ratio is not None:
            raise ValueError("turning_depth_ratio is only valid for turning templates")

        if normalized_kind == "headwave":
            if self.anchor_discontinuity_name is None or not str(self.anchor_discontinuity_name).strip():
                raise ValueError("headwave template requires anchor_discontinuity_name")
            object.__setattr__(self, "anchor_discontinuity_name", str(self.anchor_discontinuity_name).strip())
        elif self.anchor_discontinuity_name is not None:
            raise ValueError("anchor_discontinuity_name is only valid for headwave templates")


@dataclass(frozen=True, slots=True)
class InitialRayTemplate:
    name: str
    template_kind: InitialRayTemplateKind
    anchor_points: Path3

    def __post_init__(self) -> None:
        normalized_name = str(self.name).strip()
        if not normalized_name:
            raise ValueError("Initial ray template name must not be empty")
        object.__setattr__(self, "name", normalized_name)
        object.__setattr__(self, "template_kind", _normalize_template_kind(self.template_kind))
        object.__setattr__(self, "anchor_points", _as_path3(self.anchor_points))

    def to_ray_path(self, phase: str) -> RayPath:
        return RayPath(
            phase=phase,
            receiver=self.anchor_points[0].copy(),
            source=self.anchor_points[-1].copy(),
            ray_path=self.anchor_points.copy(),
        )


class InitialRayTemplateFactory:
    def __init__(self, earth_model: EarthModel):
        self.earth_model = earth_model

    def create_templates(
        self,
        source_point: Point3,
        receiver_point: Point3,
        rules: tuple[InitialRayGenerationRule, ...] | list[InitialRayGenerationRule],
    ) -> list[InitialRayTemplate]:
        source = _as_point3(source_point)
        receiver = _as_point3(receiver_point)

        templates: list[InitialRayTemplate] = []
        for rule in rules:
            if not rule.enabled:
                continue
            templates.append(
                InitialRayTemplate(
                    name=rule.name,
                    template_kind=rule.template_kind,
                    anchor_points=self._build_anchor_points(rule=rule, source=source, receiver=receiver),
                )
            )
        return templates

    def _build_anchor_points(
        self,
        rule: InitialRayGenerationRule,
        source: NDArray[np.float64],
        receiver: NDArray[np.float64],
    ) -> NDArray[np.float64]:
        if rule.template_kind == "direct":
            return np.vstack((receiver, source))
        if rule.template_kind == "turning":
            return self._build_turning_anchor_points(
                source=source,
                receiver=receiver,
                turning_depth_ratio=float(rule.turning_depth_ratio),
            )
        return self._build_headwave_anchor_points(
            source=source,
            receiver=receiver,
            discontinuity_name=str(rule.anchor_discontinuity_name),
        )

    def _build_turning_anchor_points(
        self,
        source: NDArray[np.float64],
        receiver: NDArray[np.float64],
        turning_depth_ratio: float,
    ) -> NDArray[np.float64]:
        deepest_endpoint_depth = float(max(receiver[2], source[2]))
        max_model_depth = _model_max_depth(self.earth_model, deepest_endpoint_depth)
        turning_depth = deepest_endpoint_depth + turning_depth_ratio * (max_model_depth - deepest_endpoint_depth)
        turning_point = np.array(
            [
                0.5 * (receiver[0] + source[0]),
                0.5 * (receiver[1] + source[1]),
                turning_depth,
            ],
            dtype=np.float64,
        )
        return np.vstack((receiver, turning_point, source))

    def _build_headwave_anchor_points(
        self,
        source: NDArray[np.float64],
        receiver: NDArray[np.float64],
        discontinuity_name: str,
    ) -> NDArray[np.float64]:
        receiver_depth = self.earth_model.discontinuity_depth(discontinuity_name, receiver)
        source_depth = self.earth_model.discontinuity_depth(discontinuity_name, source)
        points = np.array(
            [
                receiver,
                [receiver[0], receiver[1], receiver_depth],
                [source[0], source[1], source_depth],
                source,
            ],
            dtype=np.float64,
        )
        return _collapse_consecutive_duplicate_points(points)
