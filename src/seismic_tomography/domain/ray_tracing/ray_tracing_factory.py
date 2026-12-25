"""Pseudo-bending と Snell 更新で RayPath を反復最適化する solver 群です。

RayTracingService から呼ばれる単一 source-receiver pair 向け solver contract と、
その具象実装 `PseudoBendingAndSnellRayTracingFactory` を定義します。
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from time import perf_counter

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import minimize_scalar

from seismic_tomography.advanced_settings import RayTracingAdvancedSettings
from seismic_tomography.domain.earth_model.earth_model import EarthModel, FixedDepthDiscontinuity
from seismic_tomography.domain.models import Point3
from seismic_tomography.domain.ray_path import RayPath
from seismic_tomography.settings import (
    OBSERVED_RESIDUAL_DELTA_CONVERGENCE,
    Settings,
    THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE,
    normalize_ray_tracing_convergence_mode,
)

Path3 = NDArray[np.float64]

_DEFAULT_SETTINGS = Settings()
_DEFAULT_RAY_TRACING_ADVANCED_SETTINGS = RayTracingAdvancedSettings()
_SURFACE_BOUNDARY = FixedDepthDiscontinuity(name="surface", depth=0.0)


def _model_max_depth(earth_model: EarthModel, fallback_depth: float) -> float:
    """EarthModel から solver が使う最大深さ上限を解決します。"""
    velocity_model_depths = getattr(earth_model.velocity_model, "depths", None)
    if velocity_model_depths is None:
        return float(fallback_depth)
    return float(max(np.max(np.asarray(velocity_model_depths, dtype=np.float64)), fallback_depth))


def build_headwave_anchor_points(
    source_point: Point3,
    receiver_point: Point3,
    earth_model: EarthModel,
    turning_depth_ratio: float = 0.6,
) -> Path3:
    """headwave 風の 4 点初期折れ線を構築します。

    関数の目的:
        直達 2 点よりも深い初期 seed を与え、pseudo-bending が内部点を更新しやすい形で始めます。

    Args:
        source_point: 震源座標です。
        receiver_point: 観測点座標です。
        earth_model: 深さ上限参照に使う EarthModel です。
        turning_depth_ratio: 端点の最深深さからモデル最深部へ向かう比率です。

    Returns:
        Path3: receiver 直下点と source 直下点を含む 4 点折れ線を返します。

    Raises:
        ValueError: turning_depth_ratio が 0.0 から 1.0 の範囲外の場合に送出します。
    """
    if not 0.0 <= float(turning_depth_ratio) <= 1.0:
        raise ValueError("turning_depth_ratio must be between 0.0 and 1.0")

    source = np.asarray(source_point, dtype=np.float64)
    receiver = np.asarray(receiver_point, dtype=np.float64)
    deepest_endpoint_depth = float(max(receiver[2], source[2]))
    max_model_depth = _model_max_depth(earth_model, deepest_endpoint_depth)
    turning_depth = deepest_endpoint_depth + float(turning_depth_ratio) * (max_model_depth - deepest_endpoint_depth)

    return np.vstack(
        (
            receiver,
            np.array([receiver[0], receiver[1], turning_depth], dtype=np.float64),
            np.array([source[0], source[1], turning_depth], dtype=np.float64),
            source,
        )
    )


def build_headwave_initial_ray_path(
    source_point: Point3,
    receiver_point: Point3,
    phase: str,
    earth_model: EarthModel,
    turning_depth_ratio: float = 0.6,
) -> RayPath:
    """headwave 風 4 点折れ線を RayPath seed へ変換します。"""
    return RayPath(
        phase=phase,
        receiver=np.asarray(receiver_point, dtype=np.float64),
        source=np.asarray(source_point, dtype=np.float64),
        ray_path=build_headwave_anchor_points(
            source_point=source_point,
            receiver_point=receiver_point,
            earth_model=earth_model,
            turning_depth_ratio=turning_depth_ratio,
        ),
    )


def copy_ray_path(ray_path: RayPath) -> RayPath:
    """RayPath を独立コピーします。"""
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


@dataclass(slots=True)
class PseudoBendingIterationDiagnostic:
    """反復 1 回分の診断情報を保持します。

    クラスの責務:
        viewer と tests が、各 iteration の geometry 変化、収束指標、停止近傍状態を読み出せるようにします。

    ライフサイクル / 状態:
        `iterate_ray_path(...)` が各 iteration 後に 1 件生成し、外部へ immutable な観測結果として返します。
    """

    iteration: int
    ray_path: Path3
    previous_ray_path_for_display: Path3
    residual: float
    residual_delta: float
    relative_residual_delta: float
    convergence_tolerance: float
    converged: bool
    added_middle_points: bool
    update_scale: float
    subdivision_count: int
    theoretical_travel_time: float = np.nan
    observed_travel_time: float = np.nan
    objective_residual: float = np.nan
    convergence_mode: str = OBSERVED_RESIDUAL_DELTA_CONVERGENCE

class RayTracingFactory(ABC):
    """単一 source-receiver pair の波線 solver contract です。

    クラスの責務:
        EarthModel 上で 1 本の RayPath を生成する抽象 API を定義します。

    ライフサイクル / 状態:
        具象 solver は EarthModel と iteration 制限を受け取り、直近実行の収束状態を保持します。
    """

    def __init__(self, earth_model: EarthModel, max_iterations: int):
        self.earth_model = earth_model
        self.convergence = False
        self.max_iterations = max_iterations
        self.last_elapsed_seconds = 0.0
        
    @abstractmethod
    def create_ray(
        self,
        start_point: Point3,
        end_point: Point3,
        phase: str,
        observed_travel_time: float | None,
    ) -> RayPath:
        """端点と phase から最終 RayPath を構築します。"""
        ...
    
    def _check_convergence(self) -> bool:
        """直近反復が収束済みかを返します。"""
        return self.convergence


class PseudoBendingAndSnellRayTracingFactory(RayTracingFactory):
    """pseudo-bending と Snell 更新を組み合わせる現行 solver です。

    クラスの責務:
        初期 seed RayPath を受け取り、不連続面交点の固定、境界点の Snell 更新、
        内部点の pseudo-bending 更新、中点細分化、収束判定を統合して最終 RayPath を返します。

    ライフサイクル / 状態:
        1 回の tracing 実行ごとに last_* 系の診断値を上書きします。

    注意すべき仕様・制限:
        - boundary vertex は pseudo-bending では動かさず、Snell 更新でのみ surface 上を動きます。
        - topology 制約により、候補 family が意図しない層へ飛び込むことを抑制します。
    """

    def __init__(
        self,
        earth_model: EarthModel,
        max_iterations: int,
        update_scale_start: float = _DEFAULT_SETTINGS.update_scale_start,
        update_scale_end: float = _DEFAULT_SETTINGS.update_scale_end,
        convergence_tolerance: float = _DEFAULT_SETTINGS.convergence_tolerance,
        ray_tracing_convergence_mode: str = _DEFAULT_SETTINGS.ray_tracing_convergence_mode,
        initial_turning_depth_ratio: float = _DEFAULT_SETTINGS.initial_turning_depth_ratio,
        max_point_count: int = _DEFAULT_SETTINGS.max_point_count,
        pseudo_bending_epsilon: float = _DEFAULT_RAY_TRACING_ADVANCED_SETTINGS.pseudo_bending_epsilon,
        pseudo_bending_fixed_point_steps: int = _DEFAULT_RAY_TRACING_ADVANCED_SETTINGS.pseudo_bending_fixed_point_steps,
        topology_violation_streak_limit: int = _DEFAULT_RAY_TRACING_ADVANCED_SETTINGS.topology_violation_streak_limit,
        min_subdividable_segment_length_km: float = _DEFAULT_RAY_TRACING_ADVANCED_SETTINGS.min_subdividable_segment_length_km,
    ):
        """solver の数値設定と安全制約を受け取ります。"""
        super().__init__(earth_model=earth_model, max_iterations=max_iterations)
        self.update_scale_start = self._validate_update_scale(update_scale_start, "update_scale_start")
        self.update_scale_end = self._validate_update_scale(update_scale_end, "update_scale_end")
        self.convergence_tolerance = self._validate_positive_scalar(convergence_tolerance, "convergence_tolerance")
        self.ray_tracing_convergence_mode = self._validate_convergence_mode(ray_tracing_convergence_mode)
        self.initial_turning_depth_ratio = self._validate_turning_depth_ratio(initial_turning_depth_ratio)
        self.max_point_count = self._validate_max_point_count(max_point_count)
        self.pseudo_bending_epsilon = self._validate_positive_scalar(
            pseudo_bending_epsilon,
            "pseudo_bending_epsilon",
        )
        self.pseudo_bending_fixed_point_steps = self._validate_fixed_point_steps(
            pseudo_bending_fixed_point_steps,
        )
        self.topology_violation_streak_limit = self._validate_positive_integer(
            topology_violation_streak_limit,
            "topology_violation_streak_limit",
        )
        self.min_subdividable_segment_length_km = self._validate_non_negative_scalar(
            min_subdividable_segment_length_km,
            "min_subdividable_segment_length_km",
        )
        self.last_update_scale = self.update_scale_start
        self.last_residual = np.inf
        self.last_residual_delta = np.inf
        self.last_relative_residual_delta = np.inf
        self.last_added_middle_points = False
        self.last_theoretical_travel_time = np.inf
        self.last_objective_residual = np.inf
        self.last_stop_reason: str | None = None
        self._last_insert_segment_mask: NDArray[np.bool_] | None = None
        self.last_constraint_violation_count = 0
        self._projected_no_progress_streak = 0
        self._max_projected_no_progress_streak = self.topology_violation_streak_limit
        self._segment_lower_surfaces: list[object | None] | None = None
        self._segment_upper_surfaces: list[object | None] | None = None
        self._model_depth_upper_bound = self._resolve_model_depth_upper_bound()
    
    def create_ray(
        self,
        start_point: Point3,
        end_point: Point3,
        phase: str,
        observed_travel_time: float | None,
    ) -> RayPath:
        """端点から headwave 風 seed を作り、最終 RayPath まで反復します。

        関数の目的:
            solver の標準入口として、seed 生成から反復更新までを一括で実行します。

        Args:
            start_point: tracing 開始点です。RayTracingService では通常 source を渡します。
            end_point: tracing 終了点です。RayTracingService では通常 receiver を渡します。
            phase: P または S 系の propagation phase です。
            observed_travel_time: observed residual mode の比較対象走時です。

        Returns:
            RayPath: 収束済み、または停止条件に達した最終 RayPath を返します。

        Raises:
            ValueError: observed_travel_time が現在の convergence mode に対して不足または不正な場合に送出します。
        """
        normalized_observed_travel_time = self._normalize_observed_travel_time(observed_travel_time)

        seed_ray_path = build_headwave_initial_ray_path(
            source_point=start_point,
            receiver_point=end_point,
            phase=phase,
            earth_model=self.earth_model,
            turning_depth_ratio=self.initial_turning_depth_ratio,
        )
        ray_path, _ = self.create_ray_from_seed(
            seed_ray_path,
            observed_travel_time=normalized_observed_travel_time,
        )
        return ray_path

    def create_ray_from_seed(
        self,
        initial_ray_path: RayPath,
        observed_travel_time: float | None = None,
    ) -> tuple[RayPath, tuple[PseudoBendingIterationDiagnostic, ...]]:
        """既存 seed RayPath から tracing を開始します。

        関数の目的:
            step2 の初期候補比較のように、外部で生成した seed geometry をそのまま solver へ渡します。

        Args:
            initial_ray_path: 反復開始に使う seed RayPath です。
            observed_travel_time: observed residual mode の比較対象走時です。

        Returns:
            tuple[RayPath, tuple[PseudoBendingIterationDiagnostic, ...]]:
                最終 RayPath と iteration 診断列を返します。

        Raises:
            ValueError: observed_travel_time が現在の convergence mode に対して不足または不正な場合に送出します。
        """
        normalized_observed_travel_time = self._normalize_observed_travel_time(observed_travel_time)

        ray_path = copy_ray_path(initial_ray_path)
        self.convergence = False
        self.last_stop_reason = None
        self.last_update_scale = self.update_scale_start
        self._add_discontinuities_cross_point(ray_path)
        diagnostics = tuple(self.iterate_ray_path(ray_path, observed_travel_time=normalized_observed_travel_time))
        ray_path.cal_travel_time(self.earth_model)
        return ray_path, diagnostics

    def iterate_ray_path(
        self,
        ray_path: RayPath,
        observed_travel_time: float | None = None,
    ) -> list[PseudoBendingIterationDiagnostic]:
        """収束または停止条件到達まで solver 反復を実行します。

        関数の目的:
            Snell 更新、pseudo-bending 更新、中点追加、収束判定を 1 iteration 単位で繰り返します。

        Args:
            ray_path: その場更新する RayPath です。
            observed_travel_time: observed residual mode の比較対象走時です。

        Returns:
            list[PseudoBendingIterationDiagnostic]: 各 iteration の診断情報を返します。

        Raises:
            ValueError: observed_travel_time が現在の convergence mode に対して不足または不正な場合に送出します。
        """
        normalized_observed_travel_time = self._normalize_observed_travel_time(observed_travel_time)

        self.convergence = False
        self.last_update_scale = self.update_scale_start
        self.last_residual = np.inf
        self.last_residual_delta = np.inf
        self.last_relative_residual_delta = np.inf
        self.last_added_middle_points = False
        self.last_theoretical_travel_time = np.inf
        self.last_objective_residual = np.inf
        self.last_constraint_violation_count = 0
        self._projected_no_progress_streak = 0
        self.last_stop_reason = None
        self._last_insert_segment_mask = None
        self._initialize_segment_constraints(ray_path)
        diagnostics: list[PseudoBendingIterationDiagnostic] = []
        previous_metric: float | None = None
        started_at = perf_counter()

        for iteration in range(self.max_iterations):
            previous_iteration_metric = previous_metric
            previous_path = ray_path.ray_path.copy()
            self._snell_law(ray_path)
            self._pseudo_bending(ray_path, iteration_index=iteration)
            convergence_metric, theoretical_travel_time, objective_residual = self._evaluate_iteration_metrics(
                ray_path=ray_path,
                observed_travel_time=normalized_observed_travel_time,
            )
            residual_delta = (
                np.inf if previous_iteration_metric is None else abs(previous_iteration_metric - convergence_metric)
            )

            previous_ray_path_for_display = previous_path.copy()
            added_middle_points = False
            if self._should_add_middle_points(
                ray_path,
                iteration_number=iteration + 1,
                convergence_metric=convergence_metric,
                convergence_metric_delta=residual_delta,
            ):
                added_middle_points = self._add_middle_points(ray_path)
                if added_middle_points:
                    previous_ray_path_for_display = self._align_previous_path_for_inserted_midpoints(
                        previous_path=previous_path,
                        current_path=ray_path.ray_path,
                    )
                    convergence_metric, theoretical_travel_time, objective_residual = self._evaluate_iteration_metrics(
                        ray_path=ray_path,
                        observed_travel_time=normalized_observed_travel_time,
                    )
                    previous_metric = None
                else:
                    previous_metric = convergence_metric
            else:
                previous_metric = convergence_metric

            residual_delta = (
                np.inf if previous_iteration_metric is None else abs(previous_iteration_metric - convergence_metric)
            )
            relative_residual_delta = self._relative_residual_delta(previous_iteration_metric, convergence_metric)
            if self._is_projected_no_progress_iteration(residual_delta):
                self._projected_no_progress_streak += 1
            else:
                self._projected_no_progress_streak = 0
            self.convergence = bool(
                residual_delta <= self.convergence_tolerance and self.last_constraint_violation_count == 0
            )

            self.last_residual = convergence_metric
            self.last_residual_delta = residual_delta
            self.last_relative_residual_delta = relative_residual_delta
            self.last_added_middle_points = added_middle_points
            self.last_theoretical_travel_time = theoretical_travel_time
            self.last_objective_residual = objective_residual
            diagnostics.append(
                PseudoBendingIterationDiagnostic(
                    iteration=iteration + 1,
                    ray_path=ray_path.ray_path.copy(),
                    previous_ray_path_for_display=previous_ray_path_for_display,
                    residual=convergence_metric,
                    residual_delta=residual_delta,
                    relative_residual_delta=relative_residual_delta,
                    convergence_tolerance=self.convergence_tolerance,
                    converged=self.convergence,
                    added_middle_points=added_middle_points,
                    update_scale=self.last_update_scale,
                    subdivision_count=ray_path.N - 1,
                    theoretical_travel_time=theoretical_travel_time,
                    observed_travel_time=np.nan
                    if normalized_observed_travel_time is None
                    else float(normalized_observed_travel_time),
                    objective_residual=objective_residual,
                    convergence_mode=self.ray_tracing_convergence_mode,
                )
            )
            if self._projected_no_progress_streak >= self._max_projected_no_progress_streak:
                self.last_stop_reason = "projected_no_progress_stall"
                break
            if self._check_convergence():
                self.last_stop_reason = "converged"
                break

        if self.last_stop_reason is None:
            self.last_stop_reason = "max_iterations_reached"

        ray_path.cal_travel_time(self.earth_model)
        self.last_elapsed_seconds = perf_counter() - started_at
        return diagnostics

    def _is_projected_no_progress_iteration(self, residual_delta: float) -> bool:
        """拘束違反が続いたまま改善量が止まった iteration かを判定します。"""
        if self.last_constraint_violation_count == 0:
            return False
        if not np.isfinite(residual_delta):
            return False
        return bool(residual_delta <= self.convergence_tolerance)
    
    def _snell_law(self, ray_path: RayPath) -> None:
        """boundary vertex を Snell 条件に近づくよう surface 上で更新します。

        関数の目的:
            pseudo-bending では動かせない boundary vertex を、局所 3 点走時が短くなる方向へ移動します。
        """
        if ray_path.discontinuity_cross_index is None or ray_path.M == 0:
            return

        updated_path = ray_path.ray_path.copy()
        for boundary_index in np.asarray(ray_path.discontinuity_cross_index, dtype=np.int64):
            updated_point = self._update_boundary_point_by_snell(
                path=updated_path,
                boundary_index=int(boundary_index),
                phase=ray_path.phase,
            )
            if updated_point is None:
                continue
            updated_path[boundary_index] = updated_point

        if np.all(np.isfinite(updated_path)):
            ray_path.update_path(updated_path)

    def _update_boundary_point_by_snell(
        self,
        path: Path3,
        boundary_index: int,
        phase: str,
    ) -> NDArray[np.float64] | None:
        """1 つの boundary vertex に bounded optimization を適用します。"""
        if boundary_index <= 0 or boundary_index >= path.shape[0] - 1:
            return None

        previous_point = path[boundary_index - 1]
        current_point = path[boundary_index]
        next_point = path[boundary_index + 1]
        surface = self._closest_boundary_surface(current_point)
        if surface is None:
            return None

        previous_side = self._point_side_against_surface(previous_point, surface)
        next_side = self._point_side_against_surface(next_point, surface)
        if previous_side == 0 or next_side == 0:
            return None

        horizontal_start = previous_point[:2]
        horizontal_end = next_point[:2]
        horizontal_direction = horizontal_end - horizontal_start
        horizontal_length_sq = float(np.dot(horizontal_direction, horizontal_direction))
        if horizontal_length_sq <= self.pseudo_bending_epsilon:
            return None

        current_parameter = float(
            np.clip(
                np.dot(current_point[:2] - horizontal_start, horizontal_direction) / horizontal_length_sq,
                0.0,
                1.0,
            )
        )

        def objective(parameter: float) -> float:
            candidate_point = self._boundary_point_on_surface(surface, horizontal_start + horizontal_direction * parameter)
            local_ray_path = RayPath(
                phase=phase,
                receiver=previous_point.copy(),
                source=next_point.copy(),
                discontinuity_cross_index=np.array([1], dtype=np.int64),
                ray_path=np.vstack((previous_point, candidate_point, next_point)),
            )
            return local_ray_path.cal_travel_time(self.earth_model)

        current_time = objective(current_parameter)
        result = minimize_scalar(
            objective,
            bounds=(0.0, 1.0),
            method="bounded",
            options={"xatol": 1.0e-5},
        )
        if not result.success or not np.isfinite(result.fun):
            return None
        if np.isfinite(current_time) and result.fun >= current_time - self.pseudo_bending_epsilon:
            return current_point.copy()

        return self._boundary_point_on_surface(
            surface,
            horizontal_start + horizontal_direction * float(np.clip(result.x, 0.0, 1.0)),
        )

    def _closest_boundary_surface(self, point: NDArray[np.float64]):
        surfaces = self._boundary_surfaces()
        closest_surface = None
        closest_distance = np.inf
        for surface in surfaces:
            distance = abs(float(point[2] - surface.depth_at(point[:2])))
            if distance < closest_distance:
                closest_distance = distance
                closest_surface = surface
        return closest_surface

    def _boundary_surfaces(self):
        return (_SURFACE_BOUNDARY, *self.earth_model.discontinuities)

    def _point_side_against_surface(self, point: NDArray[np.float64], surface) -> int:
        signed_distance = float(point[2] - surface.depth_at(point[:2]))
        if abs(signed_distance) <= max(self.pseudo_bending_epsilon, 1.0e-9):
            return 0
        return -1 if signed_distance < 0.0 else 1

    def _boundary_point_on_surface(
        self,
        surface,
        horizontal_point: NDArray[np.float64],
    ) -> NDArray[np.float64]:
        candidate = np.empty(3, dtype=np.float64)
        candidate[:2] = np.asarray(horizontal_point, dtype=np.float64)
        candidate[2] = surface.depth_at(candidate[:2])
        return candidate
    
    def _pseudo_bending(self, ray_path: RayPath, iteration_index: int = 0) -> float:
        """movable な interior point に pseudo-bending 更新を適用します。

        関数の目的:
            各 interior point を速度勾配の法線方向へ動かし、走時短縮方向の geometry を探します。

        Returns:
            float: 今回の interior point 更新量の最大値を返します。
        """
        self._initialize_segment_constraints(ray_path)
        self.last_update_scale = self._update_scale_for(iteration_index)
        if ray_path.N <= 2:
            self.convergence = True
            return 0.0

        path = ray_path.ray_path
        movable_mask = self._movable_point_mask(ray_path)
        if not np.any(movable_mask):
            self.convergence = True
            return 0.0

        updated_interior = self._compute_pseudo_bending_points(path, ray_path.phase)
        current_interior = path[1:-1]
        candidate_step_vectors = (updated_interior[movable_mask] - current_interior[movable_mask]) * self.last_update_scale
        finite_step_mask = np.all(np.isfinite(candidate_step_vectors), axis=1)
        step_vectors = np.zeros_like(candidate_step_vectors)
        step_vectors[finite_step_mask] = candidate_step_vectors[finite_step_mask]

        next_path = path.copy()
        next_interior = next_path[1:-1].copy()
        next_interior[movable_mask] = current_interior[movable_mask] + step_vectors
        next_interior, constraint_violation_count = self._apply_topology_constraints(
            interior_points=next_interior,
            movable_mask=movable_mask,
        )
        next_path[1:-1] = next_interior
        if not np.all(np.isfinite(next_path)):
            self.convergence = False
            return np.inf
        ray_path.update_path(next_path)
        self.last_constraint_violation_count = constraint_violation_count

        displacements = np.linalg.norm(next_interior[movable_mask] - current_interior[movable_mask], axis=1)
        residual = float(np.max(displacements)) if displacements.size > 0 else (np.inf if candidate_step_vectors.size > 0 else 0.0)
        return residual
    
    def _add_discontinuities_cross_point(self, ray_path: RayPath) -> None:
        """RayPath と不連続面の交点を boundary vertex として挿入します。

        関数の目的:
            境界を横切る segment を明示的な交点頂点へ分割し、Snell 更新や固定制約の対象にします。
        """
        if ray_path.N < 2:
            ray_path.update_discontinuity_cross_index(None)
            return

        path = ray_path.ray_path
        rebuilt_points: list[NDArray[np.float64]] = [path[0].copy()]

        for segment_index in range(path.shape[0] - 1):
            start_point = path[segment_index]
            end_point = path[segment_index + 1]
            crossings = self._segment_discontinuity_crossings(start_point, end_point)

            for parameter, crossing_point in crossings:
                if parameter <= self.pseudo_bending_epsilon:
                    continue

                if parameter >= 1.0 - self.pseudo_bending_epsilon:
                    continue

                if np.allclose(crossing_point, rebuilt_points[-1], atol=self.pseudo_bending_epsilon, rtol=0.0):
                    continue

                rebuilt_points.append(crossing_point)

            rebuilt_points.append(end_point.copy())

        rebuilt_path = np.vstack(rebuilt_points)
        ray_path.update_path(rebuilt_path)
        ray_path.update_discontinuity_cross_index(self._detect_boundary_vertex_indices(rebuilt_path))

    def _segment_discontinuity_crossings(
        self,
        start_point: NDArray[np.float64],
        end_point: NDArray[np.float64],
    ) -> list[tuple[float, NDArray[np.float64]]]:
        """1 セグメント上の全不連続面交点を、経路順に返します。"""
        crossings: list[tuple[float, NDArray[np.float64]]] = []

        for surface in self.earth_model.discontinuities:
            parameter = self._intersection_parameter_with_surface(start_point, end_point, surface)
            if parameter is None:
                continue

            crossing_point = start_point + (end_point - start_point) * parameter
            crossing_point = np.asarray(crossing_point, dtype=np.float64)
            crossing_point[2] = surface.depth_at(crossing_point[:2])
            crossings.append((parameter, crossing_point))

        crossings.sort(key=lambda item: item[0])
        return crossings

    def _intersection_parameter_with_surface(
        self,
        start_point: NDArray[np.float64],
        end_point: NDArray[np.float64],
        surface,
    ) -> float | None:
        """セグメントと 1 つの不連続面の交差位置を、区間 [0, 1] の比率で返します。"""
        tolerance = self.pseudo_bending_epsilon
        segment_vector = end_point - start_point

        start_signed_distance = start_point[2] - surface.depth_at(start_point[:2])
        end_signed_distance = end_point[2] - surface.depth_at(end_point[:2])

        if abs(start_signed_distance) <= tolerance and abs(end_signed_distance) <= tolerance:
            return None
        if abs(start_signed_distance) <= tolerance:
            return 0.0
        if abs(end_signed_distance) <= tolerance:
            return 1.0
        if start_signed_distance * end_signed_distance > 0.0:
            return None

        lower_parameter = 0.0
        upper_parameter = 1.0
        lower_signed_distance = start_signed_distance
        upper_signed_distance = end_signed_distance

        for _ in range(48):
            middle_parameter = 0.5 * (lower_parameter + upper_parameter)
            middle_point = start_point + segment_vector * middle_parameter
            middle_signed_distance = middle_point[2] - surface.depth_at(middle_point[:2])

            if abs(middle_signed_distance) <= tolerance:
                return middle_parameter

            if lower_signed_distance * middle_signed_distance <= 0.0:
                upper_parameter = middle_parameter
                upper_signed_distance = middle_signed_distance
            else:
                lower_parameter = middle_parameter
                lower_signed_distance = middle_signed_distance

        if abs(upper_signed_distance) < abs(lower_signed_distance):
            return upper_parameter
        return lower_parameter

    def _append_discontinuity_index(self, discontinuity_indices: list[int], index: int) -> None:
        if not discontinuity_indices or discontinuity_indices[-1] != index:
            discontinuity_indices.append(index)

    def _detect_boundary_vertex_indices(self, path: Path3) -> NDArray[np.int64] | None:
        """path 内で boundary surface 上にある頂点 index を検出します。"""
        if path.shape[0] <= 2:
            return None

        tolerance = max(self.pseudo_bending_epsilon, 1.0e-9)
        boundary_indices = [
            index
            for index in range(1, path.shape[0] - 1)
            if any(abs(float(path[index, 2]) - surface.depth_at(path[index, :2])) <= tolerance for surface in self._boundary_surfaces())
        ]
        if not boundary_indices:
            return None
        return np.asarray(boundary_indices, dtype=np.int64)

    def _add_middle_points(self, ray_path: RayPath) -> bool:
        """細分化可能な各 segment に中点を追加します。"""
        if ray_path.N < 2:
            self._last_insert_segment_mask = None
            return False

        self._initialize_segment_constraints(ray_path)

        insert_segment_mask = self._insertable_segment_mask(ray_path)
        insertable_segment_count = int(np.sum(insert_segment_mask))
        if insertable_segment_count == 0:
            self._last_insert_segment_mask = insert_segment_mask
            return False
        new_point_count = ray_path.N + insertable_segment_count
        if new_point_count > self.max_point_count:
            self._last_insert_segment_mask = insert_segment_mask
            return False

        path = ray_path.ray_path
        expanded_points: list[NDArray[np.float64]] = [path[0]]
        inserted_counts_before_vertex = np.zeros(ray_path.N, dtype=np.int64)
        expanded_lower_surfaces: list[object | None] = []
        expanded_upper_surfaces: list[object | None] = []

        insert_count = 0
        for segment_index in range(ray_path.N - 1):
            lower_surface = None if self._segment_lower_surfaces is None else self._segment_lower_surfaces[segment_index]
            upper_surface = None if self._segment_upper_surfaces is None else self._segment_upper_surfaces[segment_index]
            if insert_segment_mask[segment_index]:
                expanded_points.append(0.5 * (path[segment_index] + path[segment_index + 1]))
                insert_count += 1
                expanded_lower_surfaces.extend((lower_surface, lower_surface))
                expanded_upper_surfaces.extend((upper_surface, upper_surface))
            else:
                expanded_lower_surfaces.append(lower_surface)
                expanded_upper_surfaces.append(upper_surface)
            inserted_counts_before_vertex[segment_index + 1] = insert_count
            expanded_points.append(path[segment_index + 1])

        expanded_path = np.vstack(expanded_points)
        ray_path.update_path(expanded_path)
        self._last_insert_segment_mask = insert_segment_mask
        self._segment_lower_surfaces = expanded_lower_surfaces
        self._segment_upper_surfaces = expanded_upper_surfaces

        if ray_path.discontinuity_cross_index is None:
            return True

        ray_path.update_discontinuity_cross_index(
            ray_path.discontinuity_cross_index + inserted_counts_before_vertex[ray_path.discontinuity_cross_index]
        )
        return True

    def _insertable_segment_mask(self, ray_path: RayPath) -> NDArray[np.bool_]:
        segment_count = ray_path.N - 1
        if segment_count <= 0:
            return np.zeros(0, dtype=bool)
        insertable = np.ones(segment_count, dtype=bool)
        rigid_segment_mask = self._rigid_segment_mask(ray_path)
        if rigid_segment_mask.size > 0:
            insertable[rigid_segment_mask] = False
        if ray_path.discontinuity_cross_index is None:
            return insertable

        path = ray_path.ray_path
        discontinuity_indices = np.asarray(ray_path.discontinuity_cross_index, dtype=np.int64)
        left_vertex_indices = np.arange(segment_count, dtype=np.int64)
        right_vertex_indices = left_vertex_indices + 1
        left_is_discontinuity = np.isin(left_vertex_indices, discontinuity_indices)
        right_is_discontinuity = np.isin(right_vertex_indices, discontinuity_indices)
        shared_discontinuity_segments = np.flatnonzero(left_is_discontinuity & right_is_discontinuity)
        for segment_index in shared_discontinuity_segments:
            if self._segment_runs_along_discontinuity_surface(path[segment_index], path[segment_index + 1]):
                insertable[segment_index] = False
        return insertable

    def _segment_runs_along_discontinuity_surface(
        self,
        start_point: NDArray[np.float64],
        end_point: NDArray[np.float64],
    ) -> bool:
        tolerance = max(self.pseudo_bending_epsilon * 100.0, 1.0e-9)
        for surface in self._boundary_surfaces():
            start_depth = surface.depth_at(start_point[:2])
            end_depth = surface.depth_at(end_point[:2])
            if abs(float(start_point[2]) - start_depth) > tolerance:
                continue
            if abs(float(end_point[2]) - end_depth) > tolerance:
                continue
            return True
        return False

    def _movable_point_mask(self, ray_path: RayPath) -> NDArray[np.bool_]:
        """pseudo-bending で更新可能な interior point を返します。"""
        interior_indices = np.arange(1, ray_path.N - 1, dtype=np.int64)
        movable = np.ones(interior_indices.shape[0], dtype=bool)
        if ray_path.discontinuity_cross_index is None:
            rigid_segment_mask = self._rigid_segment_mask(ray_path)
            if rigid_segment_mask.size == 0:
                return movable
            for local_index, global_index in enumerate(interior_indices):
                if rigid_segment_mask[global_index - 1] or rigid_segment_mask[global_index]:
                    movable[local_index] = False
            return movable

        movable &= ~np.isin(interior_indices, ray_path.discontinuity_cross_index)
        rigid_segment_mask = self._rigid_segment_mask(ray_path)
        if rigid_segment_mask.size == 0:
            return movable
        for local_index, global_index in enumerate(interior_indices):
            if rigid_segment_mask[global_index - 1] or rigid_segment_mask[global_index]:
                movable[local_index] = False
        return movable

    def _boundary_vertex_indices(self, ray_path: RayPath) -> NDArray[np.int64] | None:
        if ray_path.discontinuity_cross_index is not None:
            return np.asarray(ray_path.discontinuity_cross_index, dtype=np.int64)
        return self._detect_boundary_vertex_indices(ray_path.ray_path)

    def _rigid_segment_mask(self, ray_path: RayPath) -> NDArray[np.bool_]:
        segment_count = ray_path.N - 1
        rigid = np.zeros(segment_count, dtype=bool)
        if segment_count <= 0 or self.min_subdividable_segment_length_km <= 0.0:
            return rigid

        boundary_indices = self._boundary_vertex_indices(ray_path)
        if boundary_indices is None or boundary_indices.size == 0:
            return rigid

        path = ray_path.ray_path
        source_leg_length = 0.0
        for segment_index in range(segment_count - 1, -1, -1):
            source_leg_length += self._segment_length(path[segment_index], path[segment_index + 1])
            if np.any(boundary_indices == segment_index):
                if source_leg_length <= self.min_subdividable_segment_length_km:
                    rigid[segment_index:] = True
                break

        receiver_leg_length = 0.0
        for segment_index in range(segment_count):
            receiver_leg_length += self._segment_length(path[segment_index], path[segment_index + 1])
            if np.any(boundary_indices == segment_index + 1):
                if receiver_leg_length <= self.min_subdividable_segment_length_km:
                    rigid[: segment_index + 1] = True
                break

        return rigid

    def _segment_length(
        self,
        start_point: NDArray[np.float64],
        end_point: NDArray[np.float64],
    ) -> float:
        return float(np.linalg.norm(np.asarray(end_point, dtype=np.float64) - np.asarray(start_point, dtype=np.float64)))

    def _compute_pseudo_bending_points(
        self,
        path: NDArray[np.float64],
        phase: str,
    ) -> NDArray[np.float64]:
        """現在 path から pseudo-bending の更新候補点列を計算します。"""
        previous_points = path[:-2]
        current_points = path[1:-1]
        next_points = path[2:]
        midpoint_points = 0.5 * (previous_points + next_points)
        chord_vectors = next_points - previous_points
        chord_lengths = np.linalg.norm(chord_vectors, axis=1)

        tangent_vectors = np.divide(
            chord_vectors,
            chord_lengths[:, np.newaxis],
            out=np.zeros_like(chord_vectors),
            where=chord_lengths[:, np.newaxis] > self.pseudo_bending_epsilon,
        )

        midpoint_velocities = self.earth_model.velocities_at(midpoint_points, phase)
        midpoint_gradients = self.earth_model.gradients_at(midpoint_points, phase)
        path_velocities = self.earth_model.velocities_at(path, phase)

        parallel_gradients = np.sum(midpoint_gradients * tangent_vectors, axis=1, keepdims=True) * tangent_vectors
        normal_gradients = midpoint_gradients - parallel_gradients
        normal_gradient_norms = np.linalg.norm(normal_gradients, axis=1)
        normal_directions = np.divide(
            normal_gradients,
            normal_gradient_norms[:, np.newaxis],
            out=np.zeros_like(normal_gradients),
            where=normal_gradient_norms[:, np.newaxis] > self.pseudo_bending_epsilon,
        )
        normal_gradient_components = np.sum(midpoint_gradients * normal_directions, axis=1)

        radii = self._solve_pseudo_bending_radii(
            midpoint_velocities=midpoint_velocities,
            edge_velocities=np.column_stack((path_velocities[:-2], path_velocities[2:])),
            current_velocities=path_velocities[1:-1],
            chord_lengths=chord_lengths,
            normal_gradient_components=normal_gradient_components,
        )

        updated_points = current_points.copy()
        active_mask = (
            (chord_lengths > self.pseudo_bending_epsilon)
            & (normal_gradient_norms > self.pseudo_bending_epsilon)
            & np.isfinite(radii)
        )
        updated_points[active_mask] = midpoint_points[active_mask] + normal_directions[active_mask] * radii[active_mask, np.newaxis]
        return updated_points

    def _solve_pseudo_bending_radii(
        self,
        midpoint_velocities: NDArray[np.float64],
        edge_velocities: NDArray[np.float64],
        current_velocities: NDArray[np.float64],
        chord_lengths: NDArray[np.float64],
        normal_gradient_components: NDArray[np.float64],
    ) -> NDArray[np.float64]:
        """pseudo-bending の法線移動半径を fixed-point iteration で解きます。"""
        radii = np.zeros_like(midpoint_velocities)
        trial_velocities = np.maximum(current_velocities.copy(), self.pseudo_bending_epsilon)
        safe_midpoint = np.maximum(midpoint_velocities, self.pseudo_bending_epsilon)

        for _ in range(self.pseudo_bending_fixed_point_steps):
            c_values = (edge_velocities[:, 0] + edge_velocities[:, 1]) / (2.0 * trial_velocities)
            denominators = 4.0 * c_values * normal_gradient_components
            active_mask = (np.abs(denominators) > self.pseudo_bending_epsilon) & (
                np.abs(c_values) > self.pseudo_bending_epsilon
            )
            linear_terms = np.zeros_like(radii)
            linear_terms[active_mask] = -(
                c_values[active_mask] * midpoint_velocities[active_mask] + 1.0
            ) / denominators[active_mask]

            radicands = linear_terms**2
            radicands[active_mask] += chord_lengths[active_mask] ** 2 / (2.0 * c_values[active_mask] * safe_midpoint[active_mask])
            radii = np.zeros_like(radii)
            radii[active_mask] = linear_terms[active_mask] + np.sqrt(np.maximum(radicands[active_mask], 0.0))
            trial_velocities = np.maximum(
                midpoint_velocities + normal_gradient_components * radii,
                self.pseudo_bending_epsilon,
            )

        return radii

    def _resolve_model_depth_upper_bound(self) -> float:
        velocity_model_depths = getattr(self.earth_model.velocity_model, "depths", None)
        if velocity_model_depths is not None:
            return float(np.max(np.asarray(velocity_model_depths, dtype=np.float64)))

        velocity_model_depth_bottoms = getattr(self.earth_model.velocity_model, "depth_bottoms", None)
        if velocity_model_depth_bottoms is not None:
            return float(np.max(np.asarray(velocity_model_depth_bottoms, dtype=np.float64)))

        return np.inf

    def _initialize_segment_constraints(self, ray_path: RayPath) -> None:
        """各 segment が属する層の上下境界を初期化します。"""
        segment_count = ray_path.N - 1
        if segment_count <= 0:
            self._segment_lower_surfaces = None
            self._segment_upper_surfaces = None
            return
        if (
            self._segment_lower_surfaces is not None
            and self._segment_upper_surfaces is not None
            and len(self._segment_lower_surfaces) == segment_count
            and len(self._segment_upper_surfaces) == segment_count
        ):
            return

        lower_surfaces: list[object | None] = []
        upper_surfaces: list[object | None] = []
        for segment_index in range(segment_count):
            lower_surface, upper_surface = self._segment_constraint_surfaces(
                ray_path.ray_path[segment_index],
                ray_path.ray_path[segment_index + 1],
            )
            lower_surfaces.append(lower_surface)
            upper_surfaces.append(upper_surface)
        self._segment_lower_surfaces = lower_surfaces
        self._segment_upper_surfaces = upper_surfaces

    def _segment_constraint_surfaces(
        self,
        start_point: NDArray[np.float64],
        end_point: NDArray[np.float64],
    ) -> tuple[object | None, object | None]:
        if self._segment_runs_along_discontinuity_surface(start_point, end_point):
            midpoint = 0.5 * (start_point + end_point)
            surface = self._closest_boundary_surface(midpoint)
            return surface, surface

        midpoint = 0.5 * (start_point + end_point)
        return self._bracketing_surfaces_for_point(midpoint)

    def _bracketing_surfaces_for_point(
        self,
        point: NDArray[np.float64],
    ) -> tuple[object | None, object | None]:
        tolerance = max(self.pseudo_bending_epsilon, 1.0e-9)
        point_depth = float(point[2])
        lower_surface = _SURFACE_BOUNDARY
        lower_depth = float(_SURFACE_BOUNDARY.depth_at(point[:2]))
        upper_surface = None
        upper_depth = np.inf

        for surface in self._boundary_surfaces():
            surface_depth = float(surface.depth_at(point[:2]))
            if surface_depth < point_depth - tolerance and surface_depth >= lower_depth:
                lower_surface = surface
                lower_depth = surface_depth
            elif surface_depth > point_depth + tolerance and surface_depth <= upper_depth:
                upper_surface = surface
                upper_depth = surface_depth

        return lower_surface, upper_surface

    def _constraint_depth_range_for_vertex(
        self,
        vertex_index: int,
        horizontal_point: NDArray[np.float64],
    ) -> tuple[float, float]:
        if self._segment_lower_surfaces is None or self._segment_upper_surfaces is None:
            return (float(_SURFACE_BOUNDARY.depth_at(horizontal_point)), self._model_depth_upper_bound)

        lower_depths: list[float] = []
        upper_depths: list[float] = []
        for segment_index in (vertex_index - 1, vertex_index):
            if segment_index < 0 or segment_index >= len(self._segment_lower_surfaces):
                continue
            lower_surface = self._segment_lower_surfaces[segment_index]
            upper_surface = self._segment_upper_surfaces[segment_index]
            lower_depths.append(
                float(_SURFACE_BOUNDARY.depth_at(horizontal_point))
                if lower_surface is None
                else float(lower_surface.depth_at(horizontal_point))
            )
            upper_depths.append(
                self._model_depth_upper_bound
                if upper_surface is None
                else float(upper_surface.depth_at(horizontal_point))
            )

        if not lower_depths:
            lower_depths.append(float(_SURFACE_BOUNDARY.depth_at(horizontal_point)))
        if not upper_depths:
            upper_depths.append(self._model_depth_upper_bound)
        return max(lower_depths), min(upper_depths)

    def _apply_topology_constraints(
        self,
        interior_points: NDArray[np.float64],
        movable_mask: NDArray[np.bool_],
    ) -> tuple[NDArray[np.float64], int]:
        """更新候補点を許容層内へ clip し、family topology を保ちます。"""
        constrained_points = interior_points.copy()
        if not np.any(movable_mask):
            return constrained_points, 0

        boundary_margin = max(self.pseudo_bending_epsilon * 10.0, 1.0e-8)
        violation_count = 0
        for local_index, is_movable in enumerate(movable_mask):
            if not is_movable:
                continue
            global_index = local_index + 1
            point = constrained_points[local_index].copy()
            lower_depth, upper_depth = self._constraint_depth_range_for_vertex(global_index, point[:2])
            min_depth = lower_depth + boundary_margin
            max_depth = upper_depth - boundary_margin
            if not np.isfinite(max_depth):
                max_depth = self._model_depth_upper_bound - boundary_margin
            if max_depth <= min_depth:
                target_depth = 0.5 * (lower_depth + upper_depth)
                if not np.isfinite(target_depth):
                    target_depth = point[2]
                if abs(float(point[2]) - float(target_depth)) > self.pseudo_bending_epsilon:
                    violation_count += 1
                point[2] = target_depth
                constrained_points[local_index] = point
                continue

            clipped_depth = float(np.clip(point[2], min_depth, max_depth))
            if abs(clipped_depth - float(point[2])) > self.pseudo_bending_epsilon:
                violation_count += 1
                point[2] = clipped_depth
                constrained_points[local_index] = point

        return constrained_points, violation_count

    def _should_add_middle_points(
        self,
        ray_path: RayPath,
        iteration_number: int,
        convergence_metric: float,
        convergence_metric_delta: float,
    ) -> bool:
        """収束がまだ粗い偶数 iteration で細分化するかを判定します。"""
        if self.ray_tracing_convergence_mode == OBSERVED_RESIDUAL_DELTA_CONVERGENCE:
            if convergence_metric <= self.convergence_tolerance:
                return False
        else:
            if np.isfinite(convergence_metric_delta) and convergence_metric_delta <= self.convergence_tolerance:
                return False
        if iteration_number <= 1:
            return False
        if iteration_number % 2 != 0:
            return False
        return (ray_path.N + int(np.sum(self._insertable_segment_mask(ray_path)))) <= self.max_point_count

    def _evaluate_iteration_metrics(
        self,
        ray_path: RayPath,
        observed_travel_time: float | None,
    ) -> tuple[float, float, float]:
        """収束判定指標、理論走時、objective residual をまとめて計算します。"""
        theoretical_travel_time = ray_path.cal_travel_time(self.earth_model)
        objective_residual = self._objective_residual(theoretical_travel_time, observed_travel_time)
        if self.ray_tracing_convergence_mode == OBSERVED_RESIDUAL_DELTA_CONVERGENCE:
            return objective_residual, theoretical_travel_time, objective_residual
        return theoretical_travel_time, theoretical_travel_time, objective_residual

    def _objective_residual(
        self,
        theoretical_travel_time: float,
        observed_travel_time: float | None,
    ) -> float:
        """観測走時がある場合のみ objective residual を返します。"""
        if observed_travel_time is None:
            return np.nan
        return self._travel_time_rms(theoretical_travel_time, observed_travel_time)

    def _align_previous_path_for_inserted_midpoints(
        self,
        previous_path: Path3,
        current_path: Path3,
    ) -> Path3:
        """細分化後表示用に、前回 path を現在頂点数へ合わせ込みます。"""
        if self._last_insert_segment_mask is None:
            return current_path.copy()

        aligned_path = current_path.copy()
        current_index = 0
        aligned_path[current_index] = previous_path[0]
        for segment_index in range(previous_path.shape[0] - 1):
            if self._last_insert_segment_mask[segment_index]:
                current_index += 1
                aligned_path[current_index] = current_path[current_index]
            current_index += 1
            aligned_path[current_index] = previous_path[segment_index + 1]
        return aligned_path

    def _relative_residual_delta(self, previous_residual: float | None, residual: float) -> float:
        """前 iteration に対する相対更新量を返します。"""
        if previous_residual is None:
            return np.inf
        if not np.isfinite(previous_residual) or previous_residual <= self.pseudo_bending_epsilon:
            return np.inf
        return float(abs(residual / previous_residual))

    def _travel_time_rms_residual(
        self,
        ray_path: RayPath,
        observed_travel_time: float,
    ) -> float:
        """現在の RayPath に対する observed travel time 残差を返します。"""
        theoretical_travel_time = ray_path.cal_travel_time(self.earth_model)
        return self._travel_time_rms(theoretical_travel_time, observed_travel_time)

    def _travel_time_rms(self, theoretical_travel_time: float, observed_travel_time: float) -> float:
        theoretical = float(theoretical_travel_time)
        observed = float(observed_travel_time)
        if not np.isfinite(theoretical) or not np.isfinite(observed):
            return np.inf
        return float(abs(theoretical - observed))

    def _update_scale_for(self, iteration_index: int) -> float:
        """iteration index に応じた update scale を線形補間で返します。"""
        if self.max_iterations <= 1:
            return self.update_scale_start
        normalized_iteration = float(np.clip(iteration_index, 0, self.max_iterations - 1)) / float(self.max_iterations - 1)
        return self.update_scale_start + (self.update_scale_end - self.update_scale_start) * normalized_iteration

    def _validate_update_scale(self, value: float, parameter_name: str) -> float:
        scale = float(value)
        if not np.isfinite(scale) or scale <= 0.0:
            raise ValueError(f"{parameter_name} must be a positive finite number")
        return scale

    def _validate_positive_scalar(self, value: float, parameter_name: str) -> float:
        scalar = float(value)
        if not np.isfinite(scalar) or scalar <= 0.0:
            raise ValueError(f"{parameter_name} must be a positive finite number")
        return scalar

    def _validate_convergence_mode(self, value: str) -> str:
        """収束モード名を settings 正規形へ変換します。"""
        return normalize_ray_tracing_convergence_mode(value)

    def _normalize_observed_travel_time(self, observed_travel_time: float | None) -> float | None:
        """現在の convergence mode に応じて observed travel time を検証します。"""
        if observed_travel_time is None:
            if self.ray_tracing_convergence_mode == OBSERVED_RESIDUAL_DELTA_CONVERGENCE:
                raise ValueError(
                    "observed_travel_time must be provided when ray_tracing_convergence_mode is observed_residual_delta"
                )
            return None
        value = float(observed_travel_time)
        if not np.isfinite(value):
            raise ValueError("observed_travel_time must be a finite number")
        return value

    def _validate_non_negative_scalar(self, value: float, parameter_name: str) -> float:
        scalar = float(value)
        if not np.isfinite(scalar) or scalar < 0.0:
            raise ValueError(f"{parameter_name} must be a non-negative finite number")
        return scalar

    def _validate_turning_depth_ratio(self, value: float) -> float:
        ratio = float(value)
        if not np.isfinite(ratio) or not 0.0 <= ratio <= 1.0:
            raise ValueError("initial_turning_depth_ratio must be between 0.0 and 1.0")
        return ratio

    def _validate_max_point_count(self, value: int) -> int:
        point_count = int(value)
        if point_count < 4:
            raise ValueError("max_point_count must be at least 4")
        return point_count

    def _validate_fixed_point_steps(self, value: int) -> int:
        return self._validate_positive_integer(value, "pseudo_bending_fixed_point_steps")

    def _validate_positive_integer(self, value: int, parameter_name: str) -> int:
        integer_value = int(value)
        if integer_value < 1:
            raise ValueError(f"{parameter_name} must be at least 1")
        return integer_value
