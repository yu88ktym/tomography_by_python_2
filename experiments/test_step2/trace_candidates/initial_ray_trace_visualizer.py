"""Interactive viewer for step2-b candidate tracing and selection.

The figure explains how each seeded phase family evolves through pseudo-bending
and Snell updates before the lowest-residual candidate is selected.
"""

from __future__ import annotations

if __package__ is None or __package__ == "":
    import sys
    from pathlib import Path as _BootstrapPath

    sys.path.insert(0, str(_BootstrapPath(__file__).resolve().parents[3]))

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from matplotlib.figure import Figure

from experiments.shared.viewer import save_or_show_figure
from experiments.test_step2.step2_case import Step2Case, load_step2_case
from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.ray_path import RayPath
from seismic_tomography.domain.ray_tracing import InitialRayFamilyBuilder, InitialRayTemplateFactory
from seismic_tomography.domain.ray_tracing.initial_ray_template_factory import (
    source_initialization_label,
    strip_source_initialization_suffix,
)
from seismic_tomography.domain.ray_tracing.ray_tracing_factory import copy_ray_path
from seismic_tomography.experiments.viewer_layout import (
    collect_legend_entries,
    create_standard_experiment_figure,
    plot_convergence_history,
    plot_velocity_profile,
    render_external_legend,
)
from seismic_tomography.settings import THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE
from seismic_tomography.services.initial_ray_candidate_selection_service import (
    InitialRayCandidateSelectionResult,
    InitialRayCandidateSelectionService,
    TracedInitialRayCandidate,
)

DEFAULT_CASE_PATH = Path(__file__).resolve().parent / "cases" / "single_boundary_candidate_trace.json"


@dataclass(frozen=True, slots=True)
class TraceCandidateCaseResult:
    """Bundle one step2-b case with its Earth model and traced-candidate result."""

    case: Step2Case
    earth_model: EarthModel
    selection_result: InitialRayCandidateSelectionResult


@dataclass(frozen=True, slots=True)
class CandidateIterationSnapshot:
    """Freeze one solver iteration for a single candidate ray family.

    The snapshot keeps both the previous and updated geometries so the viewer can
    show how pseudo-bending and boundary updates move the ray at each step.
    """

    iteration: int
    ray_path: np.ndarray
    previous_ray_path: np.ndarray
    theoretical_travel_time: float
    objective_residual: float
    residual: float
    residual_delta: float
    relative_residual_delta: float
    convergence_tolerance: float
    converged: bool
    added_middle_points: bool
    update_scale: float
    subdivision_count: int


@dataclass(frozen=True, slots=True)
class CandidateIterationResult:
    """Pair a traced candidate with the full history from seed to final path."""

    traced_candidate: TracedInitialRayCandidate
    snapshots: tuple[CandidateIterationSnapshot, ...]


def _style_for(candidate_name: str, template_kind: str) -> tuple[str, str]:
    """Map candidate families to stable styles across the selection viewer."""

    normalized_name = candidate_name.lower()
    if normalized_name.startswith("pp"):
        if "conrad" in normalized_name:
            return "#17becf", "--"
        if "moho" in normalized_name:
            return "#9467bd", "-"
        return "#8c564b", ":"
    if template_kind == "direct":
        return "#7f7f7f", ":"
    if "conrad" in normalized_name:
        return "#1f77b4", "--"
    if "moho" in normalized_name:
        return "#d62728", "-"
    return "#2ca02c", "-."


def _candidate_annotation_lines() -> tuple[str, ...]:
    """Return the info-panel legend that decodes candidate naming conventions."""

    return (
        "candidate guide:",
        "  P direct : direct path",
        "  P turning below *  : turning path below named discontinuity",
        "  pP direct: surface-reflected direct path",
        "  pP turning below * : surface-reflected turning path below named discontinuity",
    )


def _candidate_hint(candidate_name: str) -> str:
    """Translate a candidate name into its seismological path interpretation."""

    normalized_name = _candidate_base_name(candidate_name).lower()
    if normalized_name == "p direct":
        return "direct, no reflection"
    if normalized_name == "pp direct":
        return "surface reflection, direct return"
    if "turning below conrad" in normalized_name:
        return "turning path that enters below Conrad and turns in the lower crust"
    if "turning below moho" in normalized_name:
        return "turning path that enters below Moho and turns in the upper mantle"
    return "independent candidate"


