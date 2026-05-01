# EarthModel API Design

## この文書の目的

この文書は、[src/domain/earth_model.py](../src/domain/earth_model.py) を NumPy 中心の API へ寄せる場合に、どのような public API 形がもっとも安全で、かつ [src/domain/ray_path.py](../src/domain/ray_path.py) と自然に接続できるかを整理するものです。

結論を先に書くと、方針は batch-first です。
ただし、既存の 1 点問い合わせ API は互換維持のために残し、反復計算の内側だけを ndarray 中心へ切り替えるのが最も安全です。

## 現状の整理

- RayPath 側はすでに ndarray を中心に扱っています。
  [src/domain/ray_path.py](../src/domain/ray_path.py) の ray_path は shape が (N, 3) の float64 配列です。
- EarthModel 側は 1 点単位の問い合わせが中心です。
  [src/domain/earth_model.py](../src/domain/earth_model.py) の velocity_at、gradient_at、layer_index_at はいずれも 1 点単位です。
- そのため、将来 [src/domain/ray_tracing_factory.py](../src/domain/ray_tracing_factory.py) の反復計算が実装されると、ray_path.ray_path を持っていても 1 点ずつ Python 呼び出しを回す形になりやすいです。

## 設計目標

1. 波線計算の内側では Python の list と Python float を極力使わない
2. Hot path では shape が明確な ndarray を直接受け渡す
3. scalar API は convenience wrapper としてのみ残す
4. EarthModel を「速度問い合わせの唯一の窓口」に保ったまま、内部を batch 計算に切り替えられるようにする
5. 既存テストを壊さず、scalar API と batch API の同値性で品質を担保する

## 推奨する型契約

| 名称 | 実体 | shape | 用途 |
| --- | --- | --- | --- |
| Point3 | float64 ndarray | (3,) | 1 点の座標 |
| Points3 | float64 ndarray | (N, 3) | 複数点の座標 |
| Point2 | float64 ndarray | (2,) | 1 点の水平座標 |
| Points2 | float64 ndarray | (N, 2) | 複数点の水平座標 |
| VelocityArray | float64 ndarray | (N,) | 複数点の速度 |
| GradientArray | float64 ndarray | (N, 3) | 複数点の勾配 |
| IndexArray | int64 ndarray | (N,) | 複数点の層番号 |

入力 shape をこの表に固定すると、RayPath の ray_path をそのまま EarthModel に渡せます。

## 推奨する public API 形

```python
from typing import Literal, TypeAlias

import numpy as np
from numpy.typing import NDArray

Phase: TypeAlias = Literal["P", "S"]
Point3: TypeAlias = NDArray[np.float64]      # shape (3,)
Points3: TypeAlias = NDArray[np.float64]     # shape (N, 3)
Point2: TypeAlias = NDArray[np.float64]      # shape (2,)
Points2: TypeAlias = NDArray[np.float64]     # shape (N, 2)
VelocityArray: TypeAlias = NDArray[np.float64]   # shape (N,)
GradientArray: TypeAlias = NDArray[np.float64]   # shape (N, 3)
IndexArray: TypeAlias = NDArray[np.int64]        # shape (N,)


class VelocityModel(ABC):
    @abstractmethod
    def velocities_at(self, points: Points3, phase: Phase) -> VelocityArray:
        ...

    @abstractmethod
    def gradients_at(self, points: Points3, phase: Phase) -> GradientArray:
        ...

    def velocity_at(self, point: Point3, phase: Phase) -> float:
        return float(self.velocities_at(point[np.newaxis, :], phase)[0])

    def gradient_at(self, point: Point3, phase: Phase) -> Point3:
        return self.gradients_at(point[np.newaxis, :], phase)[0]


class DiscontinuitySurface(ABC):
    @abstractmethod
    def depths_at(self, horizontal_points: Points2) -> NDArray[np.float64]:
        ...

    def depth_at(self, horizontal_point: Point2) -> float:
        return float(self.depths_at(horizontal_point[np.newaxis, :])[0])


class LayerVelocityAdjustments:
    def factors_for(self, layer_indices: IndexArray, phase: Phase) -> NDArray[np.float64]:
        ...

    def factor_for(self, layer_index: int, phase: Phase) -> float:
        return float(self.factors_for(np.asarray([layer_index], dtype=np.int64), phase)[0])


class EarthModel:
    def velocities_at(self, points: Points3, phase: Phase) -> VelocityArray:
        ...

    def gradients_at(self, points: Points3, phase: Phase) -> GradientArray:
        ...

    def layer_indices_at(self, points: Points3) -> IndexArray:
        ...

    def discontinuity_depths_for(self, name: str, horizontal_points: Points2) -> NDArray[np.float64]:
        ...

    def velocities_across_discontinuity(
        self,
        name: str,
        horizontal_points: Points2,
        phase: Phase,
        epsilon: float = 1.0e-3,
    ) -> tuple[VelocityArray, VelocityArray]:
        ...

    def velocity_at(self, point: Point3, phase: Phase) -> float:
        return float(self.velocities_at(point[np.newaxis, :], phase)[0])

    def gradient_at(self, point: Point3, phase: Phase) -> Point3:
        return self.gradients_at(point[np.newaxis, :], phase)[0]
```

