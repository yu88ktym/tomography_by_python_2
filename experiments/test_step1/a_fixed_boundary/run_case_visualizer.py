from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from experiments.shared.ray_tracing_case import RayTracingCase, load_ray_tracing_case
from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.ray_path import RayPath
from seismic_tomography.domain.ray_tracing.ray_tracing_factory import (
    PseudoBendingAndSnellRayTracingFactory,
    PseudoBendingIterationDiagnostic,
    build_headwave_initial_ray_path,
)

DEFAULT_CASE_JSON_PATH = Path(__file__).with_name("cases") / "two_layer_single_boundary.json"


@dataclass(slots=True)
class FixedBoundaryCaseResult:
    case: RayTracingCase
    earth_model: EarthModel
    initial_ray_path: RayPath
    fixed_boundary_ray_path: RayPath
    final_ray_path: RayPath
    diagnostics: tuple[PseudoBendingIterationDiagnostic, ...]


def copy_ray_path(ray_path: RayPath) -> RayPath:
    return RayPath(
        phase=ray_path.phase,
        receiver=ray_path.receiver.copy(),
        source=ray_path.source.copy(),
        discontinuity_cross_index=None
        if ray_path.discontinuity_cross_index is None
        else ray_path.discontinuity_cross_index.copy(),
        ray_path=ray_path.ray_path.copy(),
        travel_time=ray_path.travel_time,
    )


def run_case(case_json_path: Path = DEFAULT_CASE_JSON_PATH) -> FixedBoundaryCaseResult:
    case = load_ray_tracing_case(case_json_path)
    earth_model = case.build_earth_model()
    factory = case.solver.build_factory(earth_model)

    initial_ray_path = build_headwave_initial_ray_path(
        source_point=case.source,
        receiver_point=case.receiver,
        phase=case.phase,
        earth_model=earth_model,
        turning_depth_ratio=case.solver.initial_turning_depth_ratio,
    )
    fixed_boundary_ray_path = copy_ray_path(initial_ray_path)
    factory._add_discontinuities_cross_point(fixed_boundary_ray_path)

    final_ray_path = copy_ray_path(fixed_boundary_ray_path)
    diagnostics = tuple(
        factory.iterate_ray_path(
            final_ray_path,
            observed_travel_time=case.observed_travel_time,
        )
    )
    final_ray_path.cal_travel_time(earth_model)
    return FixedBoundaryCaseResult(
        case=case,
        earth_model=earth_model,
        initial_ray_path=initial_ray_path,
        fixed_boundary_ray_path=fixed_boundary_ray_path,
        final_ray_path=final_ray_path,
        diagnostics=diagnostics,
    )


def create_case_figure(result: FixedBoundaryCaseResult):
    figure, (axis, info_axis) = plt.subplots(
        1,
        2,
        figsize=(13.0, 6.5),
        gridspec_kw={"width_ratios": [3.0, 1.2]},
    )

    for discontinuity in result.case.discontinuities:
        axis.axhline(discontinuity.depth, color="#888888", linestyle="--", linewidth=1.0)
        axis.text(
            result.initial_ray_path.receiver[0],
            discontinuity.depth,
            f" {discontinuity.name} ({discontinuity.depth:.1f} km)",
            va="bottom",
            ha="left",
            color="#555555",
        )

    axis.plot(
        result.initial_ray_path.ray_path[:, 0],
        result.initial_ray_path.ray_path[:, 2],
        linestyle=":",
        linewidth=1.6,
        color="#7f7f7f",
        marker="o",
        label="initial",
    )
    axis.plot(
        result.fixed_boundary_ray_path.ray_path[:, 0],
        result.fixed_boundary_ray_path.ray_path[:, 2],
        linestyle="--",
        linewidth=1.8,
        color="#1f77b4",
        marker="o",
        label="with fixed cross points",
    )
    axis.plot(
        result.final_ray_path.ray_path[:, 0],
        result.final_ray_path.ray_path[:, 2],
        linestyle="-",
        linewidth=2.2,
        color="#d62728",
        marker="o",
        label="final",
    )

    if result.final_ray_path.discontinuity_cross_index is not None:
        crossing_points = result.final_ray_path.ray_path[result.final_ray_path.discontinuity_cross_index]
        axis.scatter(
            crossing_points[:, 0],
            crossing_points[:, 2],
            s=90,
            color="#2ca02c",
            edgecolor="black",
            linewidth=0.8,
            zorder=5,
            label="fixed boundary points",
        )

    axis.scatter(
        [result.case.receiver[0]],
        [result.case.receiver[2]],
        color="#2ca02c",
        s=80,
        label="receiver",
        zorder=6,
    )
    axis.scatter(
        [result.case.source[0]],
        [result.case.source[2]],
        color="#ff7f0e",
        s=80,
        label="source",
        zorder=6,
    )
    axis.set_title(f"step1-a fixed boundary: {result.case.case_id}")
    axis.set_xlabel("colatitude offset [km]")
    axis.set_ylabel("depth [km]")
    axis.invert_yaxis()
    axis.grid(True, alpha=0.3)
    axis.legend(loc="upper left")

    last_diagnostic = result.diagnostics[-1] if result.diagnostics else None
    crossing_count = 0 if result.final_ray_path.discontinuity_cross_index is None else result.final_ray_path.M
    info_axis.axis("off")
    info_axis.text(
        0.0,
        1.0,
        "\n".join(
            [
                f"case_id: {result.case.case_id}",
                f"phase: {result.case.phase}",
                f"crossing_count: {crossing_count}",
                f"path_points: {result.final_ray_path.N}",
                f"travel_time: {result.final_ray_path.travel_time:.6f} s",
                f"iterations: {len(result.diagnostics)}",
                f"last_residual: {np.nan if last_diagnostic is None else last_diagnostic.residual:.6f}",
                f"last_delta: {np.nan if last_diagnostic is None else last_diagnostic.residual_delta:.6f}",
                f"converged: {False if last_diagnostic is None else last_diagnostic.converged}",
            ]
        ),
        va="top",
        ha="left",
        family="monospace",
    )
    figure.tight_layout()
    return figure


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Visualize step1-a fixed-boundary ray tracing cases")
    parser.add_argument(
        "--case-json",
        type=Path,
        default=DEFAULT_CASE_JSON_PATH,
        help="Path to the case JSON file",
    )
    parser.add_argument(
        "--save-path",
        type=Path,
        default=None,
        help="Optional output image path",
    )
    parser.add_argument(
        "--no-show",
        action="store_true",
        help="Do not open an interactive matplotlib window",
    )
    return parser


def main() -> int:
    args = build_argument_parser().parse_args()
    result = run_case(args.case_json)
    figure = create_case_figure(result)
    if args.save_path is not None:
        figure.savefig(args.save_path, dpi=150, bbox_inches="tight")
    if args.no_show:
        plt.close(figure)
        return 0
    plt.show()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