def _candidate_base_name(candidate_name: str) -> str:
    """Strip source-initialization suffixes so phase-family labels stay comparable."""

    return strip_source_initialization_suffix(candidate_name)


def _candidate_source_initialization_label(candidate_name: str) -> str:
    """Expose which side of a nearby boundary the source branch starts from."""

    return source_initialization_label(candidate_name)


def _stop_reason_label(stop_reason: str | None) -> str:
    """Convert internal solver stop reasons into reader-facing labels."""

    if stop_reason == "converged":
        return "converged"
    if stop_reason == "projected_no_progress_stall":
        return "projected no progress after topology projection"
    if stop_reason == "max_iterations_reached":
        return "max iterations reached"
    if stop_reason is None:
        return "unknown"
    return stop_reason


def _objective_residual(theoretical_travel_time: float, observed_travel_time: float) -> float:
    """Measure the absolute mismatch between predicted and observed arrival times."""

    return abs(float(theoretical_travel_time) - float(observed_travel_time))


def _metric_value(theoretical_travel_time: float, objective_residual: float, convergence_mode: str) -> float:
    """Select the convergence metric displayed for the active solver mode."""

    if convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE:
        return float(theoretical_travel_time)
    return float(objective_residual)


def _build_initial_snapshot(
    initial_ray_path: RayPath,
    case: Step2Case,
    earth_model: EarthModel,
) -> CandidateIterationSnapshot:
    """Record iteration zero before any pseudo-bending or Snell update is applied."""

    initial_path = copy_ray_path(initial_ray_path)
    initial_path.cal_travel_time(earth_model)
    objective_residual = _objective_residual(initial_path.travel_time, float(case.observed_travel_time))
    convergence_metric = _metric_value(
        initial_path.travel_time,
        objective_residual,
        case.solver.ray_tracing_convergence_mode,
    )
    return CandidateIterationSnapshot(
        iteration=0,
        ray_path=initial_path.ray_path.copy(),
        previous_ray_path=initial_path.ray_path.copy(),
        theoretical_travel_time=float(initial_path.travel_time),
        objective_residual=float(objective_residual),
        residual=float(convergence_metric),
        residual_delta=np.nan,
        relative_residual_delta=np.nan,
        convergence_tolerance=float(case.solver.convergence_tolerance),
        converged=False,
        added_middle_points=False,
        update_scale=float(case.solver.update_scale_start),
        subdivision_count=initial_path.N - 1,
    )


def _snapshot_from_diagnostic(diagnostic: Any) -> CandidateIterationSnapshot:
    """Copy one solver diagnostic into NumPy-backed arrays for plotting."""

    return CandidateIterationSnapshot(
        iteration=int(diagnostic.iteration),
        ray_path=np.asarray(diagnostic.ray_path, dtype=np.float64).copy(),
        previous_ray_path=np.asarray(diagnostic.previous_ray_path_for_display, dtype=np.float64).copy(),
        theoretical_travel_time=float(diagnostic.theoretical_travel_time),
        objective_residual=float(diagnostic.objective_residual),
        residual=float(diagnostic.residual),
        residual_delta=float(diagnostic.residual_delta),
        relative_residual_delta=float(diagnostic.relative_residual_delta),
        convergence_tolerance=float(diagnostic.convergence_tolerance),
        converged=bool(diagnostic.converged),
        added_middle_points=bool(diagnostic.added_middle_points),
        update_scale=float(diagnostic.update_scale),
        subdivision_count=int(diagnostic.subdivision_count),
    )


def _build_candidate_iteration_result(
    case: Step2Case,
    earth_model: EarthModel,
    traced_candidate: TracedInitialRayCandidate,
) -> CandidateIterationResult:
    """Combine the seed snapshot and iteration diagnostics for one candidate."""

    initial_snapshot = _build_initial_snapshot(traced_candidate.initial_ray_path, case=case, earth_model=earth_model)
    snapshots = (initial_snapshot,) + tuple(
        _snapshot_from_diagnostic(diagnostic) for diagnostic in traced_candidate.diagnostics
    )
    return CandidateIterationResult(traced_candidate=traced_candidate, snapshots=snapshots)


