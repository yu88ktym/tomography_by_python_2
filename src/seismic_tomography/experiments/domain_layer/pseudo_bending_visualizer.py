from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from numpy.typing import NDArray

from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.ray_path import RayPath
from seismic_tomography.domain.ray_tracing.ray_tracing_factory import (
    PseudoBendingAndSnellRayTracingFactory,
    build_headwave_anchor_points,
    build_headwave_initial_ray_path,
)
from seismic_tomography.experiments.bending_drawer import create_iteration_figure
from seismic_tomography.experiments.domain_layer.pseudo_bending_simulation_parameters import (
    PseudoBendingSimulationParameters,
    build_default_pseudo_bending_simulation_parameters,
    load_pseudo_bending_simulation_parameters,
)


Point3 = NDArray[np.float64]
Path3 = NDArray[np.float64]


@dataclass(slots=True)
class IterationSnapshot:
    iteration: int
    ray_path: Path3
    previous_ray_path: Path3
    travel_time: float
    travel_time_residual: float
    residual: float
    residual_delta: float
    relative_residual_delta: float
    convergence_tolerance: float
    converged: bool
    added_middle_points: bool
    update_scale: float
    subdivision_count: int


@dataclass(slots=True)
class ExperimentResult:
    simulation_parameters: PseudoBendingSimulationParameters
    initial_ray_path: RayPath
    reference_ray_path: RayPath
    snapshots: tuple[IterationSnapshot, ...]
    max_iterations: int
    initial_subdivision_count: int
    observed_travel_time: float
    stop_reason: str
    update_scale_start: float
    update_scale_end: float
    turning_depth_ratio: float
    elapsed_seconds: float
    in_japanese: bool
    number_format: str
    velocity_profile_depths: NDArray[np.float64]
    p_velocity_profile: NDArray[np.float64]
    s_velocity_profile: NDArray[np.float64]


def resolve_simulation_parameters(
    simulation_parameters: PseudoBendingSimulationParameters | None = None,
) -> PseudoBendingSimulationParameters:
    if simulation_parameters is not None:
        return simulation_parameters
    return build_default_pseudo_bending_simulation_parameters()[0]


def build_demo_earth_model(
    simulation_parameters: PseudoBendingSimulationParameters | None = None,
) -> EarthModel:
    """シミュレーション条件から 1D 速度構造を返します."""
    return resolve_simulation_parameters(simulation_parameters).build_earth_model()


def build_demo_endpoints(
    simulation_parameters: PseudoBendingSimulationParameters | None = None,
) -> tuple[Point3, Point3]:
    """シミュレーション条件から receiver と source を返します."""
    return resolve_simulation_parameters(simulation_parameters).build_endpoints()


def build_headwave_anchor_polyline(
    earth_model: EarthModel,
    receiver: Point3,
    source: Point3,
    turning_depth_ratio: float = 0.6,
) -> Path3:
    """head wave を意識して receiver -> 真下 -> 真横 -> 真上 -> source の折れ線を返します."""
    anchor_points = build_headwave_anchor_points(
        source_point=source,
        receiver_point=receiver,
        earth_model=earth_model,
        turning_depth_ratio=turning_depth_ratio,
    )
    keep_mask = np.ones(anchor_points.shape[0], dtype=bool)
    keep_mask[1:] = np.linalg.norm(np.diff(anchor_points, axis=0), axis=1) > 1.0e-12
    return anchor_points[keep_mask]


