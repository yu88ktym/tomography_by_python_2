from types import SimpleNamespace

import numpy as np
import pytest

from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.ray_tracing.ray_path import RayPath
from seismic_tomography.services.ray_tracing_service import RayTracingService


def build_settings(
    ray_solver_algorithm: str = "pseudo_bending",
    max_iterations: int = 3,
    phase: str | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(ray_solver_algorithm=ray_solver_algorithm, max_iterations=max_iterations, phase=phase)


def build_earth_model() -> EarthModel:
    # service テストでは EarthModel の詳細は不要なので、最小の 1 次元モデルで十分です。
    return EarthModel.from_depth_profile(
        depths=[0.0, 100.0],
        p_velocities=[6.0, 8.0],
        s_velocities=[3.5, 4.5],
    )


def test_build_ray_path_set_returns_all_source_receiver_pairs() -> None:
    # 震源と観測点の全組み合わせが後続の tracing 対象になります。
    service = RayTracingService(
        earth_model=build_earth_model(),
        ray_solver=None,
        sources=[],
        receivers=[],
        settings=build_settings(),
    )

    pairs = service.build_ray_path_set(
        source=[np.array([1.0, 2.0, 3.0]), np.array([4.0, 5.0, 6.0])],
        receiver=[np.array([7.0, 8.0, 0.0]), np.array([9.0, 10.0, 0.0])],
    )

    assert len(pairs) == 4
    np.testing.assert_allclose(pairs[0][0], np.array([1.0, 2.0, 3.0]))
    np.testing.assert_allclose(pairs[0][1], np.array([7.0, 8.0, 0.0]))
    np.testing.assert_allclose(pairs[-1][0], np.array([4.0, 5.0, 6.0]))
    np.testing.assert_allclose(pairs[-1][1], np.array([9.0, 10.0, 0.0]))


def test_trace_ray_returns_ray_path_for_supported_algorithm() -> None:
    # 現時点の擬似曲げ法ファクトリは、少なくとも RayPath の契約を満たした結果を返す必要があります。
    service = RayTracingService(
        earth_model=build_earth_model(),
        ray_solver=None,
        sources=[],
        receivers=[],
        settings=build_settings(),
    )

    ray_path = service.trace_ray(
        source=np.array([10.0, 20.0, 300.0]),
        receiver=np.array([11.0, 21.0, 0.0]),
        phase="P",
    )

    assert isinstance(ray_path, RayPath)
    np.testing.assert_allclose(ray_path.first_point, np.array([11.0, 21.0, 0.0]))
    np.testing.assert_allclose(ray_path.last_point, np.array([10.0, 20.0, 300.0]))
    assert ray_path.discontinuity_cross_index is None
    assert ray_path.M == 0


def test_trace_ray_rejects_unsupported_algorithm() -> None:
    # サポート外アルゴリズムは早めに弾き、計算経路を曖昧にしません。
    service = RayTracingService(
        earth_model=build_earth_model(),
        ray_solver=None,
        sources=[],
        receivers=[],
        settings=build_settings(ray_solver_algorithm="unsupported"),
    )

    with pytest.raises(ValueError, match="Unsupported ray solver algorithm"):
        service.trace_ray(
            source=np.array([10.0, 20.0, 300.0]),
            receiver=np.array([11.0, 21.0, 0.0]),
            phase="P",
        )


def test_create_rays_requires_explicit_phase_when_settings_do_not_define_it() -> None:
    service = RayTracingService(
        earth_model=build_earth_model(),
        ray_solver=None,
        sources=[np.array([10.0, 20.0, 300.0])],
        receivers=[np.array([11.0, 21.0, 0.0])],
        settings=build_settings(phase=None),
    )

    with pytest.raises(ValueError, match="phase must be specified"):
        service.create_rays()