def _convergence_plot_labels(convergence_mode: str) -> tuple[str, str, str, str]:
    """Return axis titles that match the active convergence metric."""

    if convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE:
        return (
            "theoretical travel-time delta / tolerance history",
            "theoretical travel-time history",
            "theoretical travel-time delta",
            "theoretical travel time",
        )
    return (
        "objective-residual delta / tolerance history",
        "objective-residual history",
        "objective-residual delta",
        "objective residual",
    )


def _short_convergence_mode(convergence_mode: str) -> str:
    """Provide a compact label for the convergence mode in the info panel."""

    if convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE:
        return "theoretical_tt_delta"
    return convergence_mode


def _candidate_state_label(candidate: TracedInitialRayCandidate, topology_violation_streak_limit: int) -> str:
    """Summarize whether the candidate converged, stalled, or hit iteration limits."""

    if candidate.stop_reason == "converged":
        return "converged"
    if candidate.stop_reason == "projected_no_progress_stall":
        return f"stalled after projected no progress ({topology_violation_streak_limit})"
    if candidate.stop_reason == "max_iterations_reached":
        return "stopped at max iterations"
    if candidate.converged:
        return "converged"
    return "not converged"


def run_case(case_path: Path = DEFAULT_CASE_PATH) -> TraceCandidateCaseResult:
    """Load a step2-b case, trace every candidate family, and select the best fit."""

    case = load_step2_case(case_path)
    if case.observed_travel_time is None:
        raise ValueError("step2-b trace candidate case requires observed_travel_time")

    earth_model = case.build_earth_model()
    templates = InitialRayTemplateFactory(
        earth_model,
        boundary_source_split_distance_km=case.solver.boundary_source_split_distance_km,
    ).create_templates(
        source_point=case.source,
        receiver_point=case.receiver,
        rules=case.build_generation_rules(),
    )
    candidates = InitialRayFamilyBuilder().build_candidates(templates, phase=case.propagation_phase)
    ray_tracer = case.solver.build_factory(earth_model)
    selection_result = InitialRayCandidateSelectionService(ray_tracer).trace_candidates(
        candidates,
        observed_travel_time=case.observed_travel_time,
    )
    return TraceCandidateCaseResult(case=case, earth_model=earth_model, selection_result=selection_result)