def resample_polyline(polyline: Path3, point_count: int) -> Path3:
    """折れ線を弧長ベースで point_count 点へ再分割します."""
    if point_count < 2:
        raise ValueError("point_count must be at least 2")

    segment_vectors = np.diff(polyline, axis=0)
    segment_lengths = np.linalg.norm(segment_vectors, axis=1)
    total_length = float(np.sum(segment_lengths))
    if total_length <= 0.0:
        raise ValueError("polyline length must be positive")

    cumulative_lengths = np.concatenate(([0.0], np.cumsum(segment_lengths)))
    sample_distances = np.linspace(0.0, total_length, point_count, dtype=np.float64)
    segment_indices = np.searchsorted(cumulative_lengths[1:], sample_distances, side="right")
    segment_indices = np.clip(segment_indices, 0, segment_lengths.size - 1)

    segment_starts = polyline[segment_indices]
    segment_ends = polyline[segment_indices + 1]
    local_distances = sample_distances - cumulative_lengths[segment_indices]
    segment_length_samples = segment_lengths[segment_indices]
    interpolation_ratios = np.divide(
        local_distances,
        segment_length_samples,
        out=np.zeros_like(local_distances),
        where=segment_length_samples > 0.0,
    )
    return segment_starts + (segment_ends - segment_starts) * interpolation_ratios[:, np.newaxis]


def build_initial_ray_path(
    earth_model: EarthModel,
    phase: str,
    turning_depth_ratio: float = 0.6,
    simulation_parameters: PseudoBendingSimulationParameters | None = None,
) -> RayPath:
    """初期波線の置き方はここで定義します。4 点の head wave 初期値を返します."""
    receiver, source = build_demo_endpoints(simulation_parameters)
    return build_headwave_initial_ray_path(
        source_point=source,
        receiver_point=receiver,
        phase=phase,
        earth_model=earth_model,
        turning_depth_ratio=turning_depth_ratio,
    )


def copy_ray_path(ray_path: RayPath) -> RayPath:
    """NumPy 配列を含めて RayPath を複製します."""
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


def build_snapshot(
    diagnostic,
    earth_model: EarthModel,
    observed_travel_time: float,
    phase: str,
) -> IterationSnapshot:
    """表示に必要な 1 イテレーション分の値をまとめます."""
    ray_path = RayPath(
        phase=phase,
        receiver=diagnostic.ray_path[0],
        source=diagnostic.ray_path[-1],
        ray_path=diagnostic.ray_path.copy(),
    )
    travel_time = ray_path.cal_travel_time(earth_model)
    travel_time_residual = travel_time - observed_travel_time
    return IterationSnapshot(
        iteration=diagnostic.iteration,
        ray_path=diagnostic.ray_path.copy(),
        previous_ray_path=diagnostic.previous_ray_path_for_display.copy(),
        travel_time=travel_time,
        travel_time_residual=travel_time_residual,
        residual=diagnostic.residual,
        residual_delta=diagnostic.residual_delta,
        relative_residual_delta=diagnostic.relative_residual_delta,
        convergence_tolerance=diagnostic.convergence_tolerance,
        converged=diagnostic.converged,
        added_middle_points=diagnostic.added_middle_points,
        update_scale=diagnostic.update_scale,
        subdivision_count=diagnostic.subdivision_count,
    )


def build_initial_snapshot(
    ray_path: RayPath,
    earth_model: EarthModel,
    observed_travel_time: float,
    update_scale: float,
) -> IterationSnapshot:
    travel_time = ray_path.cal_travel_time(earth_model)
    travel_time_residual = travel_time - observed_travel_time
    return IterationSnapshot(
        iteration=0,
        ray_path=ray_path.ray_path.copy(),
        previous_ray_path=ray_path.ray_path.copy(),
        travel_time=travel_time,
        travel_time_residual=travel_time_residual,
        residual=abs(travel_time_residual),
        residual_delta=np.nan,
        relative_residual_delta=np.nan,
        convergence_tolerance=np.nan,
        converged=False,
        added_middle_points=False,
        update_scale=update_scale,
        subdivision_count=ray_path.N - 1,
    )


def compute_reference_ray_path(
    earth_model: EarthModel,
    initial_ray_path: RayPath,
    max_iterations: int,
    update_scale_start: float,
    update_scale_end: float,
) -> RayPath:
    """残差の参照用に、高反復数で収束させた RayPath を返します."""
    ray_path = copy_ray_path(initial_ray_path)
    # 参照解生成時も本体仕様と同じく観測走時を必要とするため、
    # 初期波線から求めた理論走時を疑似観測として渡します。
    observed_travel_time = ray_path.cal_travel_time(earth_model)
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=max_iterations,
        update_scale_start=update_scale_start,
        update_scale_end=update_scale_end,
    )

    factory.iterate_ray_path(ray_path, observed_travel_time=observed_travel_time)

    ray_path.cal_travel_time(earth_model)
    return ray_path


