# EarthModel API Design

## 1. この文書の位置づけ

現在の [src/seismic_tomography/domain/earth_model](../src/seismic_tomography/domain/earth_model) package の実装を説明する資料です。
将来の再設計案ではなく、いまコードとして存在している型、公開 API、制約を整理しています。

## 2. EarthModel を構成する要素

現行実装では EarthModel は 1 つの巨大な速度表ではなく、次の要素を合成する窓口です。

| 要素 | 実装 | 役割 |
| --- | --- | --- |
| 共通型・入力正規化 | _shared.py | Point 型、配列 shape 検証、phase 正規化を提供する |
| 速度モデル | velocity_models.py の VelocityModel / LayeredVelocityModel / PiecewiseConstantLayeredVelocityModel / GridVelocityModel | 点群ごとの速度値と速度勾配を返す |
| 不連続面 | discontinuities.py の DiscontinuitySurface / FixedDepthDiscontinuity / GriddedDiscontinuity | 層境界の深さを返す |
| 層補正 | layer_adjustments.py の LayerVelocityAdjustments | 層ごとの P 波・S 波の速度倍率を返す |
| 統合窓口 | earth_model.py の EarthModel | 上記 3 要素を組み合わせて最終速度を返す |

### 構成イメージ

```mermaid
classDiagram
    class VelocityModel {
        +velocity_at(point, phase) float
        +gradient_at(point, phase) Point3
        +velocities_at(points, phase) NDArray
        +gradients_at(points, phase) NDArray
    }
    class LayeredVelocityModel
    class PiecewiseConstantLayeredVelocityModel
    class GridVelocityModel
    class DiscontinuitySurface {
        +depth_at(horizontal_point) float
        +depths_at(horizontal_points) NDArray
        +representative_depth() float
    }
    class FixedDepthDiscontinuity
    class GriddedDiscontinuity
    class LayerVelocityAdjustments {
        +factor_for(layer_index, phase) float
        +factors_for(layer_indices, phase) NDArray
    }
    class EarthModel {
        +from_depth_profile(...)
        +from_velocity_grid(...)
        +velocity_at(point_or_points, phase)
        +velocities_at(points, phase)
        +gradient_at(point_or_points, phase)
        +gradients_at(points, phase)
        +layer_index_at(point_or_points)
        +layer_indices_at(points)
        +discontinuity_depth(name, point) float
    }

    VelocityModel <|-- LayeredVelocityModel
    VelocityModel <|-- PiecewiseConstantLayeredVelocityModel
    VelocityModel <|-- GridVelocityModel
    DiscontinuitySurface <|-- FixedDepthDiscontinuity
    DiscontinuitySurface <|-- GriddedDiscontinuity
    EarthModel --> VelocityModel
    EarthModel --> DiscontinuitySurface
    EarthModel --> LayerVelocityAdjustments
```

## 3. 現行の構築 API

### 3.1 深さ 1 次元モデル

`EarthModel.from_depth_profile(...)` は、深さ方向だけが変化する LayeredVelocityModel を内部に持つ EarthModel を返します。

入力:

- `depths`
- `p_velocities`
- `s_velocities`
- `discontinuities`
- `layer_adjustments`

この経路は [src/seismic_tomography/infra/csv_ports.py](../src/seismic_tomography/infra/csv_ports.py) の `CSVEarthModelPort` から実際に使われています。
つまり、アプリケーション全体の通常経路では現在この 1 次元モデルが使われます。

### 3.2 3 次元速度グリッドモデル

`EarthModel.from_velocity_grid(...)` は、LayeredVelocityModel の代わりに GridVelocityModel を内部へ組み込みます。

入力:

- `colatitudes`
- `longitudes`
- `depths`
- `p_velocities`
- `s_velocities`
- `discontinuities`
- `layer_adjustments`

この API 自体は実装済みですが、CSV adapter はまだこの構築経路を使っていません。
現状では主にドメインテストや将来の拡張点として存在しています。

