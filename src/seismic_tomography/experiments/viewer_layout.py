from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure


@dataclass(frozen=True, slots=True)
class StandardExperimentAxes:
    legend_axis: Axes
    main_axis: Axes
    velocity_axis: Axes
    info_axis: Axes
    primary_metric_axis: Axes
    secondary_metric_axis: Axes


def create_standard_experiment_figure(
    *,
    figsize: tuple[float, float] = (15.2, 9.2),
) -> tuple[Figure, StandardExperimentAxes]:
    figure = plt.figure(figsize=figsize)
    outer_grid = figure.add_gridspec(
        2,
        3,
        width_ratios=(1.2, 6.0, 2.4),
        height_ratios=(3.0, 1.35),
        left=0.04,
        right=0.985,
        bottom=0.07,
        top=0.94,
        wspace=0.22,
        hspace=0.28,
    )

    legend_axis = figure.add_subplot(outer_grid[:, 0])
    legend_axis.axis("off")

    top_center_grid = outer_grid[0, 1].subgridspec(1, 2, width_ratios=(4.3, 1.5), wspace=0.22)
    main_axis = figure.add_subplot(top_center_grid[0, 0])
    velocity_axis = figure.add_subplot(top_center_grid[0, 1], sharey=main_axis)

    info_axis = figure.add_subplot(outer_grid[0, 2])
    info_axis.axis("off")

    bottom_grid = outer_grid[1, 1:].subgridspec(1, 2, wspace=0.28)
    primary_metric_axis = figure.add_subplot(bottom_grid[0, 0])
    secondary_metric_axis = figure.add_subplot(bottom_grid[0, 1])

    return figure, StandardExperimentAxes(
        legend_axis=legend_axis,
        main_axis=main_axis,
        velocity_axis=velocity_axis,
        info_axis=info_axis,
        primary_metric_axis=primary_metric_axis,
        secondary_metric_axis=secondary_metric_axis,
    )


def collect_legend_entries(*axes: Axes) -> tuple[list[object], list[str]]:
    handles: list[object] = []
    labels: list[str] = []
    seen_labels: set[str] = set()
    for axis in axes:
        axis_handles, axis_labels = axis.get_legend_handles_labels()
        for handle, label in zip(axis_handles, axis_labels, strict=True):
            if not label or label.startswith("_") or label in seen_labels:
                continue
            handles.append(handle)
            labels.append(label)
            seen_labels.add(label)
    return handles, labels


def render_external_legend(
    legend_axis: Axes,
    handles: Sequence[object],
    labels: Sequence[str],
    *,
    title: str = "Legend",
) -> None:
    legend_axis.cla()
    legend_axis.axis("off")
    if not handles:
        return
    legend_axis.legend(
        handles,
        labels,
        loc="upper left",
        frameon=False,
        title=title,
        borderaxespad=0.0,
        labelspacing=0.9,
        handlelength=2.4,
    )


def build_layer_velocity_profile(
    velocity_layers: Sequence[object],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    if not velocity_layers:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)

    depths = [float(velocity_layers[0].depth_top)]
    p_velocities = [float(velocity_layers[0].vp)]
    s_velocities = [float(velocity_layers[0].vs)]

    for layer in velocity_layers:
        depths.append(float(layer.depth_bottom))
        p_velocities.append(float(layer.vp))
        s_velocities.append(float(layer.vs))

    return (
        np.asarray(depths, dtype=np.float64),
        np.asarray(p_velocities, dtype=np.float64),
        np.asarray(s_velocities, dtype=np.float64),
    )


def plot_velocity_profile(
    velocity_axis: Axes,
    depths: np.ndarray,
    p_velocities: np.ndarray,
    s_velocities: np.ndarray,
    *,
    title: str,
    xlabel: str,
    use_step_plot: bool,
    y_limits: tuple[float, float] | None = None,
) -> None:
    velocity_axis.cla()
    velocity_axis.grid(True, alpha=0.3)
    velocity_axis.set_title(title, fontsize=11)
    velocity_axis.set_xlabel(xlabel)
    velocity_axis.tick_params(axis="y", left=False, labelleft=False)

    if depths.size == 0:
        return

    if use_step_plot:
        velocity_axis.step(p_velocities, depths, where="post", color="#d62728", linewidth=2.0, label="P profile")
        velocity_axis.step(s_velocities, depths, where="post", color="#1f77b4", linewidth=2.0, label="S profile")
    else:
        velocity_axis.plot(p_velocities, depths, color="#d62728", linewidth=2.0, marker="o", label="P profile")
        velocity_axis.plot(s_velocities, depths, color="#1f77b4", linewidth=2.0, marker="o", label="S profile")

    if y_limits is not None:
        velocity_axis.set_ylim(y_limits)


def plot_convergence_history(
    primary_axis: Axes,
    secondary_axis: Axes,
    diagnostics: Iterable[object],
    *,
    primary_title: str,
    secondary_title: str,
    primary_label: str,
    secondary_label: str,
    tolerance_label: str,
    x_label: str,
    y_label: str = "[s]",
) -> None:
    snapshots = tuple(diagnostics)

    primary_axis.cla()
    secondary_axis.cla()

    primary_axis.set_title(primary_title, fontsize=10)
    primary_axis.set_xlabel(x_label)
    primary_axis.set_ylabel(y_label)
    primary_axis.grid(True, alpha=0.3)

    secondary_axis.set_title(secondary_title, fontsize=10)
    secondary_axis.set_xlabel(x_label)
    secondary_axis.set_ylabel(y_label)
    secondary_axis.grid(True, alpha=0.3)

    if not snapshots:
        return

    iterations = np.asarray([snapshot.iteration for snapshot in snapshots], dtype=np.float64)
    residuals = np.asarray([snapshot.residual for snapshot in snapshots], dtype=np.float64)
    deltas = np.asarray([snapshot.residual_delta for snapshot in snapshots], dtype=np.float64)
    tolerance_value = next(
        (snapshot.convergence_tolerance for snapshot in snapshots if np.isfinite(snapshot.convergence_tolerance)),
        None,
    )

    finite_delta_mask = np.isfinite(deltas)
    if np.any(finite_delta_mask):
        primary_axis.plot(
            iterations[finite_delta_mask],
            deltas[finite_delta_mask],
            color="#1f77b4",
            linewidth=1.5,
            marker="o",
            markersize=4,
            label=primary_label,
        )
    if tolerance_value is not None:
        primary_axis.axhline(
            tolerance_value,
            color="#d62728",
            linestyle="--",
            linewidth=1.5,
            label=tolerance_label,
        )
    primary_axis.legend(loc="upper right", fontsize=8)

    secondary_axis.plot(
        iterations,
        residuals,
        color="#2ca02c",
        linewidth=1.5,
        marker="o",
        markersize=4,
        label=secondary_label,
    )
    secondary_axis.legend(loc="upper right", fontsize=8)
