from __future__ import annotations

if __package__ is None or __package__ == "":
    import sys
    from pathlib import Path as _BootstrapPath

    sys.path.insert(0, str(_BootstrapPath(__file__).resolve().parents[3]))

import argparse
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

import numpy as np
from matplotlib.figure import Figure
from matplotlib.widgets import Button
from numpy.typing import NDArray

from experiments.shared.initial_ray_family_case import TemplateRuleCase
from experiments.shared.ray_tracing_case import (
    DiscontinuityCase,
    SolverCaseSettings,
    _as_float,
    _as_mapping,
    _as_point3,
    _as_sequence,
    _normalize_phase,
)
from experiments.shared.viewer import save_or_show_figure
from seismic_tomography.domain.earth_model import LayerVelocityAdjustments
from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.ray_path import RayPath
from seismic_tomography.domain.ray_tracing import InitialRayFamilyBuilder, InitialRayTemplateFactory
from seismic_tomography.domain.ray_tracing.initial_ray_template_factory import (
    source_initialization_label,
    strip_source_initialization_suffix,
)
from seismic_tomography.domain.ray_tracing.ray_tracing_factory import copy_ray_path
from seismic_tomography.experiments.viewer_layout import (
    StandardExperimentAxes,
    collect_legend_entries,
    create_standard_experiment_figure,
    plot_convergence_history,
    plot_velocity_profile,
    render_external_legend,
)
from seismic_tomography.settings import THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE

Path3 = NDArray[np.float64]

DEFAULT_CASE_PATH = Path(__file__).resolve().parent / "cases" / "conrad_moho_seed_iteration.json"


def _as_float_tuple(values: object, field_name: str) -> tuple[float, ...]:
    if isinstance(values, (str, bytes)) or not isinstance(values, Sequence):
        raise ValueError(f"{field_name} must be a numeric sequence")
    return tuple(_as_float(value, field_name) for value in cast(Sequence[object], values))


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
                _normalize_phase(phase): _as_float(value, f"{field_name}.perturbations_by_layer[{layer_key}].{phase}")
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
        if not np.all(np.isfinite(p_velocity_array)) or not np.all(np.isfinite(s_velocity_array)):
            raise ValueError("velocity_model p/s velocities must be finite")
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
class Step1PseudoBendingAndSnellCase:
    case_id: str
    phase: str
    source: NDArray[np.float64]
    receiver: NDArray[np.float64]
    velocity_model: DepthProfileVelocityModelCase
    discontinuities: tuple[DiscontinuityCase, ...]
    template_rules: tuple[TemplateRuleCase, ...]
    observed_travel_time: float
    solver: SolverCaseSettings

    def __post_init__(self) -> None:
        if not self.case_id.strip():
            raise ValueError("case_id must not be empty")
        if self.source.shape != (3,) or self.receiver.shape != (3,):
            raise ValueError("source and receiver must be 3-D points")
        if len(self.template_rules) == 0:
            raise ValueError("template_rules must not be empty")
        if not np.isfinite(self.observed_travel_time) or self.observed_travel_time <= 0.0:
            raise ValueError("observed_travel_time must be positive")

    def build_earth_model(self) -> EarthModel:
        return self.velocity_model.build_earth_model(self.discontinuities)

    def build_generation_rules(self):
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
    def from_mapping(cls, raw: Mapping[str, object]) -> Step1PseudoBendingAndSnellCase:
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
        return cls(
            case_id=str(raw["case_id"]).strip(),
            phase=_normalize_phase(raw["phase"]),
            source=_as_point3(raw["source"], "source"),
            receiver=_as_point3(raw["receiver"], "receiver"),
            velocity_model=DepthProfileVelocityModelCase.from_mapping(velocity_model_raw),
            discontinuities=discontinuities,
            template_rules=template_rules,
            observed_travel_time=_as_float(raw["observed_travel_time"], "observed_travel_time"),
            solver=SolverCaseSettings.from_mapping(None if solver_raw is None else _as_mapping(solver_raw, "solver")),
        )


def load_step1_case(json_path: Path) -> Step1PseudoBendingAndSnellCase:
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping):
        raise ValueError("root must be an object")
    return Step1PseudoBendingAndSnellCase.from_mapping(cast(Mapping[str, object], payload))


