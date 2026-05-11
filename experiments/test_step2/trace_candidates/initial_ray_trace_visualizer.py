from __future__ import annotations

if __package__ is None or __package__ == "":
    import sys
    from pathlib import Path as _BootstrapPath

    sys.path.insert(0, str(_BootstrapPath(__file__).resolve().parents[3]))

import argparse
from dataclasses import dataclass
from pathlib import Path

from matplotlib import pyplot as plt

from experiments.shared.initial_ray_trace_case import InitialRayTraceCase, load_initial_ray_trace_case
from experiments.shared.viewer import save_or_show_figure
from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.ray_tracing import (
    InitialRayFamilyBuilder,
    InitialRayTemplateFactory,
)
from seismic_tomography.experiments.viewer_layout import (
    build_layer_velocity_profile,
    collect_legend_entries,
    create_standard_experiment_figure,
    plot_velocity_profile,
    render_external_legend,
)
from seismic_tomography.services.initial_ray_candidate_selection_service import (
    InitialRayCandidateSelectionResult,
    InitialRayCandidateSelectionService,
)
from seismic_tomography.settings import THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE

DEFAULT_CASE_PATH = Path(__file__).resolve().parent / "cases" / "single_boundary_candidate_trace.json"


@dataclass(slots=True)
class TraceCandidateCaseResult:
    case: InitialRayTraceCase
    earth_model: EarthModel
    selection_result: InitialRayCandidateSelectionResult


def _style_for(candidate_name: str, template_kind: str) -> tuple[str, str]:
    normalized_name = candidate_name.lower()
    if template_kind == "direct":
        return "#7f7f7f", ":"
    if "conrad" in normalized_name:
        return "#1f77b4", "--"
    if "moho" in normalized_name:
        return "#d62728", "-"
    if template_kind == "layer_dive":
        return "#2ca02c", "-."
    return "#9467bd", "-"


def _convergence_plot_labels(convergence_mode: str) -> tuple[str, str]:
    if convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE:
        return "theoretical travel-time history by candidate", "theoretical travel time"
    return "observed residual history by candidate", "observed residual"


def _candidate_annotation_lines(result: TraceCandidateCaseResult) -> tuple[str, ...]:
    return (
        "",
        "candidate meaning:",
        "  P direct    : straight seed from receiver to source",
        "  P via Conrad: one dive into the layer below Conrad",
        "  P via Moho  : one dive into the layer below Moho",
        "  this case   : Conrad = 1 layer down, Moho = 2 layers down",
    )


def run_case(case_path: Path = DEFAULT_CASE_PATH) -> TraceCandidateCaseResult:
    case = load_initial_ray_trace_case(case_path)
    earth_model = case.build_earth_model()
    templates = InitialRayTemplateFactory(earth_model).create_templates(
        source_point=case.source,
        receiver_point=case.receiver,
        rules=case.build_generation_rules(),
    )
    candidates = InitialRayFamilyBuilder().build_candidates(templates, phase=case.phase)
    ray_tracer = case.solver.build_factory(earth_model)
    selection_result = InitialRayCandidateSelectionService(ray_tracer).trace_candidates(
        candidates,
        observed_travel_time=case.observed_travel_time,
    )
    return TraceCandidateCaseResult(case=case, earth_model=earth_model, selection_result=selection_result)