class Step2CandidateIterationViewer:
    """Inspect how each candidate ray evolves across solver iterations."""

    def __init__(self, figure: Figure, layout, result_set: TraceCandidateCaseResult):
        """Prepare candidate histories, ranking metadata, and interaction hooks."""

        self.figure = figure
        self.layout = layout
        self.result_set = result_set
        self.case = result_set.case
        self.earth_model = result_set.earth_model
        self.results = tuple(
            _build_candidate_iteration_result(self.case, self.earth_model, traced_candidate)
            for traced_candidate in result_set.selection_result.traced_candidates
        )
        self.current_result_index = 0
        self.current_iteration_indices = [max(len(result.snapshots) - 1, 0) for result in self.results]
        self.current_index = self.current_iteration_indices[self.current_result_index]
        self.result = self.results[self.current_result_index]
        self.shift_pressed = False
        self.movement_annotations: list[Any] = []
        self.rank_by_candidate_name = {
            candidate.name: rank
            for rank, candidate in enumerate(
                sorted(self.result_set.selection_result.traced_candidates, key=lambda candidate: candidate.final_residual),
                start=1,
            )
        }

        self.layout.info_axis.axis("off")
        self.info_text = self.layout.info_axis.text(
            0.0,
            1.0,
            "",
            va="top",
            ha="left",
            fontsize=9,
            linespacing=1.0,
            family="monospace",
        )

        self.figure.canvas.mpl_connect("key_press_event", self.on_key_press)
        self.figure.canvas.mpl_connect("key_release_event", self.on_key_release)

        self.current_line = None
        self._primary_vline = None
        self._secondary_vline = None

        self._render_candidate()
        self.render()

    def on_key_press(self, event: Any) -> None:
        """Handle candidate and iteration navigation from the keyboard."""

        key = str(event.key).lower() if event.key is not None else ""
        if "shift" in key:
            self.shift_pressed = True
        if key == "up":
            self._switch_candidate(-1)
            return
        if key == "down":
            self._switch_candidate(1)
            return
        if key.endswith("left"):
            self._move_iteration(-self._iteration_step(event))
            return
        if key.endswith("right"):
            self._move_iteration(self._iteration_step(event))

    def on_key_release(self, event: Any) -> None:
        """Track whether Shift is still held for accelerated iteration jumps."""

        key = str(event.key).lower() if event.key is not None else ""
        if "shift" in key:
            self.shift_pressed = False

    def _iteration_step(self, event: Any) -> int:
        """Return the iteration stride, using ten-step jumps while Shift is held."""

        if self.shift_pressed:
            return 10
        event_key = getattr(event, "key", None)
        if event_key is not None and "shift" in str(event_key).lower():
            return 10
        return 1

    def _switch_candidate(self, delta: int) -> None:
        """Move to a neighboring candidate family and redraw its static layers."""

        if len(self.results) <= 1:
            return
        next_index = int(np.clip(self.current_result_index + delta, 0, len(self.results) - 1))
        if next_index == self.current_result_index:
            return
        self.current_result_index = next_index
        self._render_candidate()
        self.render()

    def _move_iteration(self, delta: int) -> None:
        """Advance within the current candidate's iteration history."""

        self.current_index = int(np.clip(self.current_index + delta, 0, len(self.result.snapshots) - 1))
        self.current_iteration_indices[self.current_result_index] = self.current_index
        self.render()

    def _render_candidate(self) -> None:
        """Render the static layers for one candidate: seed, final path, and context."""

        self.result = self.results[self.current_result_index]
        self.current_index = min(
            self.current_iteration_indices[self.current_result_index],
            len(self.result.snapshots) - 1,
        )
        self.current_iteration_indices[self.current_result_index] = self.current_index

        main_axis = self.layout.main_axis
        main_axis.cla()
        self.movement_annotations = []

        color, seed_linestyle = _style_for(self.result.traced_candidate.name, self.result.traced_candidate.template_kind)
        label_x = float(min(self.case.receiver[0], self.case.source[0]))
        for discontinuity in self.case.discontinuities:
            main_axis.axhline(discontinuity.depth, color="#888888", linestyle="--", linewidth=1.0)
            main_axis.text(
                label_x,
                discontinuity.depth,
                f" {discontinuity.name} ({discontinuity.depth:.1f} km)",
                va="bottom",
                ha="left",
                color="#555555",
            )

        main_axis.plot(
            self.result.traced_candidate.initial_ray_path.ray_path[:, 0],
            self.result.traced_candidate.initial_ray_path.ray_path[:, 2],
            linestyle=seed_linestyle,
            linewidth=1.5,
            color=color,
            alpha=0.4,
            marker="o",
            label=f"{self.result.traced_candidate.name} seed",
        )
        main_axis.plot(
            self.result.traced_candidate.final_ray_path.ray_path[:, 0],
            self.result.traced_candidate.final_ray_path.ray_path[:, 2],
            linestyle="--",
            linewidth=2.0,
            color="#d62728",
            marker="o",
            alpha=0.9,
            label="final converged path",
        )
        self.current_line, = main_axis.plot(
            [],
            [],
            color="#1f77b4",
            linewidth=2.5,
            marker="o",
            label="current iteration",
            zorder=5,
        )
        main_axis.scatter(
            [self.case.receiver[0]],
            [self.case.receiver[2]],
            color="#2ca02c",
            s=80,
            label="receiver",
            zorder=7,
        )
        main_axis.scatter(
            [self.case.source[0]],
            [self.case.source[2]],
            color="#ff7f0e",
            s=80,
            label="source",
            zorder=7,
        )
        main_axis.set_title(f"step2-b candidate trace + selection: {self.case.case_id}")
        main_axis.set_xlabel("colatitude offset [km]")
        main_axis.set_ylabel("depth [km]")
        main_axis.invert_yaxis()
        main_axis.grid(True, alpha=0.3)

        self._set_axis_limits()
        self._render_velocity_profile()

        legend_handles, legend_labels = collect_legend_entries(self.layout.main_axis, self.layout.velocity_axis)
        render_external_legend(self.layout.legend_axis, legend_handles, legend_labels, title="Legend")
        self._setup_convergence_graphs()

    def _set_axis_limits(self) -> None:
        """Fit path and velocity axes to all snapshots of the current candidate."""

        path_arrays = [
            self.result.traced_candidate.initial_ray_path.ray_path,
            self.result.traced_candidate.final_ray_path.ray_path,
            *(snapshot.ray_path for snapshot in self.result.snapshots),
        ]
        all_points = np.vstack(tuple(path_arrays))
        min_colatitude = float(np.min(all_points[:, 0]))
        max_colatitude = float(np.max(all_points[:, 0]))
        min_depth = float(np.min(all_points[:, 2]))
        max_depth = float(np.max(all_points[:, 2]))
        colatitude_margin = 0.06 * max(max_colatitude - min_colatitude, 1.0)
        depth_margin = 0.08 * max(max_depth - min_depth, 1.0)
        self.layout.main_axis.set_xlim(min_colatitude - colatitude_margin, max_colatitude + colatitude_margin)
        self.layout.main_axis.set_ylim(max_depth + depth_margin, min_depth - depth_margin)
        self.layout.velocity_axis.set_ylim(self.layout.main_axis.get_ylim())
        self.layout.velocity_axis.set_yticks(self.layout.main_axis.get_yticks())

    def _render_velocity_profile(self) -> None:
        """Draw the 1-D velocity profile beside the current candidate path."""

        profile_depths, p_velocities, s_velocities = self.case.velocity_profile_arrays
        plot_velocity_profile(
            self.layout.velocity_axis,
            profile_depths,
            p_velocities,
            s_velocities,
            title="velocity profile",
            xlabel="velocity [km/s]",
            use_step_plot=False,
            y_limits=self.layout.main_axis.get_ylim(),
        )

    def _setup_convergence_graphs(self) -> None:
        """Render convergence histories and highlight the current iteration."""

        primary_title, secondary_title, primary_label, secondary_label = _convergence_plot_labels(
            self.case.solver.ray_tracing_convergence_mode
        )
        plot_convergence_history(
            self.layout.primary_metric_axis,
            self.layout.secondary_metric_axis,
            self.result.snapshots[1:],
            primary_title=primary_title,
            secondary_title=secondary_title,
            primary_label=primary_label,
            secondary_label=secondary_label,
            tolerance_label="tolerance",
            x_label="iteration",
        )
        self._primary_vline = self.layout.primary_metric_axis.axvline(
            x=float(self.result.snapshots[self.current_index].iteration),
            color="#ff7f0e",
            linestyle="-",
            linewidth=1.8,
            alpha=0.75,
        )
        self._secondary_vline = self.layout.secondary_metric_axis.axvline(
            x=float(self.result.snapshots[self.current_index].iteration),
            color="#ff7f0e",
            linestyle="-",
            linewidth=1.8,
            alpha=0.75,
        )

    def _format_value(self, value: float, *, digits: int = 6, show_sign: bool = False) -> str:
        """Format metrics for the monospace info panel, preserving NaN visibility."""

        if not np.isfinite(value):
            return "nan"
        sign = "+" if show_sign else ""
        return f"{value:{sign}.{digits}f}"

    def _metric_label(self) -> str:
        """Return the human-readable meaning of the active convergence metric."""

        if self.case.solver.ray_tracing_convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE:
            return "convergence_metric (T_theory)"
        return "convergence_metric (objective residual)"

    def render(self) -> None:
        """Update the current-iteration overlay, metrics, and movement annotations."""

        snapshot = self.result.snapshots[self.current_index]
        self.current_line.set_data(snapshot.ray_path[:, 0], snapshot.ray_path[:, 2])
        self._render_movement_arrows(snapshot)

        selected_candidate = self.result_set.selection_result.selected_candidate
        info_lines = [
            f"case: {self.case.case_id}",
            f"phase: {self.case.phase} -> {self.case.propagation_phase}",
            f"candidate {self.current_result_index + 1}/{len(self.results)}: {self.result.traced_candidate.name}",
            f"kind/rank: {self.result.traced_candidate.template_kind}, {self.rank_by_candidate_name[self.result.traced_candidate.name]}/{len(self.results)}",
            f"meaning: {_candidate_hint(self.result.traced_candidate.name)}",
            f"source_initialization: {_candidate_source_initialization_label(self.result.traced_candidate.name)}",
            f"selected: {selected_candidate.name}",
            f"selected_res: {self._format_value(selected_candidate.final_residual)} s",
            f"current_final_res: {self._format_value(self.result.traced_candidate.final_residual)} s",
            f"state: {_candidate_state_label(self.result.traced_candidate, self.case.solver.topology_violation_streak_limit)}",
            f"stop_reason: {_stop_reason_label(self.result.traced_candidate.stop_reason)}",
            "",
            f"mode: {_short_convergence_mode(self.case.solver.ray_tracing_convergence_mode)}",
            f"source_split_dist: {self.case.solver.boundary_source_split_distance_km:.6f} km",
            f"iter: {snapshot.iteration}/{len(self.result.snapshots) - 1}",
            f"points/subdiv: {snapshot.ray_path.shape[0]} / {snapshot.subdivision_count}",
            f"midpoints: {snapshot.added_middle_points}",
            f"update_scale: {self._format_value(snapshot.update_scale)}",
            f"snapshot_ok: {snapshot.converged}",
            "",
            f"obs_tt: {self._format_value(float(self.case.observed_travel_time))} s",
            f"cur_tt: {self._format_value(snapshot.theoretical_travel_time)} s",
            f"obj_res: {self._format_value(snapshot.objective_residual)} s",
            f"metric: {self._format_value(snapshot.residual)} s",
            f"delta: {self._format_value(snapshot.residual_delta, show_sign=True)} s",
            f"ratio: {self._format_value(snapshot.relative_residual_delta)}",
            f"tol: {self._format_value(snapshot.convergence_tolerance)} s",
            "",
            "keys: up/down candidate",
            "keys: left/right iter",
            "keys: shift+left/right x10",
        ]
        info_lines.extend(_candidate_annotation_lines())
        self.info_text.set_text("\n".join(info_lines))

        x_iter = float(snapshot.iteration)
        self._primary_vline.set_xdata([x_iter, x_iter])
        self._secondary_vline.set_xdata([x_iter, x_iter])
        self.figure.canvas.draw_idle()

    def _render_movement_arrows(self, snapshot: CandidateIterationSnapshot) -> None:
        """Draw arrows that show how each vertex moved from the previous iteration."""

        for annotation in self.movement_annotations:
            try:
                annotation.remove()
            except ValueError:
                pass
        self.movement_annotations = []

        if snapshot.previous_ray_path.shape != snapshot.ray_path.shape:
            return

        displacements = np.linalg.norm(snapshot.ray_path - snapshot.previous_ray_path, axis=1)
        for previous_point, current_point, displacement in zip(
            snapshot.previous_ray_path,
            snapshot.ray_path,
            displacements,
            strict=True,
        ):
            if displacement <= 1.0e-12:
                continue
            annotation = self.layout.main_axis.annotate(
                "",
                xy=(current_point[0], current_point[2]),
                xytext=(previous_point[0], previous_point[2]),
                arrowprops={
                    "arrowstyle": "->",
                    "linestyle": "--",
                    "linewidth": 1.0,
                    "color": "#5b9bd5",
                    "alpha": 0.75,
                    "shrinkA": 0.0,
                    "shrinkB": 0.0,
                },
            )
            self.movement_annotations.append(annotation)


