import numpy as np
import pytest

from seismic_tomography.domain.earth_model.earth_model import EarthModel, FixedDepthDiscontinuity
from seismic_tomography.domain.earth_model.velocity_models import PiecewiseConstantLayeredVelocityModel
from seismic_tomography.domain.ray_path import RayPath


def _analytic_travel_time_for_linear_depth_velocity(ray_path: RayPath, a: float, b: float) -> float:
    segment_vectors = np.diff(ray_path.ray_path, axis=0)
    segment_lengths = np.linalg.norm(segment_vectors, axis=1)
    start_depths = ray_path.ray_path[:-1, RayPath.DEPTH_INDEX]
    end_depths = ray_path.ray_path[1:, RayPath.DEPTH_INDEX]
    start_velocities = a * start_depths + b
    end_velocities = a * end_depths + b
    delta_velocities = end_velocities - start_velocities
    segment_times = np.empty_like(segment_lengths, dtype=np.float64)
    constant_mask = np.abs(delta_velocities) <= 1.0e-12
    segment_times[constant_mask] = segment_lengths[constant_mask] / start_velocities[constant_mask]

    varying_mask = ~constant_mask
    if np.any(varying_mask):
        segment_times[varying_mask] = (
            segment_lengths[varying_mask]
            * np.log(end_velocities[varying_mask] / start_velocities[varying_mask])
            / delta_velocities[varying_mask]
        )

    return float(np.sum(segment_times))


def test_from_endpoints_builds_receiver_to_source_path() -> None:
    # RayPath の基本契約は receiver から source へ向かう順序です。
    source = np.array([10.0, 20.0, 300.0])
    receiver = np.array([11.0, 21.0, 0.0])

    ray_path = RayPath.from_endpoints(source=source, receiver=receiver, phase="P")

    np.testing.assert_allclose(ray_path.first_point, receiver)
    np.testing.assert_allclose(ray_path.last_point, source)
    np.testing.assert_allclose(ray_path.ray_path, np.vstack((receiver, source)))
    assert ray_path.discontinuity_cross_index is None
    assert ray_path.phase == "P"
    assert ray_path.N == 2
    assert ray_path.M == 0


def test_coordinate_accessors_expose_colatitude_longitude_depth_order() -> None:
    # 各軸の意味を accessor で固定しておくと、後続の格子変換責務を外へ出しやすくなります。
    ray_path = RayPath.from_endpoints(
        source=[10.0, 20.0, 300.0],
        receiver=[11.0, 21.0, 0.0],
        phase="P",
    )

    assert RayPath.coordinate_labels() == ("colatitude", "longitude", "depth")
    assert ray_path.colatitude_at(0) == 11.0
    assert ray_path.longitude_at(0) == 21.0
    assert ray_path.depth_at(0) == 0.0
    np.testing.assert_allclose(ray_path.point_at(0), ray_path.receiver)


def test_update_path_rejects_order_that_breaks_receiver_source_contract() -> None:
    # 経路更新時も receiver -> source の順序規約を破るデータは受け入れません。
    ray_path = RayPath.from_endpoints(
        source=[10.0, 20.0, 300.0],
        receiver=[11.0, 21.0, 0.0],
        phase="P",
    )

    with pytest.raises(ValueError, match="ray_path must start at receiver"):
        ray_path.update_path(
            np.array(
                [
                    [10.0, 20.0, 300.0],
                    [11.0, 21.0, 0.0],
                ]
            )
        )


def test_init_rejects_non_3d_points() -> None:
    # 解析対象は 3 次元空間前提なので、端点は shape (3,) に限定します。
    with pytest.raises(ValueError, match=r"Expected shape \(3,\)"):
        RayPath.from_endpoints(source=[10.0, 20.0], receiver=[11.0, 21.0, 0.0], phase="P")


def test_update_discontinuity_cross_index_accepts_none_and_index_array() -> None:
    # 反復計算の途中で、未交差状態と交差済み状態を明示的に切り替えられる必要があります。
    ray_path = RayPath.from_endpoints(
        source=[10.0, 20.0, 300.0],
        receiver=[11.0, 21.0, 0.0],
        phase="P",
    )

    ray_path.update_discontinuity_cross_index([3, 7])
    np.testing.assert_array_equal(ray_path.discontinuity_cross_index, np.array([3, 7], dtype=np.int64))
    assert ray_path.M == 2

    ray_path.update_discontinuity_cross_index(None)
    assert ray_path.discontinuity_cross_index is None
    assert ray_path.M == 0


def test_cal_travel_time_matches_linear_depth_velocity_closed_form_for_various_a_b() -> None:
    a_b_pairs = (
        (0.0, 4.5),
        (0.002, 4.8),
        (0.005, 5.0),
        (0.01, 5.5),
    )
    ray_path = RayPath(
        phase="P",
        receiver=np.array([0.0, 0.0, 0.0]),
        source=np.array([180.0, 0.0, 150.0]),
        ray_path=np.array(
            [
                [0.0, 0.0, 0.0],
                [45.0, 0.0, 60.0],
                [120.0, 0.0, 110.0],
                [180.0, 0.0, 150.0],
            ],
            dtype=np.float64,
        ),
    )
    errors: list[float] = []

    for a, b in a_b_pairs:
        depths = np.array([0.0, 50.0, 100.0, 150.0, 250.0], dtype=np.float64)
        p_velocities = a * depths + b
        s_velocities = 0.6 * p_velocities
        earth_model = EarthModel.from_depth_profile(depths=depths, p_velocities=p_velocities, s_velocities=s_velocities)
        expected = _analytic_travel_time_for_linear_depth_velocity(ray_path, a=a, b=b)
        actual = ray_path.cal_travel_time(earth_model)
        errors.append(actual - expected)

    np.testing.assert_allclose(errors, np.zeros(len(errors)), atol=1.0e-12, rtol=0.0)


def test_cal_travel_time_uses_one_sided_velocities_at_discontinuity_vertices() -> None:
    earth_model = EarthModel(
        velocity_model=PiecewiseConstantLayeredVelocityModel(
            depth_tops=np.array([0.0, 5.0], dtype=np.float64),
            depth_bottoms=np.array([5.0, 120.0], dtype=np.float64),
            p_velocities=np.array([1.0, 4.0], dtype=np.float64),
            s_velocities=np.array([1.0, 4.0], dtype=np.float64),
        ),
        discontinuities=(FixedDepthDiscontinuity(name="discon1", depth=5.0),),
    )
    crossing_distance = 1.1161219459869858
    ray_path = RayPath(
        phase="P",
        receiver=np.array([0.0, 0.0, 0.0]),
        source=np.array([10.0, 0.0, 10.0]),
        discontinuity_cross_index=np.array([1], dtype=np.int64),
        ray_path=np.array(
            [
                [0.0, 0.0, 0.0],
                [crossing_distance, 0.0, 5.0],
                [10.0, 0.0, 10.0],
            ],
            dtype=np.float64,
        ),
    )

    travel_time = ray_path.cal_travel_time(earth_model)
    expected = np.sqrt(crossing_distance**2 + 25.0) + np.sqrt((10.0 - crossing_distance) ** 2 + 25.0) / 4.0

    assert travel_time == pytest.approx(expected, rel=0.0, abs=1.0e-9)