def create_case_figure(result: TraceCandidateCaseResult):
    figure, layout = create_standard_experiment_figure()
    main_axis = layout.main_axis
    info_axis = layout.info_axis
    primary_axis = layout.primary_metric_axis
    secondary_axis = layout.secondary_metric_axis
    selected_candidate = result.selection_result.selected_candidate

    for discontinuity in result.case.discontinuities:
        main_axis.axhline(discontinuity.depth, color="#888888", linestyle="--", linewidth=1.0)
        main_axis.text(
            result.case.receiver[0],
            discontinuity.depth,
            f" {discontinuity.name} ({discontinuity.depth:.1f} km)",
            va="bottom",
            ha="left",
            color="#555555",
        )

    stacked_paths = []
    for candidate in result.selection_result.traced_candidates:
        color, seed_linestyle = _style_for(candidate.name, candidate.template_kind)
        main_axis.plot(
            candidate.initial_ray_path.ray_path[:, 0],
            candidate.initial_ray_path.ray_path[:, 2],
            linestyle=seed_linestyle,
            linewidth=1.4,
            color=color,
            alpha=0.35,
            marker="o",
            label=f"{candidate.name} seed",
        )
        main_axis.plot(
            candidate.final_ray_path.ray_path[:, 0],
            candidate.final_ray_path.ray_path[:, 2],
            linestyle="-",
            linewidth=2.6 if candidate.name == selected_candidate.name else 1.8,
            color=color,
            marker="o",
            alpha=1.0 if candidate.name == selected_candidate.name else 0.75,
            label=f"{candidate.name} final",
            zorder=5 if candidate.name == selected_candidate.name else 3,
        )
        stacked_paths.append(candidate.initial_ray_path.ray_path)
        stacked_paths.append(candidate.final_ray_path.ray_path)

    main_axis.scatter(
        [result.case.receiver[0]],
        [result.case.receiver[2]],
        color="#2ca02c",
        s=80,
        label="receiver",
        zorder=7,
    )
    main_axis.scatter(
        [result.case.source[0]],
        [result.case.source[2]],
        color="#ff7f0e",
        s=80,
        label="source",
        zorder=7,
    )
    main_axis.set_title(f"step2-b trace candidate comparison: {result.case.case_id}")
    main_axis.set_xlabel("colatitude offset [km]")
    main_axis.set_ylabel("depth [km]")
    main_axis.invert_yaxis()
    main_axis.grid(True, alpha=0.3)

    all_points = stacked_paths[0] if len(stacked_paths) == 1 else __import__("numpy").vstack(tuple(stacked_paths))
    min_colatitude = float(all_points[:, 0].min())
    max_colatitude = float(all_points[:, 0].max())
    min_depth = float(all_points[:, 2].min())
    max_depth = float(all_points[:, 2].max())
    colatitude_margin = 0.08 * max(max_colatitude - min_colatitude, 1.0)
    depth_margin = 0.08 * max(max_depth - min_depth, 1.0)
    main_axis.set_xlim(min_colatitude - colatitude_margin, max_colatitude + colatitude_margin)
    main_axis.set_ylim(max_depth + depth_margin, min_depth - depth_margin)

    profile_depths, p_velocities, s_velocities = build_layer_velocity_profile(result.case.velocity_layers)
    plot_velocity_profile(
        layout.velocity_axis,
        profile_depths,
        p_velocities,
        s_velocities,
        title="velocity profile",
        xlabel="velocity [km/s]",
        use_step_plot=True,
        y_limits=main_axis.get_ylim(),
    )

    legend_handles, legend_labels = collect_legend_entries(main_axis, layout.velocity_axis)
    render_external_legend(layout.legend_axis, legend_handles, legend_labels, title="Legend")

    ranked_candidates = sorted(result.selection_result.traced_candidates, key=lambda candidate: candidate.final_residual)
    history_title, history_label = _convergence_plot_labels(result.case.solver.ray_tracing_convergence_mode)
    info_lines = [
        f"case_id: {result.case.case_id}",
        f"phase: {result.case.phase}",
        f"candidate_count: {len(result.selection_result.traced_candidates)}",
        f"selected_candidate: {selected_candidate.name}",
        f"selected_kind: {selected_candidate.template_kind}",
        f"convergence_mode: {result.case.solver.ray_tracing_convergence_mode}",
        "selection_metric: observed residual",
        f"selected_tt: {selected_candidate.final_ray_path.travel_time:.6f} s",
        f"observed_tt: {result.case.observed_travel_time:.6f} s",
        f"selected_residual: {selected_candidate.final_residual:.6f}",
        f"selected_points: {selected_candidate.final_ray_path.N}",
    ]
    for rank, candidate in enumerate(ranked_candidates, start=1):
        info_lines.append(f"{rank}. {candidate.name}: {candidate.final_residual:.6f}")
    info_lines.extend(_candidate_annotation_lines(result))

    info_axis.axis("off")
    info_axis.text(0.0, 1.0, "\n".join(info_lines), va="top", ha="left", family="monospace")

    candidate_labels = [candidate.name.replace(" candidate", "") for candidate in result.selection_result.traced_candidates]
    candidate_residuals = [candidate.final_residual for candidate in result.selection_result.traced_candidates]
    candidate_colors = [_style_for(candidate.name, candidate.template_kind)[0] for candidate in result.selection_result.traced_candidates]
    bars = primary_axis.bar(candidate_labels, candidate_residuals, color=candidate_colors, alpha=0.85)
    for bar, candidate in zip(bars, result.selection_result.traced_candidates, strict=False):
        if candidate.name == selected_candidate.name:
            bar.set_edgecolor("black")
            bar.set_linewidth(1.5)
    primary_axis.set_title("final RMS by candidate", fontsize=10)
    primary_axis.set_xlabel("candidate")
    primary_axis.set_ylabel("[s]")
    primary_axis.grid(True, axis="y", alpha=0.3)

    secondary_axis.set_title("candidate residual histories", fontsize=10)
    secondary_axis.set_xlabel("iteration")
    secondary_axis.set_ylabel("[s]")
    secondary_axis.grid(True, alpha=0.3)
    for candidate in result.selection_result.traced_candidates:
        iterations = [diagnostic.iteration for diagnostic in candidate.diagnostics]
        residuals = [diagnostic.residual for diagnostic in candidate.diagnostics]
        color, _ = _style_for(candidate.name, candidate.template_kind)
        secondary_axis.plot(
            iterations,
            residuals,
            color=color,
            linewidth=2.2 if candidate.name == selected_candidate.name else 1.4,
            marker="o",
            alpha=1.0 if candidate.name == selected_candidate.name else 0.7,
            label=candidate.name,
        )
    secondary_axis.set_title(history_title, fontsize=10)
    secondary_axis.set_ylabel("[s]")
    secondary_axis.legend(loc="upper right", fontsize=8)

    return figure


def create_figure(case_path: Path = DEFAULT_CASE_PATH):
    return create_case_figure(run_case(case_path))


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Render the step2-b trace-candidate visualizer")
    parser.add_argument("--case-path", type=Path, default=DEFAULT_CASE_PATH, help="Input JSON case path")
    parser.add_argument("--save-path", type=Path, default=None, help="Optional output image path")
    parser.add_argument("--no-show", action="store_true", help="Do not open an interactive matplotlib window")
    return parser


def main() -> int:
    args = build_argument_parser().parse_args()
    figure = create_figure(case_path=args.case_path)
    return save_or_show_figure(figure, save_path=args.save_path, no_show=args.no_show)


if __name__ == "__main__":
    raise SystemExit(main())