## この API 形が良い理由

### 1. batch-first だが scalar 互換を壊さない

利用者が 1 点だけ問い合わせたいケースは引き続きあります。
そのため scalar API を消すのではなく、batch API の薄い wrapper に下げるのが安全です。

### 2. Hot path の責務が明確になる

- Hot path で使うのは velocities_at、gradients_at、layer_indices_at
- convenience 用に残すのは velocity_at、gradient_at、layer_index_at

この切り分けを明示すると、遅い経路と速い経路が設計として分離されます。

### 3. RayPath と形が噛み合う

RayPath の ray_path は (N, 3) です。
EarthModel 側も (N, 3) を受けるようにすれば、余計な変換なしで次のように書けます。

```python
points = ray_path.ray_path
velocities = earth_model.velocities_at(points, ray_path.phase)
gradients = earth_model.gradients_at(points, ray_path.phase)
layers = earth_model.layer_indices_at(points)
```

## 追加で必要になる内部 API

外から見える public API だけでなく、内部には次の helper が必要です。

```python
def _as_points3(points: np.ndarray) -> Points3: ...
def _as_points2(points: np.ndarray) -> Points2: ...
def _as_velocity_array(values: np.ndarray, n_points: int) -> VelocityArray: ...
def _as_gradient_array(values: np.ndarray, n_points: int) -> GradientArray: ...
```

特に重要なのは、_as_scalar の利用範囲を scalar wrapper に限定することです。
補間器の戻り値を都度 Python float に落とす処理は、反復計算の中心には置かない方がよいです。

## クラス別の再設計ポイント

### VelocityModel

- 現状は 1 点 API が主です
- 新 API では複数点 API を abstract method に上げるべきです
- LayeredVelocityModel は np.interp で深さベクトルを一括処理できます
- GridVelocityModel は RegularGridInterpolator に (N, 3) を渡して一括処理できます

### DiscontinuitySurface

- 現状は depth_at が 1 点 API です
- 新 API では depths_at(points2) を主 API にします
- FixedDepthDiscontinuity は np.full で簡単に実装できます
- GriddedDiscontinuity は RegularGridInterpolator に (N, 2) を渡せます

### LayerVelocityAdjustments

- 現状は factor_for が 1 点 API です
- 新 API では factors_for(layer_indices, phase) が主になります
- 実装は dict lookup でも動きますが、将来的には layer x phase の配列へ前計算した方が一括参照しやすいです

### EarthModel

- 現状は単点問い合わせの統合窓口です
- 新 API では points 配列全体に対する問い合わせ窓口へ拡張します
- 不連続面、層補正、速度モデルを「すべて同じ N 個の点」に対して揃えて計算する責務を持たせます

## あえて避けた方がよい API 形

### evaluate(points, phase, with_gradient=True, with_layers=True) のような万能 API

一見便利ですが、戻り値が複雑になりやすく、実装とテストの責務も混ざります。
速度、勾配、層番号は別メソッドのままにした方が保守しやすいです。

### dict[str, float] や dict[str, ndarray] を Hot path の主 API にすること

境界名を辞書キーにする API は人間には分かりやすいですが、波線反復の中心では不要な辞書処理が増えます。
Hot path では 1 境界ずつ問い合わせる API を主にし、集約辞書は補助 API にとどめるのがよいです。

## 移行手順

1. まず batch 用の shape helper を追加する
2. VelocityModel に velocities_at と gradients_at を追加する
3. DiscontinuitySurface に depths_at を追加する
4. LayerVelocityAdjustments に factors_for を追加する
5. EarthModel に batch API を追加する
6. 既存の scalar API は batch API の wrapper に置き換える
7. RayTracingFactory 実装では ray_path.ray_path をまとめて EarthModel に渡す
8. scalar と batch の同値性テストを追加する

## 品質保証の考え方

最も重要なのは、旧 API と新 API の数値結果が一致することです。
そのため、次のようなテストが必要です。

- 1 点ずつ velocity_at を呼んだ結果と velocities_at の結果が一致する
- 1 点ずつ gradient_at を呼んだ結果と gradients_at の結果が一致する
- 1 点ずつ layer_index_at を呼んだ結果と layer_indices_at の結果が一致する
- 不連続面あり、層補正あり、1D モデル、3D モデルの全てで同値性を確認する

## 最終的な推奨

EarthModel の新 API は、既存の単点問い合わせ API を保ったまま、内部中心を batch API に移す設計が最も安全です。
この設計なら、実装の責務は明確なまま、RayPath の ndarray 表現をそのまま計算に流し込めます。
