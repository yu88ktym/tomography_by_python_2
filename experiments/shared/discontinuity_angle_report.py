from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from seismic_tomography.domain.ray_path import RayPath
from seismic_tomography.domain.ray_tracing.ray_tracing_factory import PseudoBendingIterationDiagnostic

Path3 = NDArray[np.float64]


class DiscontinuityLike(Protocol):
    name: str
    depth: float


@dataclass(frozen=True, slots=True)
class DiscontinuityAngleMeasurement:
    iteration_label: str
    point_label: str
    depth: float
    incident_angle_deg: float
    refracted_angle_deg: float
    reflected_angle_deg: float


def build_discontinuity_angle_measurements(
    discontinuities: Sequence[DiscontinuityLike],
    fixed_boundary_ray_path: RayPath,
    diagnostics: Sequence[PseudoBendingIterationDiagnostic],
) -> tuple[DiscontinuityAngleMeasurement, ...]:
    measurements: list[DiscontinuityAngleMeasurement] = []
    measurements.extend(_measure_path("iter0", fixed_boundary_ray_path.ray_path, discontinuities))
    for diagnostic in diagnostics:
        measurements.extend(_measure_path(f"iter{diagnostic.iteration}", diagnostic.ray_path, discontinuities))
    return tuple(measurements)


def build_discontinuity_angle_report_lines(
    discontinuities: Sequence[DiscontinuityLike],
    fixed_boundary_ray_path: RayPath,
    diagnostics: Sequence[PseudoBendingIterationDiagnostic],
) -> tuple[str, ...]:
    measurements = build_discontinuity_angle_measurements(
        discontinuities=discontinuities,
        fixed_boundary_ray_path=fixed_boundary_ray_path,
        diagnostics=diagnostics,
    )
    if not measurements:
        return ("boundary-angle history [deg]: none",)

    lines = ["boundary-angle history [deg]"]
    for measurement in measurements:
        lines.append(f"  {measurement.iteration_label} {measurement.point_label}@{measurement.depth:.1f}km")
        lines.append(
            (
                f"    inc={measurement.incident_angle_deg:.2f}  "
                f"refr={measurement.refracted_angle_deg:.2f}  "
                f"refl={measurement.reflected_angle_deg:.2f}"
            )
        )
    return tuple(lines)


def _measure_path(
    iteration_label: str,
    path: Path3,
    discontinuities: Sequence[DiscontinuityLike],
) -> tuple[DiscontinuityAngleMeasurement, ...]:
    if path.shape[0] < 3 or not discontinuities:
        return ()

    measurements: list[DiscontinuityAngleMeasurement] = []
    occurrence_count_by_name: dict[str, int] = defaultdict(int)
    for boundary_index in range(1, path.shape[0] - 1):
        boundary_point = path[boundary_index]
        discontinuity = _match_discontinuity(float(boundary_point[2]), discontinuities)
        if discontinuity is None:
            continue

        previous_depth = float(path[boundary_index - 1, 2])
        next_depth = float(path[boundary_index + 1, 2])
        if not _straddles_discontinuity(previous_depth, next_depth, discontinuity.depth):
            continue

        occurrence_count_by_name[discontinuity.name] += 1
        occurrence_index = occurrence_count_by_name[discontinuity.name]
        point_label = (
            discontinuity.name
            if occurrence_index == 1
            else f"{discontinuity.name}#{occurrence_index}"
        )

        # RayPath は receiver -> source 順で保持しているため、
        # source 側セグメントを incident、receiver 側セグメントを refracted として読む。
        incident_vector = boundary_point - path[boundary_index + 1]
        refracted_vector = path[boundary_index - 1] - boundary_point
        incident_angle = _angle_from_interface_normal(incident_vector)
        refracted_angle = _angle_from_interface_normal(refracted_vector)

        measurements.append(
            DiscontinuityAngleMeasurement(
                iteration_label=iteration_label,
                point_label=point_label,
                depth=float(discontinuity.depth),
                incident_angle_deg=incident_angle,
                refracted_angle_deg=refracted_angle,
                reflected_angle_deg=incident_angle,
            )
        )

    return tuple(measurements)


def _match_discontinuity(
    point_depth: float,
    discontinuities: Sequence[DiscontinuityLike],
    *,
    depth_tolerance: float = 1.0e-6,
) -> DiscontinuityLike | None:
    for discontinuity in discontinuities:
        if abs(float(discontinuity.depth) - point_depth) <= depth_tolerance:
            return discontinuity
    return None


def _straddles_discontinuity(previous_depth: float, next_depth: float, boundary_depth: float) -> bool:
    previous_offset = previous_depth - boundary_depth
    next_offset = next_depth - boundary_depth
    if abs(previous_offset) <= 1.0e-9 and abs(next_offset) <= 1.0e-9:
        return False
    return previous_offset * next_offset <= 0.0


def _angle_from_interface_normal(segment_vector: NDArray[np.float64]) -> float:
    length = float(np.linalg.norm(segment_vector))
    if length <= 1.0e-12:
        return float("nan")
    horizontal_length = float(np.linalg.norm(segment_vector[:2]))
    vertical_length = abs(float(segment_vector[2]))
    return float(np.degrees(np.arctan2(horizontal_length, vertical_length)))
