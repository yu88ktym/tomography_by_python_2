from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import matplotlib.pyplot as plt
import numpy as np
from numpy.typing import NDArray

from seismic_tomography.experiments.viewer_layout import (
    build_layer_velocity_profile,
    collect_legend_entries,
    create_standard_experiment_figure,
    plot_convergence_history,
    plot_velocity_profile,
    render_external_legend,
)


@dataclass(frozen=True, slots=True)
class PlaceholderVelocityLayer:
    depth_top: float
    depth_bottom: float
    vp: float
    vs: float


@dataclass(frozen=True, slots=True)
class PlaceholderDiscontinuity:
    name: str
    depth: float


@dataclass(frozen=True, slots=True)
class PlaceholderPathLine:
    label: str
    points: NDArray[np.float64]
    color: str
    linestyle: str = "-"
    marker: str = "o"
    linewidth: float = 2.0
    zorder: int = 3


@dataclass(frozen=True, slots=True)
class PlaceholderPointMarker:
    label: str
    point: tuple[float, float]
    color: str
    size: float = 80.0
    edgecolor: str | None = None
    linewidth: float = 0.8
    zorder: int = 5


@dataclass(frozen=True, slots=True)
class PlaceholderDiagnostic:
    iteration: int
    residual: float
    residual_delta: float
    convergence_tolerance: float


@dataclass(frozen=True, slots=True)
class PlaceholderSkeletonSpec:
    title: str
    info_lines: tuple[str, ...]
    velocity_layers: tuple[PlaceholderVelocityLayer, ...]
    path_lines: tuple[PlaceholderPathLine, ...]
    point_markers: tuple[PlaceholderPointMarker, ...]
    diagnostics: tuple[PlaceholderDiagnostic, ...]
    discontinuities: tuple[PlaceholderDiscontinuity, ...] = ()
    x_label: str = "colatitude offset [km]"
    y_label: str = "depth [km]"
    velocity_title: str = "velocity profile"
    velocity_xlabel: str = "velocity [km/s]"
    primary_metric_title: str = "RMS delta / tolerance"
    secondary_metric_title: str = "RMS residual history"
    primary_metric_label: str = "residual delta"
    secondary_metric_label: str = "residual"
    tolerance_label: str = "tolerance"
    metric_x_label: str = "iteration"


def create_placeholder_skeleton_figure(spec: PlaceholderSkeletonSpec):
    figure, layout = create_standard_experiment_figure()
    axis = layout.main_axis

    all_depths: list[float] = []
    all_offsets: list[float] = []

    for discontinuity in spec.discontinuities:
        axis.axhline(discontinuity.depth, color="#888888", linestyle="--", linewidth=1.0)
        axis.text(
            0.02,
            discontinuity.depth,
            f"{discontinuity.name} ({discontinuity.depth:.1f} km)",
            transform=axis.get_yaxis_transform(),
            va="bottom",
            ha="left",
            color="#555555",
        )
        all_depths.append(discontinuity.depth)

    for path_line in spec.path_lines:
        axis.plot(
            path_line.points[:, 0],
            path_line.points[:, 1],
            color=path_line.color,
            linestyle=path_line.linestyle,
            linewidth=path_line.linewidth,
            marker=path_line.marker,
            label=path_line.label,
            zorder=path_line.zorder,
        )
        all_offsets.extend(path_line.points[:, 0].tolist())
        all_depths.extend(path_line.points[:, 1].tolist())

    for point_marker in spec.point_markers:
        scatter_kwargs = {
            "s": point_marker.size,
            "color": point_marker.color,
            "label": point_marker.label,
            "zorder": point_marker.zorder,
        }
        if point_marker.edgecolor is not None:
            scatter_kwargs["edgecolor"] = point_marker.edgecolor
            scatter_kwargs["linewidth"] = point_marker.linewidth
        axis.scatter([point_marker.point[0]], [point_marker.point[1]], **scatter_kwargs)
        all_offsets.append(point_marker.point[0])
        all_depths.append(point_marker.point[1])

    axis.set_title(spec.title)
    axis.set_xlabel(spec.x_label)
    axis.set_ylabel(spec.y_label)
    axis.invert_yaxis()
    axis.grid(True, alpha=0.3)

    min_offset = min(all_offsets) if all_offsets else 0.0
    max_offset = max(all_offsets) if all_offsets else 1.0
    min_depth = min(all_depths) if all_depths else 0.0
    max_depth = max(all_depths) if all_depths else 1.0
    offset_margin = 0.08 * max(max_offset - min_offset, 1.0)
    depth_margin = 0.08 * max(max_depth - min_depth, 1.0)
    axis.set_xlim(min_offset - offset_margin, max_offset + offset_margin)
    axis.set_ylim(max_depth + depth_margin, min_depth - depth_margin)

    depths, p_velocities, s_velocities = build_layer_velocity_profile(spec.velocity_layers)
    plot_velocity_profile(
        layout.velocity_axis,
        depths,
        p_velocities,
        s_velocities,
        title=spec.velocity_title,
        xlabel=spec.velocity_xlabel,
        use_step_plot=True,
        y_limits=axis.get_ylim(),
    )

    legend_handles, legend_labels = collect_legend_entries(axis, layout.velocity_axis)
    render_external_legend(layout.legend_axis, legend_handles, legend_labels, title="Legend")

    layout.info_axis.text(
        0.0,
        1.0,
        "\n".join(spec.info_lines),
        va="top",
        ha="left",
        family="monospace",
    )

    plot_convergence_history(
        layout.primary_metric_axis,
        layout.secondary_metric_axis,
        spec.diagnostics,
        primary_title=spec.primary_metric_title,
        secondary_title=spec.secondary_metric_title,
        primary_label=spec.primary_metric_label,
        secondary_label=spec.secondary_metric_label,
        tolerance_label=spec.tolerance_label,
        x_label=spec.metric_x_label,
    )

    return figure


def save_or_show_figure(figure, *, save_path: Path | None, no_show: bool) -> int:
    if save_path is not None:
        save_path.parent.mkdir(parents=True, exist_ok=True)
        figure.savefig(save_path, dpi=150, bbox_inches="tight")
    if no_show:
        plt.close(figure)
        return 0
    plt.show()
    return 0