## 4. 速度モデルの現在の仕様

### 4.1 LayeredVelocityModel

責務:

- 深さ 1 次元の速度プロファイルを保持する
- 指定深さで P 波または S 波の速度を補間する
- 深さ方向勾配を返す

仕様:

- 水平方向は一様です
- `velocity_at` / `gradient_at` は基底クラスの point-wise wrapper で、内部では `velocities_at` / `gradients_at` を使います
- `gradient_at` は `[0.0, 0.0, dV/ddepth]` の形を返します

### 4.2 PiecewiseConstantLayeredVelocityModel

責務:

- 層ごとに一定速度を持つ 1 次元モデルを表す
- 深さから属する layer を決め、その layer の速度を返す

仕様:

- `depth_tops` / `depth_bottoms` は連続した layer 列である必要があります
- 勾配は常にゼロベクトルです
- `EarthModel.from_depth_profile(...)` からは作りませんが、domain test や明示 layer モデルで直接使えます

### 4.3 GridVelocityModel

責務:

- 3 次元グリッド上の P 波・S 波速度を保持する
- 任意の 3 次元点で速度と勾配を補間する

仕様:

- `RegularGridInterpolator` を使います
- グリッド外の問い合わせは `ValueError` になります
- 勾配は各軸方向の微分グリッドを作って補間します

## 5. 不連続面の現在の仕様

### 5.1 FixedDepthDiscontinuity

固定深さの境界です。
どの水平位置でも同じ深さを返します。

### 5.2 GriddedDiscontinuity

水平位置によって深さが変化する境界です。
`RegularGridInterpolator` を使って 2 次元補間します。

### 5.3 EarthModel 側での扱い

EarthModel は `representative_depth()` に基づいて不連続面を浅い順にソートします。
そのため `layer_index_at(point)` は「その点より浅い位置にある不連続面の枚数」を返します。

## 6. LayerVelocityAdjustments の現在の仕様

LayerVelocityAdjustments は層ごとの速度倍率を定義する値オブジェクトです。

振る舞い:

- `factor_for(layer_index, phase)` は `1.0 + perturbation` を返します
- `factors_for(layer_indices, phase)` は layer index 配列へ一括で倍率を返します
- 補正率の絶対値は `max_fraction=0.10` が上限です
- 1 つの float を渡すと P/S 両方へ同じ補正をかけます
- `{"P": 0.05}` のような辞書を渡すと位相ごとに分けられます

## 7. EarthModel の公開 API

### 7.1 主要問い合わせメソッド

| メソッド | 入力 | 出力 | 役割 |
| --- | --- | --- | --- |
| `velocity_at(point, phase)` | 1 点または点群, 位相 | float または NDArray | 単一点は scalar、点群は内部で `velocities_at(...)` へ委譲する |
| `velocities_at(points, phase)` | 点群, 位相 | NDArray | 複数点の最終速度をまとめて返す |
| `gradient_at(point, phase)` | 1 点または点群, 位相 | Point3 または NDArray | 単一点は 3 要素ベクトル、点群は内部で `gradients_at(...)` へ委譲する |
| `gradients_at(points, phase)` | 点群, 位相 | NDArray | 複数点の最終速度勾配をまとめて返す |
| `layer_index_at(point)` | 1 点または点群 | int または NDArray | 単一点は整数、点群は内部で `layer_indices_at(...)` へ委譲する |
| `layer_indices_at(points)` | 点群 | NDArray | 各点が属する層番号をまとめて返す |
| `discontinuity_depth(name, point)` | 境界名, 2D/3D 点 | float | 指定境界の深さを返す |
| `discontinuity_depths_at(point)` | 2D/3D 点 | dict[str, float] | 全境界の深さを返す |
| `velocity_across_discontinuity(name, point, phase)` | 境界名, 2D/3D 点, 位相 | tuple[float, float] | 境界直上・直下の速度を返す |
| `velocity_above_discontinuity(...)` | 同上 | float | 直上速度だけ返す |
| `velocity_below_discontinuity(...)` | 同上 | float | 直下速度だけ返す |

