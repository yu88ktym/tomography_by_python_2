from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from seismic_tomography.domain.ray_path import RayPath
from seismic_tomography.domain.ray_tracing.initial_ray_template_factory import InitialRayTemplate, InitialRayTemplateKind


@dataclass(frozen=True, slots=True)
class InitialRayCandidate:
    name: str
    template_kind: InitialRayTemplateKind
    seed_ray_path: RayPath

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Initial ray candidate name must not be empty")
        if self.seed_ray_path.N < 2:
            raise ValueError("Initial ray candidate must contain at least two path points")


class InitialRayFamilyBuilder:
    def build_candidates(
        self,
        templates: Sequence[InitialRayTemplate],
        phase: str,
    ) -> list[InitialRayCandidate]:
        return [
            InitialRayCandidate(
                name=template.name,
                template_kind=template.template_kind,
                seed_ray_path=template.to_ray_path(phase),
            )
            for template in templates
        ]
