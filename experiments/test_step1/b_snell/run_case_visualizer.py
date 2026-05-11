from __future__ import annotations

if __package__ is None or __package__ == "":
    import sys
    from pathlib import Path as _BootstrapPath

    sys.path.insert(0, str(_BootstrapPath(__file__).resolve().parents[3]))

import argparse
from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from experiments.shared.discontinuity_angle_report import build_discontinuity_angle_report_lines
from experiments.shared.ray_tracing_case import RayTracingCase, load_ray_tracing_case
from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.experiments.viewer_layout import (
    build_layer_velocity_profile,
    collect_legend_entries,
    create_standard_experiment_figure,
    plot_convergence_history,
    plot_velocity_profile,
    render_external_legend,
)
from seismic_tomography.domain.ray_path import RayPath
from seismic_tomography.domain.ray_tracing.ray_tracing_factory import (
    PseudoBendingAndSnellRayTracingFactory,
    PseudoBendingIterationDiagnostic,
)
from seismic_tomography.settings import THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE

DEFAULT_CASE_JSON_PATH = Path(__file__).with_name("cases") / "two_layer_direct_single_boundary.json"


@dataclass(slots=True)
class SnellCaseResult:
    case: RayTracingCase
    earth_model: EarthModel
    initial_ray_path: RayPath
    fixed_boundary_ray_path: RayPath
    final_ray_path: RayPath
    diagnostics: tuple[PseudoBendingIterationDiagnostic, ...]
    fixed_boundary_residual: float
    final_objective_residual: float
    discontinuity_angle_report_lines: tuple[str, ...]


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


def _convergence_plot_labels(convergence_mode: str) -> tuple[str, str, str, str]:
    if convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE:
        return (
            "travel-time delta / tolerance",
            "theoretical travel-time history",
            "travel-time delta",
            "theoretical travel time",
        )
    return (
        "RMS delta / tolerance",
        "RMS residual history",
        "residual delta",
        "residual",
    )


def _final_residual_display(convergence_mode: str) -> str:
    if convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE:
        return "unknown (theoretical mode)"
    return "available"


def run_case(case_json_path: Path = DEFAULT_CASE_JSON_PATH) -> SnellCaseResult:
    case = load_ray_tracing_case(case_json_path)
    earth_model = case.build_earth_model()
    factory = case.solver.build_factory(earth_model)

    initial_ray_path = RayPath.from_endpoints(
        source=case.source,
        receiver=case.receiver,
        phase=case.phase,
    )

    fixed_boundary_ray_path = copy_ray_path(initial_ray_path)
    factory._add_discontinuities_cross_point(fixed_boundary_ray_path)
    fixed_boundary_residual = factory._travel_time_rms_residual(
        fixed_boundary_ray_path,
        observed_travel_time=case.observed_travel_time,
    )

    final_ray_path = copy_ray_path(fixed_boundary_ray_path)
    diagnostics = tuple(
        factory.iterate_ray_path(
            final_ray_path,
            observed_travel_time=case.observed_travel_time,
        )
    )
    final_ray_path.cal_travel_time(earth_model)
    final_objective_residual = factory._travel_time_rms_residual(
        final_ray_path,
        observed_travel_time=case.observed_travel_time,
    )
    discontinuity_angle_report_lines = build_discontinuity_angle_report_lines(
        discontinuities=case.discontinuities,
        fixed_boundary_ray_path=fixed_boundary_ray_path,
        diagnostics=diagnostics,
    )
    return SnellCaseResult(
        case=case,
        earth_model=earth_model,
        initial_ray_path=initial_ray_path,
        fixed_boundary_ray_path=fixed_boundary_ray_path,
        final_ray_path=final_ray_path,
        diagnostics=diagnostics,
        fixed_boundary_residual=fixed_boundary_residual,
        final_objective_residual=final_objective_residual,
        discontinuity_angle_report_lines=discontinuity_angle_report_lines,
    )