### 7.2 現在の重要な振る舞い

#### point-wise と batch の関係

- `velocity_at` / `gradient_at` / `layer_index_at` は単一点入力にも点群入力にも対応します
- tracing 側の高速経路は `velocities_at` / `gradients_at` / `layer_indices_at` を使います
- point-wise wrapper も最終的には同じ内部ロジックへ流れるため、shape 以外の意味差はありません

#### 速度補正のかかる順序

1. まず内部の velocity_model が連続的な速度を返す
2. 次に `layer_index_at` で属する層を決める
3. 最後に `LayerVelocityAdjustments.factor_for(...)` または `factors_for(...)` を掛ける

この順序により、不連続面の上下で速度ジャンプを表現しつつ、層補正も別責務で扱えます。

#### 境界直上・直下の評価方法

`velocity_across_discontinuity` は `epsilon=1.0e-3` を使い、境界深さの少し上と少し下で速度を評価します。
つまり不連続面そのものを連続補間するのではなく、境界の上下を別々に問い合わせる設計です。

## 8. 現在の制約と前提

### 8.1 公開 API は point-wise と batch の両方を持つ

EarthModel の公開問い合わせ API は現在、単一点向け wrapper と batch API の両方を持ちます。
特に tracing 側では、速度・勾配・layer index の評価に batch API が使われます。

### 8.2 アプリケーションで使われる入力形式は深さ 1 次元 CSV

[src/seismic_tomography/infra/csv_ports.py](../src/seismic_tomography/infra/csv_ports.py) は `from_depth_profile(...)` と `FixedDepthDiscontinuity` だけを使います。
したがって通常の CLI 実行では、EarthModel は深さ 1 次元プロファイル + 固定深さ不連続面として構築されます。

### 8.3 層補正は実装済みだが CSV からはまだ供給されない

LayerVelocityAdjustments は EarthModel の機能として存在しますが、標準の CSV adapter では補正率を受け取っていません。
現状ではコード内から明示的に指定した場合だけ使われます。

## 9. 最小例

```python
from seismic_tomography.domain.earth_model.earth_model import (
    EarthModel,
    FixedDepthDiscontinuity,
    LayerVelocityAdjustments,
)

earth_model = EarthModel.from_depth_profile(
    depths=[0.0, 35.0, 80.0],
    p_velocities=[6.0, 6.4, 7.2],
    s_velocities=[3.4, 3.7, 4.2],
    discontinuities=[FixedDepthDiscontinuity(name="moho", depth=35.0)],
    layer_adjustments=LayerVelocityAdjustments({1: {"P": 0.05}}),
)

velocity = earth_model.velocity_at([30.0, 140.0, 57.5], "P")
velocities = earth_model.velocities_at(
    [
        [30.0, 140.0, 20.0],
        [30.0, 140.0, 57.5],
    ],
    "P",
)
gradient = earth_model.gradient_at([30.0, 140.0, 57.5], "P")
layer_index = earth_model.layer_index_at([30.0, 140.0, 57.5])
layer_indices = earth_model.layer_indices_at(
    [
        [30.0, 140.0, 20.0],
        [30.0, 140.0, 57.5],
    ]
)
moho_depth = earth_model.discontinuity_depth("moho", [30.0, 140.0])
```

## 10. 読み手が押さえるべき点

- EarthModel package は `earth_model.py` / `velocity_models.py` / `discontinuities.py` / `layer_adjustments.py` / `_shared.py` に責務分割されています
- EarthModel は速度モデル、不連続面、層補正を合成する窓口です
- 現行 API は point-wise と batch の両方を持ちます
- CLI 経路では 1 次元速度プロファイルが使われます
- 不連続面の上下差は `velocity_across_discontinuity` で明示的に扱います
- step2 の ray tracing は EarthModel の速度・勾配・layer index API を直接使って動いています