@dataclass(frozen=True, slots=True)
class CandidateIterationSnapshot:
    iteration: int
    ray_path: Path3
    previous_ray_path: Path3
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
class CandidateTraceResult:
    candidate_name: str
    template_kind: str
    initial_ray_path: RayPath
    final_ray_path: RayPath
    snapshots: tuple[CandidateIterationSnapshot, ...]
    final_objective_residual: float
    converged: bool
    stop_reason: str | None


@dataclass(frozen=True, slots=True)
class PseudoBendingAndSnellCaseResult:
    case: Step1PseudoBendingAndSnellCase
    earth_model: EarthModel
    candidate_results: tuple[CandidateTraceResult, ...]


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


def _candidate_hint(candidate_name: str) -> str:
    normalized_name = _candidate_base_name(candidate_name).lower()
    if "direct" in normalized_name:
        return "straight seed from receiver to source"
    if "turning below conrad" in normalized_name:
        return "turning path that enters below Conrad and turns in the lower crust"
    if "turning below moho" in normalized_name:
        return "turning path that enters below Moho and turns in the upper mantle"
    return "independent seed traced with pseudo-bending + Snell"


def _candidate_base_name(candidate_name: str) -> str:
    return strip_source_initialization_suffix(candidate_name)


def _candidate_source_initialization_label(candidate_name: str) -> str:
    return source_initialization_label(candidate_name)


def _stop_reason_label(stop_reason: str | None) -> str:
    if stop_reason == "converged":
        return "converged"
    if stop_reason == "projected_no_progress_stall":
        return "projected no progress after topology projection"
    if stop_reason == "max_iterations_reached":
        return "max iterations reached"
    if stop_reason is None:
        return "unknown"
    return stop_reason


def _convergence_plot_labels(convergence_mode: str) -> tuple[str, str, str, str]:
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


def _objective_residual(theoretical_travel_time: float, observed_travel_time: float) -> float:
    return abs(float(theoretical_travel_time) - float(observed_travel_time))


def _metric_value(theoretical_travel_time: float, objective_residual: float, convergence_mode: str) -> float:
    if convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE:
        return float(theoretical_travel_time)
    return float(objective_residual)


def _build_initial_snapshot(initial_ray_path: RayPath, case: Step1PseudoBendingAndSnellCase, earth_model: EarthModel) -> CandidateIterationSnapshot:
    initial_path = copy_ray_path(initial_ray_path)
    initial_path.cal_travel_time(earth_model)
    objective_residual = _objective_residual(initial_path.travel_time, case.observed_travel_time)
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


def _snapshot_from_solver_diagnostic(diagnostic: Any) -> CandidateIterationSnapshot:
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


def _trace_one_candidate(case: Step1PseudoBendingAndSnellCase, earth_model: EarthModel, candidate: Any) -> CandidateTraceResult:
    initial_ray_path = copy_ray_path(candidate.seed_ray_path)
    initial_snapshot = _build_initial_snapshot(initial_ray_path, case=case, earth_model=earth_model)

    ray_tracer = case.solver.build_factory(earth_model)
    final_ray_path, diagnostics = ray_tracer.create_ray_from_seed(
        candidate.seed_ray_path,
        observed_travel_time=case.observed_travel_time,
    )
    snapshots = (initial_snapshot,) + tuple(_snapshot_from_solver_diagnostic(diagnostic) for diagnostic in diagnostics)
    final_snapshot = snapshots[-1]
    return CandidateTraceResult(
        candidate_name=str(candidate.name),
        template_kind=str(candidate.template_kind),
        initial_ray_path=initial_ray_path,
        final_ray_path=copy_ray_path(final_ray_path),
        snapshots=snapshots,
        final_objective_residual=float(final_snapshot.objective_residual),
        converged=bool(final_snapshot.converged),
        stop_reason=None if ray_tracer.last_stop_reason is None else str(ray_tracer.last_stop_reason),
    )