def run_pseudo_bending_experiment(
    simulation_parameters: PseudoBendingSimulationParameters | None,
    earth_model: EarthModel,
    initial_ray_path: RayPath,
    max_iterations: int,
    observed_travel_time: float,
    update_scale_start: float,
    update_scale_end: float,
    turning_depth_ratio: float,
    number_format: str,
) -> ExperimentResult:
    """4 点初期値から pseudo-bending を反復し、全履歴を返します."""
    resolved_simulation_parameters = resolve_simulation_parameters(simulation_parameters)
    factory = PseudoBendingAndSnellRayTracingFactory(
        earth_model=earth_model,
        max_iterations=max_iterations,
        update_scale_start=update_scale_start,
        update_scale_end=update_scale_end,
        initial_turning_depth_ratio=turning_depth_ratio,
    )
    ray_path = copy_ray_path(initial_ray_path)
    diagnostics = factory.iterate_ray_path(ray_path, observed_travel_time=observed_travel_time)
    snapshots = (
        build_initial_snapshot(
            ray_path=initial_ray_path,
            earth_model=earth_model,
            observed_travel_time=observed_travel_time,
            update_scale=factory.update_scale_start,
        ),
        *tuple(
            build_snapshot(
                diagnostic=diagnostic,
                earth_model=earth_model,
                observed_travel_time=observed_travel_time,
                phase=initial_ray_path.phase,
            )
            for diagnostic in diagnostics
        ),
    )
    stop_reason = "converged" if factory.convergence else "max_iterations"
    velocity_model = earth_model.velocity_model
    velocity_profile_depths = np.asarray(getattr(velocity_model, "depths"), dtype=np.float64)
    p_velocity_profile = np.asarray(getattr(velocity_model, "p_velocities"), dtype=np.float64)
    s_velocity_profile = np.asarray(getattr(velocity_model, "s_velocities"), dtype=np.float64)

    return ExperimentResult(
        simulation_parameters=resolved_simulation_parameters,
        initial_ray_path=copy_ray_path(initial_ray_path),
        reference_ray_path=copy_ray_path(ray_path),
        snapshots=snapshots,
        max_iterations=max_iterations,
        initial_subdivision_count=initial_ray_path.N - 1,
        observed_travel_time=observed_travel_time,
        stop_reason=stop_reason,
        update_scale_start=update_scale_start,
        update_scale_end=update_scale_end,
        turning_depth_ratio=turning_depth_ratio,
        elapsed_seconds=factory.last_elapsed_seconds,
        in_japanese=True,
        number_format=number_format,
        velocity_profile_depths=velocity_profile_depths,
        p_velocity_profile=p_velocity_profile,
        s_velocity_profile=s_velocity_profile,
    )


def build_experiment(
    max_iterations: int,
    phase: str,
    turning_depth_ratio: float,
    update_scale_start: float,
    update_scale_end: float,
    in_japanese: bool,
    number_format: str,
    simulation_parameters: PseudoBendingSimulationParameters | None = None,
) -> ExperimentResult:
    """表示に必要な参照解とイテレーション履歴をまとめて構築します."""
    resolved_simulation_parameters = resolve_simulation_parameters(simulation_parameters)
    earth_model = build_demo_earth_model(resolved_simulation_parameters)
    initial_ray_path = build_initial_ray_path(
        earth_model=earth_model,
        phase=phase,
        turning_depth_ratio=turning_depth_ratio,
        simulation_parameters=resolved_simulation_parameters,
    )
    reference_ray_path = compute_reference_ray_path(
        earth_model=earth_model,
        initial_ray_path=initial_ray_path,
        max_iterations=max(5 * max_iterations, 200),
        update_scale_start=update_scale_start,
        update_scale_end=update_scale_end,
    )
    observed_travel_time = reference_ray_path.travel_time
    result = run_pseudo_bending_experiment(
        simulation_parameters=resolved_simulation_parameters,
        earth_model=earth_model,
        initial_ray_path=initial_ray_path,
        max_iterations=max_iterations,
        observed_travel_time=observed_travel_time,
        update_scale_start=update_scale_start,
        update_scale_end=update_scale_end,
        turning_depth_ratio=turning_depth_ratio,
        number_format=number_format,
    )
    result.reference_ray_path = reference_ray_path
    result.in_japanese = in_japanese
    result.number_format = number_format
    return result


