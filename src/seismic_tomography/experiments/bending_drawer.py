from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.widgets import Button
from numpy.typing import NDArray

from seismic_tomography.experiments.viewer_layout import (
    StandardExperimentAxes,
    collect_legend_entries,
    create_standard_experiment_figure,
    plot_velocity_profile,
    render_external_legend,
)

Path3 = NDArray[np.float64]
NumberFormat = Literal["scientific", "standard"]


@dataclass(frozen=True, slots=True)
class ViewerLabels:
    title: str
    xlabel: str
    ylabel: str
    simulation_case: str
    simulation_case_index: str
    velocity_profile_title: str
    velocity_profile_xlabel: str
    iteration: str
    max_iterations: str
    stop_reason: str
    elapsed_seconds: str
    initial_subdivisions: str
    subdivisions: str
    observed_travel_time: str
    travel_time: str
    travel_time_residual: str
    residual: str
    residual_delta: str
    relative_residual_delta: str
    tolerance: str
    converged: str
    added_middle_points: str
    update_scale: str
    update_scale_range: str
    move_hint: str
    shift_hint: str
    info_font_family: str
    rms_delta_graph_title: str
    residual_graph_title: str
    graph_xlabel: str
    tolerance_line_label: str
    pair_move_hint: str


JAPANESE_FONT_CANDIDATES = (
    "Noto Sans CJK JP",
    "Noto Sans JP",
    "IPAexGothic",
    "IPAGothic",
    "TakaoGothic",
    "VL Gothic",
    "Yu Gothic",
    "Hiragino Sans",
    "MS Gothic",
)


def resolve_viewer_labels(in_japanese: bool) -> ViewerLabels:
    """フラグと利用可能フォントに応じて UI 表示言語を切り替えます."""
    available_fonts = {font.name for font in font_manager.fontManager.ttflist}
    if in_japanese:
        for candidate in JAPANESE_FONT_CANDIDATES:
            if candidate in available_fonts:
                plt.rcParams["font.family"] = [candidate, "DejaVu Sans"]
                plt.rcParams["axes.unicode_minus"] = False
                return ViewerLabels(
                    title="Pseudo-bending 反復ビューア",
                    xlabel="水平距離 [km]",
                    ylabel="深さ [km]",
                    simulation_case="表示ケース",
                    simulation_case_index="ケース番号",
                    velocity_profile_title="速度構造",
                    velocity_profile_xlabel="速度 [km/s]",
                    iteration="反復回数 [回]",
                    max_iterations="MAX反復回数 [回]",
                    stop_reason="停止理由",
                    elapsed_seconds="イテレーション完了時間 [s]",
                    initial_subdivisions="初期分割数 [区間]",
                    subdivisions="現在分割数 [区間]",
                    observed_travel_time="観測走時 [s]",
                    travel_time="計算した理論走時 [s]",
                    travel_time_residual="走時残差(理論-観測) [s]",
                    residual="走時RMS残差 [s]",
                    residual_delta="走時RMS更新量 [s]",
                    relative_residual_delta="RMS残差比(今回/前回) [-]",
                    tolerance="打切り誤差 [s]",
                    converged="収束判定",
                    added_middle_points="中点追加",
                    update_scale="更新倍率 [-]",
                    update_scale_range="倍率範囲 [-]",
                    move_hint="← / → キーまたはボタンで移動",
                    shift_hint="Shift+キー/クリック: +/-10",
                    info_font_family=candidate,
                    rms_delta_graph_title="走時RMS更新量 / 打ち切り誤差の推移",
                    residual_graph_title="走時RMS残差の推移",
                    graph_xlabel="反復回数 [回]",
                    tolerance_line_label="打ち切り誤差",
                    pair_move_hint="↑ / ↓ キーでケース切替",
                )

    return ViewerLabels(
        title="Pseudo-bending Iteration Viewer",
        xlabel="horizontal distance [km]",
        ylabel="depth [km]",
        simulation_case="case",
        simulation_case_index="case index",
        velocity_profile_title="velocity profile",
        velocity_profile_xlabel="velocity [km/s]",
        iteration="iterations [count]",
        max_iterations="max iterations [count]",
        stop_reason="stop reason",
        elapsed_seconds="iteration complete [s]",
        initial_subdivisions="initial subdiv. [segments]",
        subdivisions="subdivisions [segments]",
        observed_travel_time="observed travel time [s]",
        travel_time="calculated theoretical travel time [s]",
        travel_time_residual="travel time resid. (theory-observed) [s]",
        residual="travel-time RMS [s]",
        residual_delta="travel-time RMS delta [s]",
        relative_residual_delta="RMS ratio [-]",
        tolerance="tolerance [s]",
        converged="converged",
        added_middle_points="added midpoints",
        update_scale="update scale [-]",
        update_scale_range="scale range [-]",
        move_hint="Left / Right keys or buttons: move",
        shift_hint="Shift+key/click: +/-10",
        info_font_family="monospace",
        rms_delta_graph_title="Travel-time RMS delta / tolerance history",
        residual_graph_title="Travel-time RMS residual history",
        graph_xlabel="iterations [count]",
        tolerance_line_label="tolerance",
        pair_move_hint="Up / Down: switch case",
    )


