"""Interactive preview of step2-a initial-ray template families.

The viewer renders the seed geometries used before pseudo-bending so readers can
connect each candidate to a seismological phase family such as P, pP, or turning
branches below Conrad and Moho.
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

from experiments.shared.viewer import save_or_show_figure
from experiments.test_step2.step2_case import Step2Case, load_step2_case
from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.ray_tracing import InitialRayTemplate, InitialRayTemplateFactory
from seismic_tomography.experiments.viewer_layout import (
    collect_legend_entries,
    create_standard_experiment_figure,
    plot_velocity_profile,
    render_external_legend,
)

DEFAULT_CASE_PATH = Path(__file__).resolve().parent / "cases" / "two_boundary_template_family.json"


@dataclass(frozen=True, slots=True)
class TemplatePreviewResult:
    """Bundle one preview case with its Earth model and generated seed templates."""

    case: Step2Case
    earth_model: EarthModel
    templates: tuple[InitialRayTemplate, ...]


def _style_for(template_name: str, template_kind: str) -> tuple[str, str]:
    """Map template families to stable styles for seismological comparison."""

    normalized_name = template_name.lower()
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


def _phase_family_for_template(template_name: str) -> str:
    """Collapse template names into browseable phase families such as P or pP."""

    first_token = template_name.split(maxsplit=1)[0].strip()
    if first_token.lower() == "pp":
        return "pP"
    if len(first_token) == 1:
        return first_token.upper()
    return first_token


def run_case(case_path: Path = DEFAULT_CASE_PATH) -> TemplatePreviewResult:
    """Load a step2-a case and build the seed template family for preview."""

    case = load_step2_case(case_path)
    earth_model = case.build_earth_model()
    templates = tuple(
        InitialRayTemplateFactory(
            earth_model,
            boundary_source_split_distance_km=case.solver.boundary_source_split_distance_km,
        ).create_templates(
            source_point=case.source,
            receiver_point=case.receiver,
            rules=case.build_generation_rules(),
        )
    )
    return TemplatePreviewResult(case=case, earth_model=earth_model, templates=templates)


class Step2InitialRayFamilyViewer:
    """Inspect how initial candidate families are seeded before ray tracing."""

    def __init__(self, result_set: TemplatePreviewResult):
        """Prepare the figure and phase-family navigation state."""

        self.result_set = result_set
        self.case = result_set.case
        self.figure, self.layout = create_standard_experiment_figure()
        self.templates_by_phase = self._group_templates_by_phase(result_set.templates)
        self.phase_names = list(self.templates_by_phase)
        default_phase = self.case.phase if self.case.phase in self.templates_by_phase else self.phase_names[0]
        self.current_phase_index = self.phase_names.index(default_phase)

        self.layout.info_axis.axis("off")
        self.info_text = self.layout.info_axis.text(
            0.0,
            1.0,
            "",
            va="top",
            ha="left",
            family="monospace",
        )
        self.figure.canvas.mpl_connect("key_press_event", self.on_key_press)

        self.render()

    def on_key_press(self, event: Any) -> None:
        """Switch between phase families with the keyboard."""

        key = str(getattr(event, "key", "")).lower()
        if key == "up":
            self._switch_phase(-1)
            return
        if key == "down":
            self._switch_phase(1)

    @property
    def current_phase_name(self) -> str:
        """Return the currently displayed phase family label."""

        return self.phase_names[self.current_phase_index]

    @property
    def current_templates(self) -> tuple[InitialRayTemplate, ...]:
        """Return the seed templates that belong to the active phase family."""

        return self.templates_by_phase[self.current_phase_name]

    def _switch_phase(self, delta: int) -> None:
        """Advance to another phase family and redraw the preview."""

        if len(self.phase_names) <= 1:
            return
        self.current_phase_index = (self.current_phase_index + delta) % len(self.phase_names)
        self.render()

    def _group_templates_by_phase(
        self,
        templates: tuple[InitialRayTemplate, ...],
    ) -> dict[str, tuple[InitialRayTemplate, ...]]:
        """Group seed templates by phase family so P and pP can be browsed separately."""

        grouped_templates: dict[str, list[InitialRayTemplate]] = {}
        for template in templates:
            phase_family = _phase_family_for_template(template.name)
            grouped_templates.setdefault(phase_family, []).append(template)
        return {phase_family: tuple(group) for phase_family, group in grouped_templates.items()}

    def _family_description(self) -> str:
        """Summarize the active family in phase-language familiar to seismologists."""

        if self.current_phase_name == "pP":
            return "pP direct / turning below Conrad / turning below Moho"
        if self.current_phase_name == "P":
            return "P direct / turning below Conrad / turning below Moho"
        return ", ".join(template.name for template in self.current_templates)

    def render(self) -> None:
        """Render seed geometry, velocity profile, and family summary panels."""

        main_axis = self.layout.main_axis
        info_axis = self.layout.info_axis
        primary_axis = self.layout.primary_metric_axis
        secondary_axis = self.layout.secondary_metric_axis

        main_axis.cla()
        info_axis.cla()
        info_axis.axis("off")
        primary_axis.cla()
        secondary_axis.cla()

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

        stacked_paths: list[np.ndarray] = []
        for template in self.current_templates:
            color, linestyle = _style_for(template.name, template.template_kind)
            main_axis.plot(
                template.anchor_points[:, 0],
                template.anchor_points[:, 2],
                linestyle=linestyle,
                linewidth=2.1,
                color=color,
                marker="o",
                alpha=0.9,
                label=template.name,
            )
            stacked_paths.append(template.anchor_points)

        main_axis.scatter([self.case.receiver[0]], [self.case.receiver[2]], color="#2ca02c", s=80, label="receiver", zorder=7)
        main_axis.scatter([self.case.source[0]], [self.case.source[2]], color="#ff7f0e", s=80, label="source", zorder=7)
        main_axis.set_title(f"step2-a initial ray family preview: {self.case.case_id} [{self.current_phase_name}]")
        main_axis.set_xlabel("colatitude offset [km]")
        main_axis.set_ylabel("depth [km]")
        main_axis.grid(True, alpha=0.3)
        main_axis.invert_yaxis()

        all_points = np.vstack(tuple(stacked_paths))
        min_colatitude = float(np.min(all_points[:, 0]))
        max_colatitude = float(np.max(all_points[:, 0]))
        min_depth = float(np.min(all_points[:, 2]))
        max_depth = float(np.max(all_points[:, 2]))
        colatitude_margin = 0.06 * max(max_colatitude - min_colatitude, 1.0)
        depth_margin = 0.08 * max(max_depth - min_depth, 1.0)
        main_axis.set_xlim(min_colatitude - colatitude_margin, max_colatitude + colatitude_margin)
        main_axis.set_ylim(max_depth + depth_margin, min_depth - depth_margin)

        profile_depths, p_velocities, s_velocities = self.case.velocity_profile_arrays
        plot_velocity_profile(
            self.layout.velocity_axis,
            profile_depths,
            p_velocities,
            s_velocities,
            title="velocity profile",
            xlabel="velocity [km/s]",
            use_step_plot=False,
            y_limits=main_axis.get_ylim(),
        )

        legend_handles, legend_labels = collect_legend_entries(main_axis, self.layout.velocity_axis)
        render_external_legend(self.layout.legend_axis, legend_handles, legend_labels, title="Legend")

        info_lines = [
            f"case_id: {self.case.case_id}",
            f"current_phase_family: {self.current_phase_name}",
            f"propagation_phase: {self.case.propagation_phase}",
            f"template_count: {len(self.current_templates)}",
            f"source_split_dist: {self.case.solver.boundary_source_split_distance_km:.6f} km",
            f"available_phase_families: {', '.join(self.phase_names)}",
            "controls: up/down to switch phase family",
            f"family: {self._family_description()}",
            "model: Conrad 15 km / Moho 35 km + sampled 1D profile",
            "surface reflection: pP uses source-above-surface point, then boundary crossings toward receiver",
        ]
        self.info_text = info_axis.text(0.0, 1.0, "\n".join(info_lines), va="top", ha="left", family="monospace")

        candidate_labels = [template.name for template in self.current_templates]
        point_counts = [template.anchor_points.shape[0] for template in self.current_templates]
        deepest_depths = [float(np.max(template.anchor_points[:, 2])) for template in self.current_templates]
        candidate_colors = [_style_for(template.name, template.template_kind)[0] for template in self.current_templates]

        primary_axis.bar(candidate_labels, point_counts, color=candidate_colors, alpha=0.85)
        primary_axis.set_title(f"seed point counts [{self.current_phase_name}]", fontsize=10)
        primary_axis.set_xlabel("candidate")
        primary_axis.set_ylabel("point count")
        primary_axis.grid(True, axis="y", alpha=0.3)
        primary_axis.tick_params(axis="x", rotation=35)

        secondary_axis.bar(candidate_labels, deepest_depths, color=candidate_colors, alpha=0.85)
        secondary_axis.set_title(f"seed deepest depth by candidate [{self.current_phase_name}]", fontsize=10)
        secondary_axis.set_xlabel("candidate")
        secondary_axis.set_ylabel("depth [km]")
        secondary_axis.grid(True, axis="y", alpha=0.3)
        secondary_axis.tick_params(axis="x", rotation=35)

        self.figure.canvas.draw_idle()


def create_case_figure(result: TemplatePreviewResult):
    """Create the matplotlib figure for one prepared template-preview result."""

    viewer = Step2InitialRayFamilyViewer(result)
    viewer.figure._step2_initial_ray_family_viewer = viewer
    return viewer.figure


def create_figure(case_path: Path = DEFAULT_CASE_PATH):
    """Load a case path and return the ready-to-show template-preview figure."""

    return create_case_figure(run_case(case_path))


def build_argument_parser() -> argparse.ArgumentParser:
    """Build the CLI parser for the step2-a template preview."""

    parser = argparse.ArgumentParser(description="Render the step2-a initial-ray family visualizer")
    parser.add_argument("--case-path", type=Path, default=DEFAULT_CASE_PATH, help="Input JSON case path")
    parser.add_argument("--save-path", type=Path, default=None, help="Optional output image path")
    parser.add_argument("--no-show", action="store_true", help="Do not open an interactive matplotlib window")
    return parser


def main() -> int:
    """Run the step2-a template preview as a script."""

    args = build_argument_parser().parse_args()
    figure = create_figure(case_path=args.case_path)
    return save_or_show_figure(figure, save_path=args.save_path, no_show=args.no_show)


if __name__ == "__main__":
    raise SystemExit(main())