def create_case_figure(result: SnellCaseResult):
    figure, layout = create_standard_experiment_figure(figsize=(16.4, 9.4))
    axis = layout.main_axis
    info_axis = layout.info_axis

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
        label="direct seed",
    )
    axis.plot(
        result.fixed_boundary_ray_path.ray_path[:, 0],
        result.fixed_boundary_ray_path.ray_path[:, 2],
        linestyle="--",
        linewidth=1.8,
        color="#1f77b4",
        marker="o",
        label="fixed boundary",
    )
    axis.plot(
        result.final_ray_path.ray_path[:, 0],
        result.final_ray_path.ray_path[:, 2],
        linestyle="-",
        linewidth=2.2,
        color="#d62728",
        marker="o",
        label="Snell updated",
    )

    if result.fixed_boundary_ray_path.discontinuity_cross_index is not None:
        fixed_crossings = result.fixed_boundary_ray_path.ray_path[result.fixed_boundary_ray_path.discontinuity_cross_index]
        final_crossings = result.final_ray_path.ray_path[result.final_ray_path.discontinuity_cross_index]
        axis.scatter(
            fixed_crossings[:, 0],
            fixed_crossings[:, 2],
            s=90,
            color="#1f77b4",
            edgecolor="black",
            linewidth=0.8,
            zorder=5,
            label="fixed crossing",
        )
        axis.scatter(
            final_crossings[:, 0],
            final_crossings[:, 2],
            s=90,
            color="#2ca02c",
            edgecolor="black",
            linewidth=0.8,
            zorder=6,
            label="Snell crossing",
        )

    axis.scatter(
        [result.case.receiver[0]],
        [result.case.receiver[2]],
        color="#2ca02c",
        s=80,
        label="receiver",
        zorder=7,
    )
    axis.scatter(
        [result.case.source[0]],
        [result.case.source[2]],
        color="#ff7f0e",
        s=80,
        label="source",
        zorder=7,
    )
    axis.set_title(f"step1-b Snell update: {result.case.case_id}")
    axis.set_xlabel("colatitude offset [km]")
    axis.set_ylabel("depth [km]")
    axis.invert_yaxis()
    axis.grid(True, alpha=0.3)

    stacked_paths = np.vstack(
        (
            result.initial_ray_path.ray_path,
            result.fixed_boundary_ray_path.ray_path,
            result.final_ray_path.ray_path,
        )
    )
    min_colatitude = float(np.min(stacked_paths[:, 0]))
    max_colatitude = float(np.max(stacked_paths[:, 0]))
    min_depth = float(np.min(stacked_paths[:, 2]))
    max_depth = float(np.max(stacked_paths[:, 2]))
    colatitude_margin = 0.08 * max(max_colatitude - min_colatitude, 1.0)
    depth_margin = 0.08 * max(max_depth - min_depth, 1.0)
    axis.set_xlim(min_colatitude - colatitude_margin, max_colatitude + colatitude_margin)
    axis.set_ylim(max_depth + depth_margin, min_depth - depth_margin)

    profile_depths, p_velocities, s_velocities = build_layer_velocity_profile(result.case.velocity_layers)
    plot_velocity_profile(
        layout.velocity_axis,
        profile_depths,
        p_velocities,
        s_velocities,
        title="velocity profile",
        xlabel="velocity [km/s]",
        use_step_plot=True,
        y_limits=axis.get_ylim(),
    )

    legend_handles, legend_labels = collect_legend_entries(axis, layout.velocity_axis)
    render_external_legend(layout.legend_axis, legend_handles, legend_labels, title="Legend")

    last_diagnostic = result.diagnostics[-1] if result.diagnostics else None
    final_residual_display = _final_residual_display(result.case.solver.ray_tracing_convergence_mode)
    primary_title, secondary_title, primary_label, secondary_label = _convergence_plot_labels(
        result.case.solver.ray_tracing_convergence_mode,
    )
    crossing_shift = float("nan")
    if result.final_ray_path.discontinuity_cross_index is not None:
        fixed_point = result.fixed_boundary_ray_path.ray_path[result.fixed_boundary_ray_path.discontinuity_cross_index[0]]
        final_point = result.final_ray_path.ray_path[result.final_ray_path.discontinuity_cross_index[0]]
        crossing_shift = float(np.linalg.norm(final_point - fixed_point))

    info_axis.axis("off")
    info_axis.text(
        0.0,
        1.0,
        "\n".join(
            [
                "case_id:",
                f"  {result.case.case_id}",
                f"phase: {result.case.phase}",
                f"crossing_count: {result.final_ray_path.M}",
                f"path_points: {result.final_ray_path.N}",
                f"fixed_tt: {result.fixed_boundary_ray_path.travel_time:.6f} s",
                f"final_tt: {result.final_ray_path.travel_time:.6f} s",
                f"observed_tt: {result.case.observed_travel_time:.6f} s",
                f"fixed_objective_residual: {result.fixed_boundary_residual:.6f}",
                f"final_residual: {final_residual_display}",
                f"objective_residual: {result.final_objective_residual:.6f}",
                "convergence_mode:",
                f"  {result.case.solver.ray_tracing_convergence_mode}",
                f"last_metric: {np.nan if last_diagnostic is None else last_diagnostic.residual:.6f}",
                f"last_metric_delta: {np.nan if last_diagnostic is None else last_diagnostic.residual_delta:.6f}",
                f"crossing_shift: {crossing_shift:.6f} km",
                f"iterations: {len(result.diagnostics)}",
                f"converged: {False if last_diagnostic is None else last_diagnostic.converged}",
                "",
                *result.discontinuity_angle_report_lines,
            ]
        ),
        va="top",
        ha="left",
        family="monospace",
        fontsize=8.3,
    )

    plot_convergence_history(
        layout.primary_metric_axis,
        layout.secondary_metric_axis,
        result.diagnostics,
        primary_title=primary_title,
        secondary_title=secondary_title,
        primary_label=primary_label,
        secondary_label=secondary_label,
        tolerance_label="tolerance",
        x_label="iteration",
    )

    return figure


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Visualize step1-b Snell ray tracing cases")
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