def build_experiments(
    max_iterations: int,
    phase: str,
    turning_depth_ratio: float,
    update_scale_start: float,
    update_scale_end: float,
    in_japanese: bool,
    number_format: str,
    simulation_parameters_list: tuple[PseudoBendingSimulationParameters, ...] | list[PseudoBendingSimulationParameters] | None = None,
    simulation_parameters_json_path: Path | None = None,
) -> tuple[ExperimentResult, ...]:
    """複数のシミュレーション条件をまとめて実行し、結果群を返します."""
    resolved_simulation_parameters_list = tuple(
        load_pseudo_bending_simulation_parameters(simulation_parameters_json_path)
        if simulation_parameters_list is None
        else simulation_parameters_list
    )
    if not resolved_simulation_parameters_list:
        raise ValueError("simulation_parameters_list must not be empty")

    return tuple(
        build_experiment(
            max_iterations=max_iterations,
            phase=phase,
            turning_depth_ratio=turning_depth_ratio,
            update_scale_start=update_scale_start,
            update_scale_end=update_scale_end,
            in_japanese=in_japanese,
            number_format=number_format,
            simulation_parameters=simulation_parameters,
        )
        for simulation_parameters in resolved_simulation_parameters_list
    )


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="pseudo-bending の反復を matplotlib で可視化します")
    parser.add_argument("--max-iterations", type=int, default=50)
    parser.add_argument("--phase", default="P")
    parser.add_argument("--turning-depth-ratio", type=float, default=0.6)
    parser.add_argument("--update-scale-start", type=float, default=1.0)
    parser.add_argument("--update-scale-end", type=float, default=1.0)
    parser.add_argument("--number-format", choices=("scientific", "standard"), default="scientific")
    parser.add_argument("--in-japanese", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--simulation-parameters-json", type=Path, default=None)
    parser.add_argument("--no-show", action="store_true")
    parser.add_argument("--save-path", type=Path, default=None)
    return parser


def main() -> None:
    # コマンドライン引数を解析して実験を構築し、結果を図として保存・表示します。
    args = build_argument_parser().parse_args()

    # 複数のシミュレーション条件をまとめて実行します。
    results = build_experiments(
        max_iterations=args.max_iterations,
        phase=str(args.phase).strip().upper(),
        turning_depth_ratio=args.turning_depth_ratio,
        update_scale_start=args.update_scale_start,
        update_scale_end=args.update_scale_end,
        in_japanese=args.in_japanese,
        number_format=args.number_format,
        simulation_parameters_json_path=args.simulation_parameters_json,
    )

    # 得られた結果群をもとに、matplotlib でイテレーションの様子を可視化する図を作成します。
    figure = create_iteration_figure(results, in_japanese=args.in_japanese, number_format=args.number_format)

    # 図を保存するパスが指定されていれば保存します。
    if args.save_path is not None:
        args.save_path.parent.mkdir(parents=True, exist_ok=True)
        figure.savefig(args.save_path, dpi=160, bbox_inches="tight")
        print(f"saved figure to {args.save_path}")

    # 図の表示が不要な場合は閉じて終了します。
    if args.no_show:
        plt.close(figure)
        return

    # 図を表示します。ユーザーはこの図で pseudo-bending の反復の様子を確認できます。
    plt.show()


if __name__ == "__main__":
    main()