def ray_path_coordinates(ray_path: Path3) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """2 次元表示用に水平距離と深さを抜き出します."""
    return ray_path[:, 0], ray_path[:, 2]


class PseudoBendingIterationViewer:
    """matplotlib のボタン操作で pseudo-bending の反復を閲覧する UI です."""

    def __init__(self, figure: Figure, layout: StandardExperimentAxes, results: tuple[Any, ...], labels: ViewerLabels, number_format: NumberFormat):
        self.figure = figure
        self.layout = layout
        self.legend_axis = layout.legend_axis
        self.axis = layout.main_axis
        self.velocity_axis = layout.velocity_axis
        self.info_axis = layout.info_axis
        self.rms_delta_axis = layout.primary_metric_axis
        self.residual_axis = layout.secondary_metric_axis
        self.results = results
        self.labels = labels
        self.number_format = number_format
        self.current_result_index = 0
        self.current_iteration_indices = [max(len(result.snapshots) - 1, 0) for result in self.results]
        self.result = self.results[self.current_result_index]
        self.current_index = self.current_iteration_indices[self.current_result_index]
        self.shift_pressed = False
        self.movement_annotations: list[Any] = []

        self.info_axis.axis("off")
        self.info_text = self.info_axis.text(
            0.0,
            1.0,
            "",
            va="top",
            ha="left",
            fontsize=10,
            family=self.labels.info_font_family,
        )

        previous_button_axis = self.figure.add_axes((0.34, 0.01, 0.08, 0.04))
        next_button_axis = self.figure.add_axes((0.43, 0.01, 0.08, 0.04))
        self.previous_button = Button(previous_button_axis, "←")
        self.next_button = Button(next_button_axis, "→")
        self.previous_button.on_clicked(self.on_previous)
        self.next_button.on_clicked(self.on_next)

        self.figure.canvas.mpl_connect("key_press_event", self.on_key_press)
        self.figure.canvas.mpl_connect("key_release_event", self.on_key_release)

        self.current_line = None
        self._vline_rms_delta = None
        self._vline_residual = None

        self._render_case()
        self.render()

    def _render_case(self) -> None:
        self.result = self.results[self.current_result_index]
        self.current_index = min(
            self.current_iteration_indices[self.current_result_index],
            max(len(self.result.snapshots) - 1, 0),
        )
        self.current_iteration_indices[self.current_result_index] = self.current_index

        self.axis.cla()
        self.movement_annotations = []

        initial_x, initial_depth = ray_path_coordinates(self.result.initial_ray_path.ray_path)
        reference_x, reference_depth = ray_path_coordinates(self.result.reference_ray_path.ray_path)
        self.axis.plot(initial_x, initial_depth, linestyle=":", color="#999999", linewidth=1.5, label="initial")
        self.axis.plot(reference_x, reference_depth, linestyle="--", color="#d62728", linewidth=1.8, label="reference")
        self.current_line, = self.axis.plot([], [], color="#1f77b4", linewidth=2.4, marker="o", label="current")
        self.axis.scatter(
            [self.result.initial_ray_path.receiver[0]],
            [self.result.initial_ray_path.receiver[2]],
            color="#2ca02c",
            s=80,
            label="receiver",
            zorder=3,
        )
        self.axis.scatter(
            [self.result.initial_ray_path.source[0]],
            [self.result.initial_ray_path.source[2]],
            color="#ff7f0e",
            s=80,
            label="source",
            zorder=3,
        )

        case_name = self.result.simulation_parameters.name
        self.axis.set_title(f"{self.labels.title} [{case_name}]")
        self.axis.set_xlabel(self.labels.xlabel)
        self.axis.set_ylabel(self.labels.ylabel)
        self.axis.invert_yaxis()
        self.axis.grid(True, alpha=0.3)
        self._set_axis_limits()
        self._render_velocity_profile()
        legend_handles, legend_labels = collect_legend_entries(self.axis, self.velocity_axis)
        render_external_legend(self.legend_axis, legend_handles, legend_labels, title="Legend")
        self._setup_convergence_graphs()

    def _set_axis_limits(self) -> None:
        stacked_paths = np.vstack([snapshot.ray_path for snapshot in self.result.snapshots])
        min_colatitude = float(np.min(stacked_paths[:, 0]))
        max_colatitude = float(np.max(stacked_paths[:, 0]))
        min_depth = float(np.min(stacked_paths[:, 2]))
        max_depth = float(np.max(stacked_paths[:, 2]))
        colatitude_margin = 0.05 * max(max_colatitude - min_colatitude, 1.0)
        depth_margin = 0.05 * max(max_depth - min_depth, 1.0)
        self.axis.set_xlim(min_colatitude - colatitude_margin, max_colatitude + colatitude_margin)
        self.axis.set_ylim(max_depth + depth_margin, min_depth - depth_margin)
        self.velocity_axis.set_ylim(self.axis.get_ylim())
        self.velocity_axis.set_yticks(self.axis.get_yticks())

    def _setup_convergence_graphs(self) -> None:
        """走時RMS更新量・打ち切り誤差・走時RMS残差の反復履歴グラフを初期描画します."""
        self.rms_delta_axis.cla()
        self.residual_axis.cla()

        snapshots = self.result.snapshots
        iterations = [s.iteration for s in snapshots]
        residuals = [s.residual for s in snapshots]
        deltas = [s.residual_delta for s in snapshots]

        # 最初の有限値から打ち切り誤差の閾値を取得します（通常は定数）。
        tolerance_value = next(
            (s.convergence_tolerance for s in snapshots if np.isfinite(s.convergence_tolerance)),
            None,
        )

        # --- グラフ1: 走時RMS更新量 + 打ち切り誤差 ---
        ax1 = self.rms_delta_axis
        valid_iters = [it for it, d in zip(iterations, deltas) if np.isfinite(d)]
        valid_deltas = [d for d in deltas if np.isfinite(d)]
        ax1.plot(
            valid_iters, valid_deltas,
            color="#1f77b4", linewidth=1.5, marker="o", markersize=4,
            label=self.labels.residual_delta,
        )
        if tolerance_value is not None:
            ax1.axhline(
                tolerance_value,
                color="#d62728", linestyle="--", linewidth=1.5,
                label=self.labels.tolerance_line_label,
            )
        ax1.set_title(self.labels.rms_delta_graph_title, fontsize=10)
        ax1.set_xlabel(self.labels.graph_xlabel)
        ax1.set_ylabel("[s]")
        ax1.grid(True, alpha=0.3)
        ax1.legend(loc="upper right", fontsize=8)
        # 現在イテレーションを示す縦線（render() で位置を更新します）。
        self._vline_rms_delta = ax1.axvline(
            x=iterations[-1], color="#ff7f0e", linestyle="-", linewidth=1.8, alpha=0.75,
        )

        # --- グラフ2: 走時RMS残差 ---
        ax2 = self.residual_axis
        ax2.plot(
            iterations, residuals,
            color="#2ca02c", linewidth=1.5, marker="o", markersize=4,
            label=self.labels.residual,
        )
        ax2.set_title(self.labels.residual_graph_title, fontsize=10)
        ax2.set_xlabel(self.labels.graph_xlabel)
        ax2.set_ylabel("[s]")
        ax2.grid(True, alpha=0.3)
        ax2.legend(loc="upper right", fontsize=8)
        self._vline_residual = ax2.axvline(
            x=iterations[-1], color="#ff7f0e", linestyle="-", linewidth=1.8, alpha=0.75,
        )

    def _render_velocity_profile(self) -> None:
        depths = getattr(self.result, "velocity_profile_depths", None)
        p_velocities = getattr(self.result, "p_velocity_profile", None)
        s_velocities = getattr(self.result, "s_velocity_profile", None)
        if depths is None or p_velocities is None or s_velocities is None:
            self.velocity_axis.cla()
            self.velocity_axis.axis("off")
            return

        depth_array = np.asarray(depths, dtype=np.float64)
        p_velocity_array = np.asarray(p_velocities, dtype=np.float64)
        s_velocity_array = np.asarray(s_velocities, dtype=np.float64)
        plot_velocity_profile(
            self.velocity_axis,
            depth_array,
            p_velocity_array,
            s_velocity_array,
            title=self.labels.velocity_profile_title,
            xlabel=self.labels.velocity_profile_xlabel,
            use_step_plot=False,
            y_limits=self.axis.get_ylim(),
        )

    def on_key_press(self, event) -> None:
        key = str(event.key).lower() if event.key is not None else ""

        if "shift" in key:
            self.shift_pressed = True

        if key == "up":
            self._switch_result(-1)
            return
        if key == "down":
            self._switch_result(1)
            return
        if key.endswith("left"):
            self._move(-self._step_size(event))
            return
        if key.endswith("right"):
            self._move(self._step_size(event))

    def on_key_release(self, event) -> None:
        key = str(event.key).lower() if event.key is not None else ""
        if "shift" in key:
            self.shift_pressed = False

    def on_previous(self, event) -> None:
        self._move(-self._step_size(event))

    def on_next(self, event) -> None:
        self._move(self._step_size(event))

    def _step_size(self, event) -> int:
        if self.shift_pressed:
            return 10
        if getattr(event, "key", None) and "shift" in str(event.key):
            return 10
        return 1

    def _move(self, delta: int) -> None:
        last_index = len(self.result.snapshots) - 1
        self.current_index = int(np.clip(self.current_index + delta, 0, last_index))
        self.current_iteration_indices[self.current_result_index] = self.current_index
        self.render()

    def _switch_result(self, delta: int) -> None:
        if len(self.results) <= 1:
            return
        last_result_index = len(self.results) - 1
        next_index = int(np.clip(self.current_result_index + delta, 0, last_result_index))
        if next_index == self.current_result_index:
            return
        self.current_result_index = next_index
        self._render_case()
        self.render()

    def _format_value(self, value: float, *, digits: int = 6, show_sign: bool = False) -> str:
        if not np.isfinite(value):
            return str(value)
        if self.number_format == "scientific":
            sign = "+" if show_sign else ""
            return f"{value:{sign}.{digits}e}"

        absolute_value = abs(float(value))
        formatted = np.format_float_positional(
            absolute_value,
            precision=digits,
            unique=False,
            fractional=False,
            trim="-",
        )
        if show_sign:
            prefix = "+" if value >= 0.0 else "-"
            return f"{prefix}{formatted}"
        if value < 0.0:
            return f"-{formatted}"
        return formatted

    def render(self) -> None:
        snapshot = self.result.snapshots[self.current_index]
        current_x, current_depth = ray_path_coordinates(snapshot.ray_path)
        self.current_line.set_data(current_x, current_depth)
        self._render_movement_arrows(snapshot)

        info_lines = [
            f"{self.labels.simulation_case:<18}: {self.result.simulation_parameters.name}",
            f"{self.labels.simulation_case_index:<18}: {self.current_result_index + 1}/{len(self.results)}",
            "",
            f"{self.labels.iteration:<18}: {snapshot.iteration}",
            f"{self.labels.max_iterations:<18}: {self.result.max_iterations}",
            f"{self.labels.stop_reason:<18}: {self.result.stop_reason}",
            f"{self.labels.elapsed_seconds:<18}: {self._format_value(self.result.elapsed_seconds)}",
            f"{self.labels.initial_subdivisions:<18}: {self.result.initial_subdivision_count}",
            f"{self.labels.subdivisions:<18}: {snapshot.subdivision_count}",
            "",
            f"{self.labels.observed_travel_time:<18}: {self._format_value(self.result.observed_travel_time)}",
            f"{self.labels.travel_time:<18}: {self._format_value(snapshot.travel_time)}",
            f"{self.labels.travel_time_residual:<18}: {self._format_value(snapshot.travel_time_residual, show_sign=True)}",
            f"{self.labels.residual:<18}: {self._format_value(snapshot.residual)}",
            f"{self.labels.residual_delta:<18}: {self._format_value(snapshot.residual_delta, show_sign=True)}",
            f"{self.labels.relative_residual_delta:<18}: {self._format_value(snapshot.relative_residual_delta)} ({snapshot.relative_residual_delta * 100.0:.3f}%)",
            f"{self.labels.tolerance:<18}: {self._format_value(snapshot.convergence_tolerance)}",
            f"{self.labels.converged:<18}: {snapshot.converged}",
            f"{self.labels.added_middle_points:<18}: {snapshot.added_middle_points}",
            f"{self.labels.update_scale:<18}: {self._format_value(snapshot.update_scale)}",
            f"{self.labels.update_scale_range:<18}: {self._format_value(self.result.update_scale_start, digits=3)} -> {self._format_value(self.result.update_scale_end, digits=3)}",
            "",
            self.labels.pair_move_hint,
            self.labels.move_hint,
            self.labels.shift_hint,
        ]
        self.info_text.set_text("\n".join(info_lines))

        # 収束履歴グラフの現在イテレーション縦線を更新します。
        x_iter = float(snapshot.iteration)
        self._vline_rms_delta.set_xdata([x_iter, x_iter])
        self._vline_residual.set_xdata([x_iter, x_iter])

        self.figure.canvas.draw_idle()

    def _render_movement_arrows(self, snapshot: Any) -> None:
        for annotation in self.movement_annotations:
            annotation.remove()
        self.movement_annotations = []

        previous_path = snapshot.previous_ray_path
        current_path = snapshot.ray_path
        if previous_path.shape != current_path.shape:
            return

        displacements = np.linalg.norm(current_path - previous_path, axis=1)
        for previous_point, current_point, displacement in zip(previous_path, current_path, displacements, strict=True):
            if displacement <= 1.0e-12:
                continue
            annotation = self.axis.annotate(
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


def create_iteration_figure(
    result: Any,
    in_japanese: bool | None = None,
    number_format: NumberFormat | None = None,
) -> Figure:
    """pseudo-bending 実験結果 1 件または複数件を表示する Figure を返します."""
    normalized_results = tuple(result) if isinstance(result, (list, tuple)) else (result,)
    if not normalized_results:
        raise ValueError("at least one experiment result is required")

    labels = resolve_viewer_labels(normalized_results[0].in_japanese if in_japanese is None else in_japanese)
    figure, layout = create_standard_experiment_figure(figsize=(15.2, 9.2))
    viewer = PseudoBendingIterationViewer(
        figure=figure,
        layout=layout,
        results=normalized_results,
        labels=labels,
        number_format=normalized_results[0].number_format if number_format is None else number_format,
    )
    setattr(figure, "_pseudo_bending_iteration_viewer", viewer)
    return figure