def run_case(case_path: Path = DEFAULT_CASE_PATH) -> PseudoBendingAndSnellCaseResult:
    case = load_step1_case(case_path)
    earth_model = case.build_earth_model()
    templates = InitialRayTemplateFactory(
        earth_model,
        boundary_source_split_distance_km=case.solver.boundary_source_split_distance_km,
    ).create_templates(
        source_point=case.source,
        receiver_point=case.receiver,
        rules=case.build_generation_rules(),
    )
    candidates = InitialRayFamilyBuilder().build_candidates(templates, phase=case.phase)
    candidate_results = tuple(_trace_one_candidate(case=case, earth_model=earth_model, candidate=candidate) for candidate in candidates)
    return PseudoBendingAndSnellCaseResult(case=case, earth_model=earth_model, candidate_results=candidate_results)


class Step1CandidateIterationViewer:
    def __init__(self, figure: Figure, layout: StandardExperimentAxes, result_set: PseudoBendingAndSnellCaseResult):
        self.figure = figure
        self.layout = layout
        self.result_set = result_set
        self.case = result_set.case
        self.results = result_set.candidate_results
        self.current_result_index = 0
        self.current_iteration_indices = [max(len(result.snapshots) - 1, 0) for result in self.results]
        self.current_index = self.current_iteration_indices[self.current_result_index]
        self.result = self.results[self.current_result_index]
        self.shift_pressed = False
        self.movement_annotations: list[Any] = []

        self.layout.info_axis.axis("off")
        self.info_text = self.layout.info_axis.text(
            0.0,
            1.0,
            "",
            va="top",
            ha="left",
            fontsize=10,
            family="monospace",
        )

        self.previous_candidate_button = Button(self.figure.add_axes((0.10, 0.01, 0.07, 0.04)), "seed ↑")
        self.next_candidate_button = Button(self.figure.add_axes((0.18, 0.01, 0.07, 0.04)), "seed ↓")
        self.previous_iteration_button = Button(self.figure.add_axes((0.34, 0.01, 0.08, 0.04)), "iter ←")
        self.next_iteration_button = Button(self.figure.add_axes((0.43, 0.01, 0.08, 0.04)), "iter →")

        self.previous_candidate_button.on_clicked(self.on_previous_candidate)
        self.next_candidate_button.on_clicked(self.on_next_candidate)
        self.previous_iteration_button.on_clicked(self.on_previous_iteration)
        self.next_iteration_button.on_clicked(self.on_next_iteration)

        self.figure.canvas.mpl_connect("key_press_event", self.on_key_press)
        self.figure.canvas.mpl_connect("key_release_event", self.on_key_release)

        self.current_line = None
        self._primary_vline = None
        self._secondary_vline = None

        self._render_candidate()
        self.render()

    def on_key_press(self, event: Any) -> None:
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
        key = str(event.key).lower() if event.key is not None else ""
        if "shift" in key:
            self.shift_pressed = False

    def on_previous_candidate(self, event: Any) -> None:
        self._switch_candidate(-1)

    def on_next_candidate(self, event: Any) -> None:
        self._switch_candidate(1)

    def on_previous_iteration(self, event: Any) -> None:
        self._move_iteration(-self._iteration_step(event))

    def on_next_iteration(self, event: Any) -> None:
        self._move_iteration(self._iteration_step(event))

    def _iteration_step(self, event: Any) -> int:
        if self.shift_pressed:
            return 10
        event_key = getattr(event, "key", None)
        if event_key is not None and "shift" in str(event_key).lower():
            return 10
        return 1

    def _switch_candidate(self, delta: int) -> None:
        if len(self.results) <= 1:
            return
        next_index = int(np.clip(self.current_result_index + delta, 0, len(self.results) - 1))
        if next_index == self.current_result_index:
            return
        self.current_result_index = next_index
        self._render_candidate()
        self.render()

    def _move_iteration(self, delta: int) -> None:
        self.current_index = int(np.clip(self.current_index + delta, 0, len(self.result.snapshots) - 1))
        self.current_iteration_indices[self.current_result_index] = self.current_index
        self.render()

    def _render_candidate(self) -> None:
        self.result = self.results[self.current_result_index]
        self.current_index = min(
            self.current_iteration_indices[self.current_result_index],
            len(self.result.snapshots) - 1,
        )
        self.current_iteration_indices[self.current_result_index] = self.current_index

        main_axis = self.layout.main_axis
        main_axis.cla()
        self.movement_annotations = []

        color, seed_linestyle = _style_for(self.result.candidate_name, self.result.template_kind)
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
            self.result.initial_ray_path.ray_path[:, 0],
            self.result.initial_ray_path.ray_path[:, 2],
            linestyle=seed_linestyle,
            linewidth=1.5,
            color=color,
            alpha=0.4,
            marker="o",
            label=f"{self.result.candidate_name} seed",
        )
        main_axis.plot(
            self.result.final_ray_path.ray_path[:, 0],
            self.result.final_ray_path.ray_path[:, 2],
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
        main_axis.set_title(f"step1-c pseudo-bending + Snell: {self.case.case_id}")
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
        path_arrays = [
            self.result.initial_ray_path.ray_path,
            self.result.final_ray_path.ray_path,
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
        if not np.isfinite(value):
            return "nan"
        sign = "+" if show_sign else ""
        return f"{value:{sign}.{digits}f}"

    def _metric_label(self) -> str:
        if self.case.solver.ray_tracing_convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE:
            return "convergence_metric (T_theory)"
        return "convergence_metric (objective residual)"

    def render(self) -> None:
        snapshot = self.result.snapshots[self.current_index]
        self.current_line.set_data(snapshot.ray_path[:, 0], snapshot.ray_path[:, 2])
        self._render_movement_arrows(snapshot)

        info_lines = [
            f"case_id: {self.case.case_id}",
            f"phase: {self.case.phase}",
            f"seed_index: {self.current_result_index + 1}/{len(self.results)}",
            f"candidate: {self.result.candidate_name}",
            f"source_initialization: {_candidate_source_initialization_label(self.result.candidate_name)}",
            f"template_kind: {self.result.template_kind}",
            f"candidate_meaning: {_candidate_hint(self.result.candidate_name)}",
            "",
            f"convergence_mode: {self.case.solver.ray_tracing_convergence_mode}",
            f"source_split_dist: {self.case.solver.boundary_source_split_distance_km:.6f} km",
            f"iteration: {snapshot.iteration}/{len(self.result.snapshots) - 1}",
            f"current_points: {snapshot.ray_path.shape[0]}",
            f"subdivisions: {snapshot.subdivision_count}",
            f"added_midpoints: {snapshot.added_middle_points}",
            f"update_scale: {self._format_value(snapshot.update_scale)}",
            f"converged: {snapshot.converged}",
            f"stop_reason: {_stop_reason_label(self.result.stop_reason)}",
            "",
            f"observed_tt: {self._format_value(self.case.observed_travel_time)} s",
            f"current_tt: {self._format_value(snapshot.theoretical_travel_time)} s",
            f"objective_residual: {self._format_value(snapshot.objective_residual)} s",
            f"{self._metric_label()}: {self._format_value(snapshot.residual)} s",
            f"metric_delta: {self._format_value(snapshot.residual_delta, show_sign=True)} s",
            f"metric_ratio: {self._format_value(snapshot.relative_residual_delta)}",
            f"tolerance: {self._format_value(snapshot.convergence_tolerance)} s",
            f"final_objective_residual: {self._format_value(self.result.final_objective_residual)} s",
            "",
            "Up / Down or seed buttons: switch seed",
            "Left / Right or iter buttons: move iteration",
            "Shift+Left/Right or Shift+click: +/-10 iterations",
        ]
        self.info_text.set_text("\n".join(info_lines))

        x_iter = float(snapshot.iteration)
        self._primary_vline.set_xdata([x_iter, x_iter])
        self._secondary_vline.set_xdata([x_iter, x_iter])
        self.figure.canvas.draw_idle()

    def _render_movement_arrows(self, snapshot: CandidateIterationSnapshot) -> None:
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


def create_case_figure(result_set: PseudoBendingAndSnellCaseResult) -> Figure:
    figure, layout = create_standard_experiment_figure(figsize=(15.8, 9.3))
    viewer = Step1CandidateIterationViewer(figure=figure, layout=layout, result_set=result_set)
    setattr(figure, "_step1_candidate_iteration_viewer", viewer)
    return figure


def create_figure(case_path: Path = DEFAULT_CASE_PATH) -> Figure:
    return create_case_figure(run_case(case_path))


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Render the step1-c pseudo-bending + Snell visualizer")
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