def create_case_figure(result: TraceCandidateCaseResult) -> Figure:
    """Create the interactive matplotlib figure for one traced-candidate result."""

    figure, layout = create_standard_experiment_figure(figsize=(16.6, 10.0))
    viewer = Step2CandidateIterationViewer(figure=figure, layout=layout, result_set=result)
    setattr(figure, "_step2_candidate_iteration_viewer", viewer)
    return figure


def create_figure(case_path: Path = DEFAULT_CASE_PATH):
    """Load a case path and return the ready-to-show trace-candidate figure."""

    return create_case_figure(run_case(case_path))


def build_argument_parser() -> argparse.ArgumentParser:
    """Build the CLI parser for the step2-b trace-candidate viewer."""

    parser = argparse.ArgumentParser(description="Render the step2-b trace-candidate visualizer")
    parser.add_argument("--case-path", type=Path, default=DEFAULT_CASE_PATH, help="Input JSON case path")
    parser.add_argument("--save-path", type=Path, default=None, help="Optional output image path")
    parser.add_argument("--no-show", action="store_true", help="Do not open an interactive matplotlib window")
    return parser


def main() -> int:
    """Run the step2-b trace-candidate viewer as a script."""

    args = build_argument_parser().parse_args()
    figure = create_figure(case_path=args.case_path)
    return save_or_show_figure(figure, save_path=args.save_path, no_show=args.no_show)


if __name__ == "__main__":
    raise SystemExit(main())
