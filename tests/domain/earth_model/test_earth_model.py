import numpy as np
import pytest

from seismic_tomography.domain.earth_model.earth_model import (
    EarthModel,
    FixedDepthDiscontinuity,
    GriddedDiscontinuity,
    LayerVelocityAdjustments,
)
from seismic_tomography.domain.earth_model.velocity_models import PiecewiseConstantLayeredVelocityModel


def test_depth_profile_model_returns_interpolated_velocity_and_gradient() -> None:
    # 1 次元速度モデルでは、深さ方向の補間と勾配だけが有効です。
    model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 8.0, 10.0],
        s_velocities=[3.5, 4.5, 5.5],
    )

    velocity = model.velocity_at([30.0, 140.0, 50.0], "P")
    gradient = model.gradient_at([30.0, 140.0, 50.0], "P")

    assert velocity == pytest.approx(7.0)
    np.testing.assert_allclose(gradient, np.array([0.0, 0.0, 0.02]))
    assert model.layer_index_at([30.0, 140.0, 50.0]) == 0


def test_fixed_depth_discontinuity_changes_layer_index() -> None:
    # 固定深さの不連続面でも、EarthModel の問い合わせ API は同じです。
    model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 8.0, 10.0],
        s_velocities=[3.5, 4.5, 5.5],
        discontinuities=[FixedDepthDiscontinuity(name="moho", depth=35.0)],
    )

    assert model.discontinuity_depth("moho", [30.0, 140.0]) == pytest.approx(35.0)
    assert model.layer_index_at([30.0, 140.0, 20.0]) == 0
    assert model.layer_index_at([30.0, 140.0, 50.0]) == 1


def test_gridded_discontinuity_depth_can_vary_horizontally() -> None:
    # 3 次元形状の不連続面は、水平位置ごとに異なる深さを返します。
    model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 8.0, 10.0],
        s_velocities=[3.5, 4.5, 5.5],
        discontinuities=[
            GriddedDiscontinuity(
                name="moho",
                colatitudes=[10.0, 20.0],  # type: ignore
                longitudes=[100.0, 110.0],  # type: ignore
                depths=np.array([[30.0, 40.0], [50.0, 60.0]]),
            )
        ],
    )

    assert model.discontinuity_depth("moho", [15.0, 105.0]) == pytest.approx(45.0)
    assert model.layer_index_at([15.0, 105.0, 44.0]) == 0
    assert model.layer_index_at([15.0, 105.0, 46.0]) == 1


def test_velocity_grid_model_supports_3d_velocity_queries() -> None:
    # 3 次元速度モデルでは、水平成分を含む勾配を返せる必要があります。
    colatitudes = np.array([10.0, 20.0])
    longitudes = np.array([100.0, 110.0])
    depths = np.array([0.0, 100.0])
    p_velocities = np.zeros((2, 2, 2), dtype=np.float64)
    s_velocities = np.zeros((2, 2, 2), dtype=np.float64)

    for i, colatitude in enumerate(colatitudes):
        for j, longitude in enumerate(longitudes):
            for k, depth in enumerate(depths):
                p_velocities[i, j, k] = 5.0 + 0.1 * colatitude + 0.01 * longitude + 0.001 * depth
                s_velocities[i, j, k] = 3.0 + 0.05 * colatitude + 0.005 * longitude + 0.0005 * depth

    model = EarthModel.from_velocity_grid(
        colatitudes=colatitudes,
        longitudes=longitudes,
        depths=depths,
        p_velocities=p_velocities,
        s_velocities=s_velocities,
        discontinuities=[
            GriddedDiscontinuity(
                name="moho",
                colatitudes=colatitudes,
                longitudes=longitudes,
                depths=np.array([[30.0, 35.0], [40.0, 45.0]]),
            )
        ],
    )

    velocity = model.velocity_at([15.0, 105.0, 50.0], "P")
    gradient = model.gradient_at([15.0, 105.0, 50.0], "P")

    assert velocity == pytest.approx(7.6)
    np.testing.assert_allclose(gradient, np.array([0.1, 0.01, 0.001]), atol=1.0e-10)


def test_layer_adjustments_apply_per_layer_without_hiding_discontinuities() -> None:
    # 層補正は速度場そのものを置き換えず、層ごとの倍率として適用します。
    model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 8.0, 10.0],
        s_velocities=[3.5, 4.5, 5.5],
        discontinuities=[FixedDepthDiscontinuity(name="moho", depth=35.0)],
        layer_adjustments=LayerVelocityAdjustments({0: {"P": 0.05}, 1: {"P": -0.10}}),
    )

    above_velocity, below_velocity = model.velocity_across_discontinuity("moho", [30.0, 140.0], "P")

    assert above_velocity == pytest.approx(6.69998 * 1.05, rel=1.0e-5)
    assert below_velocity == pytest.approx(6.70002 * 0.90, rel=1.0e-5)


def test_layer_adjustments_reject_large_perturbations() -> None:
    # 層補正の暴走を防ぐため、仕様上の上限を超える補正率は受け入れません。
    with pytest.raises(ValueError, match=r"exceeds \+/-10%"):
        LayerVelocityAdjustments({0: {"P": 0.11}})


def test_batch_queries_return_vectorized_velocities_gradients_and_layer_indices() -> None:
    model = EarthModel.from_depth_profile(
        depths=[0.0, 100.0, 200.0],
        p_velocities=[6.0, 8.0, 10.0],
        s_velocities=[3.5, 4.5, 5.5],
        discontinuities=[FixedDepthDiscontinuity(name="moho", depth=35.0)],
        layer_adjustments=LayerVelocityAdjustments({1: {"P": 0.10}}),
    )

    points = np.array(
        [
            [30.0, 140.0, 20.0],
            [30.0, 140.0, 50.0],
        ]
    )

    velocities = model.velocities_at(points, "P")
    gradients = model.gradients_at(points, "P")
    layer_indices = model.layer_indices_at(points)

    np.testing.assert_allclose(velocities, np.array([6.4, 7.7]))
    np.testing.assert_allclose(
        gradients,
        np.array(
            [
                [0.0, 0.0, 0.02],
                [0.0, 0.0, 0.022],
            ]
        ),
    )
    np.testing.assert_array_equal(layer_indices, np.array([0, 1], dtype=np.int64))


def test_piecewise_constant_layered_velocity_model_keeps_sharp_velocity_jump() -> None:
    model = PiecewiseConstantLayeredVelocityModel(
        depth_tops=np.array([0.0, 5.0], dtype=np.float64),
        depth_bottoms=np.array([5.0, 120.0], dtype=np.float64),
        p_velocities=np.array([1.0, 4.0], dtype=np.float64),
        s_velocities=np.array([1.0, 4.0], dtype=np.float64),
    )

    velocities = model.velocities_at(
        np.array(
            [
                [0.0, 0.0, 4.999],
                [0.0, 0.0, 5.0],
                [0.0, 0.0, 5.001],
            ],
            dtype=np.float64,
        ),
        "P",
    )
    gradients = model.gradients_at(np.array([[0.0, 0.0, 5.0]], dtype=np.float64), "P")

    np.testing.assert_allclose(velocities, np.array([1.0, 4.0, 4.0]))
    np.testing.assert_allclose(gradients, np.zeros((1, 3), dtype=np.float64))
