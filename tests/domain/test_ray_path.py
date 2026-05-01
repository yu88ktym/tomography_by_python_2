import numpy as np
import pytest

from seismic_tomography.ray_tracing_service.domain.ray_path import RayPath


def test_from_endpoints_builds_receiver_to_source_path() -> None:
    # RayPath の基本契約は receiver から source へ向かう順序です。
    source = np.array([10.0, 20.0, 300.0])
    receiver = np.array([11.0, 21.0, 0.0])

    ray_path = RayPath.from_endpoints(source=source, receiver=receiver, phase="P") 
    # Raypath インスタンスの作り方：
    # - from_endpoints クラスメソッドを使用して、震源と観測点の位置情報から RayPath を構築します。
    # - phase は "P" として指定します。

    np.testing.assert_allclose(ray_path.first_point, receiver) # receiver から始まることを確認します。
    np.testing.assert_allclose(ray_path.last_point, source) # source で終わることを確認します。
    
    # ray_pathが receiver と source の順序で構成されていることを確認します。
    np.testing.assert_allclose(ray_path.ray_path, np.vstack((receiver, source)))
    
    # 観測点と震源は不連続面上に置かないため、初期状態では交点情報を持ちません。
    assert ray_path.discontinuity_cross_index is None
    assert ray_path.phase == "P"
    assert ray_path.N == 2
    assert ray_path.M == 0


def test_coordinate_accessors_expose_colatitude_longitude_depth_order() -> None:
    # 各軸の意味を accessor で固定しておくと、後続の格子変換責務を外へ出しやすくなります。
    ray_path = RayPath.from_endpoints(
        source=[10.0, 20.0, 300.0],
        receiver=[11.0, 21.0, 0.0],
    )

    # RayPath の座標は (colatitude, longitude, depth) の順で表されることを明示的に示すためのテストです。
    assert RayPath.coordinate_labels() == ("colatitude", "longitude", "depth")
    
    # アクセサが正しい軸に対応していることを確認します。
    assert ray_path.colatitude_at(0) == 11.0
    assert ray_path.longitude_at(0) == 21.0
    assert ray_path.depth_at(0) == 0.0
    
    # depth の絶対値に依存せず、先頭点が receiver であることだけを契約として確認します。
    np.testing.assert_allclose(ray_path.point_at(0), ray_path.receiver)


def test_update_path_rejects_order_that_breaks_receiver_source_contract() -> None:
    # 経路更新時も receiver -> source の順序規約を破るデータは受け入れません。
    # 後から経路を更新する際も、receiver から source へ向かう順序を維持することが求められます。
    ray_path = RayPath.from_endpoints(
        source=[10.0, 20.0, 300.0],
        receiver=[11.0, 21.0, 0.0],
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
        RayPath.from_endpoints(source=[10.0, 20.0], receiver=[11.0, 21.0, 0.0])

def test_update_discontinuity_cross_index_accepts_none_and_index_array() -> None:
    # 反復計算の途中で、未交差状態と交差済み状態を明示的に切り替えられる必要があります。
    ray_path = RayPath.from_endpoints(
        source=[10.0, 20.0, 300.0],
        receiver=[11.0, 21.0, 0.0],
    )

    ray_path.update_discontinuity_cross_index([3, 7])
    np.testing.assert_array_equal(ray_path.discontinuity_cross_index, np.array([3, 7], dtype=np.int64))
    assert ray_path.M == 2

    ray_path.update_discontinuity_cross_index(None)
    assert ray_path.discontinuity_cross_index is None
    assert ray_path.M == 0
