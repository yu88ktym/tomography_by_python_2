from __future__ import annotations

from dataclasses import dataclass

from seismic_tomography.domain.ray_tracing.initial_ray_template_factory import InitialRayTemplateKind


def _normalize_optional_name(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = str(value).strip()
    return normalized or None


def _normalize_optional_phase(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = str(value).strip().upper()
    if not normalized:
        return None
    if normalized not in {"P", "S"}:
        raise ValueError(f"Unsupported required_phase: {value}")
    return normalized


@dataclass(frozen=True, slots=True)
class InitialRayControlRule:
    name: str
    template_kind: InitialRayTemplateKind
    enabled: bool = True
    priority: int = 100
    required_phase: str | None = None
    required_discontinuity_name: str | None = None
    max_source_depth: float | None = None
    target_discontinuity_name: str | None = None
    turning_depth_ratio: float | None = None
    anchor_discontinuity_name: str | None = None

    def __post_init__(self) -> None:
        normalized_name = str(self.name).strip()
        if not normalized_name:
            raise ValueError("Initial ray control name must not be empty")
        object.__setattr__(self, "name", normalized_name)
        object.__setattr__(self, "required_phase", _normalize_optional_phase(self.required_phase))
        object.__setattr__(
            self,
            "required_discontinuity_name",
            _normalize_optional_name(self.required_discontinuity_name),
        )
        normalized_target_discontinuity_name = _normalize_optional_name(self.target_discontinuity_name)
        if normalized_target_discontinuity_name is None:
            normalized_target_discontinuity_name = _normalize_optional_name(self.anchor_discontinuity_name)
        object.__setattr__(self, "target_discontinuity_name", normalized_target_discontinuity_name)
        object.__setattr__(
            self,
            "anchor_discontinuity_name",
            normalized_target_discontinuity_name,
        )
        object.__setattr__(self, "priority", int(self.priority))
        if self.max_source_depth is not None:
            max_source_depth = float(self.max_source_depth)
            if max_source_depth <= 0.0:
                raise ValueError("max_source_depth must be positive when provided")
            object.__setattr__(self, "max_source_depth", max_source_depth)
