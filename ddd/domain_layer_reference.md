# Domain Layer Reference

## この文書の目的

この文書は、ドメイン層をこれから実装・拡張する際に、どのクラスと関数に何を持たせるべきかを単一震源・単一観測点の最小ケースで把握するための参照資料です。

動かせる最小例は [single_source_single_receiver.py](../src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py) に置いてあります。

実行コマンドは次の通りです。

```bash
uv run python -m seismic_tomography.experiments.domain_layer.single_source_single_receiver
```

## 最小ケースで最初に確認する実装順

| 手順 | 名称 | 責務 | 具体例 |
| --- | --- | --- | --- |
| 1 | EarthModel.from_depth_profile | 簡易速度構造と不連続面を組み立てる | 深さ 0, 35, 80 km に対し P 波速度 6.0, 6.4, 7.2 を置く |
| 2 | Source / Receiver / Picking | 入力データを domain object にする | source-001, receiver-001, observed travel_time=12.0 |
| 3 | RayPath.from_endpoints | receiver -> source の初期経路を作る | まず 2 点だけの経路を作る |
| 4 | EarthModel.discontinuity_depth | 不連続面の位置を問い合わせる | moho の深さ 35.0 を取る |
| 5 | RayPath.update_path | 不連続面交点を含む経路へ更新する | receiver, moho, source の 3 点へ更新する |
| 6 | RayPath.update_discontinuity_cross_index | 交点が path のどの点かを記録する | 交点 index を [1] にする |
| 7 | EarthModel.velocity_at | 各区間の速度を問い合わせる | 中点深さ 17.5, 57.5 で速度を取る |
| 8 | RayPath.travel_time | 理論走時を格納する | 区間長 / 速度 の総和を入れる |

## まず押さえるべき責務分担

| 名称 | 責務 | この最小ケースでの具体例 |
| --- | --- | --- |
| EarthModel | 速度、不連続面、層補正の問い合わせ窓口 | moho 深さ、深さ 57.5 km の P 波速度、layer index を返す |
| RayPath | 波線の幾何情報を保持する | receiver, moho, source の 3 点と交点 index を保持する |
| Source / Receiver / Picking | 観測系の入力データを保持する | 震源位置、観測点位置、観測走時を持つ |
| RayTracingFactory | 上記 object を使って RayPath を更新するアルゴリズム本体 | 交点追加、Snell 更新、pseudo-bending 更新を担う |

## src/seismic_tomography/domain/models.py

### クラスと型

| 種別 | 名称 | 責務 | 具体例 |
| --- | --- | --- | --- |
| 型エイリアス | Point3 | 3 次元座標を表す | [30.0, 140.0, 80.0] |
| クラス | Source | 震源 ID と位置を保持する | Source(identifier="source-001", location=[30, 140, 80]) |
| クラス | Receiver | 観測点 ID と位置を保持する | Receiver(identifier="receiver-001", location=[30, 140, 0]) |
| クラス | Picking | 観測された走時と位相を保持する | Picking(source_id="source-001", receiver_id="receiver-001", travel_time=12.0, phase="P") |
| クラス | TracedRay | source_id と receiver_id を RayPath に結びつける | TracedRay(source_id="source-001", receiver_id="receiver-001", ray_path=ray_path) |

### 関数・プロパティ

| 名称 | 責務 | 入力 | 出力 | 具体例 |
| --- | --- | --- | --- | --- |
| _as_point3 | 3 要素座標へ正規化する | list, tuple, ndarray の 3 要素 | shape (3,) の float64 ndarray | [30, 140, 80] -> array([30., 140., 80.]) |
| Source.__post_init__ | Source.location を正規化する | self.location | 正規化済み location | list でも ndarray へ揃う |
| Receiver.__post_init__ | Receiver.location を正規化する | self.location | 正規化済み location | list でも ndarray へ揃う |
| TracedRay.phase | RayPath から波種を参照する | なし | "P" または "S" | traced_ray.phase -> "P" |

### 主要変数・属性

| 所属 | 名称 | 責務 | 具体例 |
| --- | --- | --- | --- |
| Source | identifier | 震源 ID | source-001 |
| Source | location | 震源座標 | [30.0, 140.0, 80.0] |
| Receiver | identifier | 観測点 ID | receiver-001 |
| Receiver | location | 観測点座標 | [30.0, 140.0, 0.0] |
| Picking | source_id | どの震源の pick かを指す | source-001 |
| Picking | receiver_id | どの観測点の pick かを指す | receiver-001 |
| Picking | travel_time | 観測走時 | 12.0 |
| Picking | phase | 観測位相 | P |
| TracedRay | source_id | RayPath と震源を紐付ける | source-001 |
| TracedRay | receiver_id | RayPath と観測点を紐付ける | receiver-001 |
| TracedRay | ray_path | 計算済み経路を持つ | receiver, moho, source を含む RayPath |

## src/seismic_tomography/domain/earth_model/earth_model.py

### クラスと型

| 種別 | 名称 | 責務 | 具体例 |
| --- | --- | --- | --- |
| 型エイリアス | Point3 | 3 次元問い合わせ点 | [30.0, 140.0, 57.5] |
| 型エイリアス | Point2 | 水平 2 成分 | [30.0, 140.0] |
| 抽象クラス | VelocityModel | 速度と勾配の問い合わせ契約 | velocity_at, gradient_at を持つ |
| クラス | LayeredVelocityModel | 深さ 1 次元モデルを扱う | depth profile で速度補間する |
| クラス | GridVelocityModel | 3 次元格子モデルを扱う | 緯度・経度・深さで速度補間する |
| 抽象クラス | DiscontinuitySurface | 不連続面の深さ問い合わせ契約 | depth_at を持つ |
| クラス | FixedDepthDiscontinuity | 固定深さの境界を表す | moho=35.0 km |
| クラス | GriddedDiscontinuity | 水平位置で深さが変わる境界を表す | moho が位置依存で 30-60 km |
| 値オブジェクト | LayerVelocityAdjustments | 層ごとの速度補正率を保持する | layer 1 の P 波を +5% |
| 集約窓口 | EarthModel | 速度場、不連続面、層補正を統合して問い合わせる | velocity_at, layer_index_at, discontinuity_depth |

### 関数群

| 名称 | 責務 | 入力 | 出力 | 具体例 |
| --- | --- | --- | --- | --- |
| _as_point3 | 3 次元座標の shape を検証する | [colatitude, longitude, depth] | float64 ndarray | [30, 140, 80] |
| _as_point2 | 水平 2 成分の shape を検証する | [colatitude, longitude] | float64 ndarray | [30, 140] |
| _as_axis | 軸配列の単調増加性を検証する | depths, colatitudes など | 1-D ndarray | [0, 35, 80] |
| _as_grid | 格子 shape を検証する | values, expected_shape | shape 済み ndarray | depths grid shape=(2,2) |
| _normalize_phase | 波種を P / S に正規化する | "p", "S" | "P" または "S" | "p" -> "P" |
| _as_scalar | ndarray scalar を float へ揃える | 0-D ndarray または float | float | array(6.4) -> 6.4 |

### VelocityModel 系の public API

| 名称 | 責務 | 入力 | 出力 | 具体例 |
| --- | --- | --- | --- | --- |
| VelocityModel.velocity_at | 任意点での速度を返す契約 | point, phase | float | 深さ 57.5 km の P 波速度 |
| VelocityModel.gradient_at | 任意点での速度勾配を返す契約 | point, phase | Point3 | [0, 0, dV/dz] |
| LayeredVelocityModel.velocity_at | 深さ 1 次元補間を行う | point, phase | float | 57.5 km で 6.8 |
| LayeredVelocityModel.gradient_at | 深さ方向勾配を返す | point, phase | Point3 | [0, 0, 0.0178...] |
| GridVelocityModel.velocity_at | 3 次元補間を行う | point, phase | float | [15, 105, 50] で 7.6 |
| GridVelocityModel.gradient_at | 3 軸勾配を返す | point, phase | Point3 | [0.1, 0.01, 0.001] |

### DiscontinuitySurface 系の public API

| 名称 | 責務 | 入力 | 出力 | 具体例 |
| --- | --- | --- | --- | --- |
| DiscontinuitySurface.depth_at | 水平位置で境界深さを返す契約 | horizontal_point | float | [30, 140] -> 35.0 |
| DiscontinuitySurface.representative_depth | 境界の代表深さを返す契約 | なし | float | 並び順決定に使う |
| FixedDepthDiscontinuity.depth_at | どこでも同じ深さを返す | horizontal_point | float | 常に 35.0 |
| GriddedDiscontinuity.depth_at | 2 次元補間で境界深さを返す | horizontal_point | float | [15, 105] -> 45.0 |

### LayerVelocityAdjustments の public API

| 名称 | 責務 | 入力 | 出力 | 具体例 |
| --- | --- | --- | --- | --- |
| LayerVelocityAdjustments.__post_init__ | 層補正率を正規化し上限検証する | perturbations_by_layer | 正規化済み内部辞書 | {1: {"P": 0.05}} |
| LayerVelocityAdjustments.factor_for | 層ごとの速度倍率を返す | layer_index, phase | float | layer 1, P -> 1.05 |

### EarthModel の public API

| 名称 | 責務 | 入力 | 出力 | 具体例 |
| --- | --- | --- | --- | --- |
| EarthModel.from_depth_profile | 深さ 1 次元モデルを組み立てる | depths, p_velocities, s_velocities, discontinuities, layer_adjustments | EarthModel | 単純な moho 付きモデルを返す |
| EarthModel.from_velocity_grid | 3 次元速度格子モデルを組み立てる | 軸配列と 3-D 速度配列 | EarthModel | テスト用 2x2x2 グリッド |
| EarthModel.velocity_at | 補正込み速度を返す | point, phase | float | 深さ 57.5 km, P -> 7.14 |
| EarthModel.gradient_at | 補正込み勾配を返す | point, phase | Point3 | [0, 0, 勾配] |
| EarthModel.layer_index_at | 点がどの層にいるか返す | point | int | moho より下なら 1 |
| EarthModel.discontinuity_depth | 名前付き境界の深さを返す | name, point | float | moho, [30,140] -> 35.0 |
| EarthModel.discontinuity_depths_at | 全境界の深さを辞書で返す | point | dict[str, float] | {"moho": 35.0} |
| EarthModel.velocity_across_discontinuity | 境界直上・直下の速度を返す | name, point, phase | tuple[float, float] | (6.4 付近, 6.72 付近) |
| EarthModel.velocity_above_discontinuity | 境界直上速度だけを返す | name, point, phase | float | moho 上側速度 |
| EarthModel.velocity_below_discontinuity | 境界直下速度だけを返す | name, point, phase | float | moho 下側速度 |

### 主要変数・属性

| 所属 | 名称 | 責務 | 具体例 |
| --- | --- | --- | --- |
| LayeredVelocityModel | depths | 深さ軸 | [0.0, 35.0, 80.0] |
| LayeredVelocityModel | p_velocities | P 波速度プロファイル | [6.0, 6.4, 7.2] |
| LayeredVelocityModel | s_velocities | S 波速度プロファイル | [3.4, 3.7, 4.2] |
| FixedDepthDiscontinuity | name | 境界名 | moho |
| FixedDepthDiscontinuity | depth | 固定深さ | 35.0 |
| GriddedDiscontinuity | depths | 2 次元深さ格子 | [[30, 40], [50, 60]] |
| LayerVelocityAdjustments | perturbations_by_layer | 層ごとの補正定義 | {1: {"P": 0.05}} |
| EarthModel | velocity_model | 速度問い合わせの実体 | LayeredVelocityModel |
| EarthModel | discontinuities | 境界一覧 | (FixedDepthDiscontinuity("moho", 35.0),) |
| EarthModel | layer_adjustments | 層補正一覧 | layer 1 の P 波を +5% |

## src/seismic_tomography/domain/ray_tracing/ray_path.py

### クラスと型

| 種別 | 名称 | 責務 | 具体例 |
| --- | --- | --- | --- |
| 型エイリアス | IndexArray | 不連続面交点 index をまとめて持つ | [1] |
| クラス | RayPath | 波線の点列、端点、不連続面交点、理論走時を保持する | receiver, moho, source の 3 点を持つ |

### 関数・メソッド

| 名称 | 責務 | 入力 | 出力 | 具体例 |
| --- | --- | --- | --- | --- |
| _as_point3 | 端点座標を正規化する | source, receiver | shape (3,) ndarray | [30, 140, 80] |
| _as_path3 | 経路点列を正規化する | shape (N, 3) の入力 | shape (N, 3) ndarray | [[30,140,0],[30,140,35],[30,140,80]] |
| _as_indices | 交点 index 群を正規化する | list[int] または None | int64 ndarray または None | [1] |
| RayPath.from_endpoints | receiver -> source の 2 点経路を作る | source, receiver, phase | RayPath | 初期 path を 2 点で作る |
| RayPath.update_path | 経路点列を更新する | ray_path | None | 交点を追加した 3 点 path へ更新 |
| RayPath.update_discontinuity_cross_index | 交点 index を更新する | discontinuity_cross_index | None | [1] を保存 |
| RayPath.coordinate_labels | 各軸の意味を返す | なし | tuple[str, str, str] | ("colatitude", "longitude", "depth") |
| RayPath.point_at | 指定 index の点を返す | index | Point3 | point_at(1) -> moho 交点 |
| RayPath.colatitude_at | 余緯度を返す | index | float | 30.0 |
| RayPath.longitude_at | 経度を返す | index | float | 140.0 |
| RayPath.depth_at | 深さを返す | index | float | 35.0 |

### 主要変数・属性

| 所属 | 名称 | 責務 | 具体例 |
| --- | --- | --- | --- |
| RayPath | COLATITUDE_INDEX | 座標配列の余緯度 index | 0 |
| RayPath | LONGITUDE_INDEX | 座標配列の経度 index | 1 |
| RayPath | DEPTH_INDEX | 座標配列の深さ index | 2 |
| RayPath | phase | 波種 | P |
| RayPath | receiver | 経路の始点 | [30.0, 140.0, 0.0] |
| RayPath | source | 経路の終点 | [30.0, 140.0, 80.0] |
| RayPath | discontinuity_cross_index | 不連続面交点の配列位置 | [1] |
| RayPath | ray_path | 実際の点列 | [[30,140,0],[30,140,35],[30,140,80]] |
| RayPath | travel_time | 理論走時 | 11.949 付近 |
| RayPath.N | 経路点数 | 3 点 path なら 3 | 3 |
| RayPath.M | 不連続面交点数 | moho 1 枚なら 1 | 1 |
| RayPath.first_point | 最初の点 | receiver を返す | [30,140,0] |
| RayPath.last_point | 最後の点 | source を返す | [30,140,80] |

## src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py

### クラス

| 名称 | 責務 | 具体例 |
| --- | --- | --- |
| RayTracingFactory | 波線計算アルゴリズムの抽象基底 | earth_model と max_iterations を持ち create_ray を要求する |
| PseudoBendingAndSnellRayTracingFactory | Snell の法則と pseudo-bending を使う具体アルゴリズムの置き場 | create_ray の中で初期経路作成と反復更新を行う |

### 関数・メソッド

| 名称 | 責務 | 入力 | 出力 | 具体例 |
| --- | --- | --- | --- | --- |
| RayTracingFactory.__init__ | 共通状態を保持する | earth_model, max_iterations | インスタンス初期化 | EarthModel と 10 回反復上限を渡す |
| RayTracingFactory.create_ray | 波線生成の抽象契約 | start_point, end_point | RayPath | 具象クラスで実装する |
| RayTracingFactory._check_convergence | 収束判定を返す | なし | bool | self.convergence を返す |
| PseudoBendingAndSnellRayTracingFactory.create_ray | 初期 path 作成、境界交点追加、反復計算を行う | start_point, end_point | RayPath | 2 点 path -> 境界点追加 -> 反復 |
| PseudoBendingAndSnellRayTracingFactory._add_discontinuities_cross_point | 現在の path に境界交点を挿入する | ray_path | None | moho 交点を path[1] に入れる |
| PseudoBendingAndSnellRayTracingFactory._snell_law | 不連続面上の点を Snell 条件へ近づける | ray_path | None | 交点近傍の入射角・屈折角を調整 |
| PseudoBendingAndSnellRayTracingFactory._pseudo_bending | 境界以外の内部点を速度勾配で更新する | ray_path | None | 中間点を勾配方向へ少しずつ動かす |

### 主要変数・属性

| 所属 | 名称 | 責務 | 具体例 |
| --- | --- | --- | --- |
| RayTracingFactory | earth_model | 速度問い合わせ先 | EarthModel |
| RayTracingFactory | convergence | 収束済みかを持つ | False -> True |
| RayTracingFactory | max_iterations | 反復上限 | 10 |

## 単一震源・単一観測点で必要になる実装イメージ

### 1. まず必要な最小実装

| 対象 | 名称 | 何を実装するか |
| --- | --- | --- |
| RayTracingFactory | _add_discontinuities_cross_point | source と receiver を結ぶ線分が境界を横切るなら交点を差し込む |
| RayTracingFactory | _snell_law | 交点上の点だけを更新し、境界上下の速度差を扱う |
| RayTracingFactory | _pseudo_bending | 境界でない内部点を速度勾配に応じて更新する |
| RayTracingFactory | create_ray | 反復終了後に RayPath.travel_time を埋める |

### 2. 最小ケースの擬似コード

```python
earth_model = EarthModel.from_depth_profile(...)
source = Source(...)
receiver = Receiver(...)
picking = Picking(..., phase="P")

ray_path = RayPath.from_endpoints(source.location, receiver.location, phase=picking.phase)
add_discontinuity_cross_points(ray_path)

for _ in range(max_iterations):
    apply_snell_law(ray_path, earth_model)
    apply_pseudo_bending(ray_path, earth_model)
    if converged(ray_path):
        break

ray_path.travel_time = integrate_travel_time(ray_path, earth_model)
return TracedRay(source.identifier, receiver.identifier, ray_path)
```

### 3. この最小ケースで EarthModel に期待すること

| 名称 | 使い方 | 期待する値 |
| --- | --- | --- |
| velocity_at | path 中点ごとの速度問い合わせ | 走時積分に使える |
| gradient_at | path 内部点の更新方向の取得 | pseudo-bending に使える |
| discontinuity_depth | 境界位置の取得 | 交点の初期値作成に使える |
| velocity_across_discontinuity | 境界上下の速度差の取得 | Snell 更新に使える |
| layer_index_at | その点がどの層か判定 | 補正やログ出力に使える |

## 読み方のまとめ

このプロジェクトのドメイン層で最も重要なのは、EarthModel が「問い合わせ窓口」、RayPath が「状態保持」、RayTracingFactory が「更新アルゴリズム」という役割分担を崩さないことです。

単一震源・単一観測点の最小ケースでは、まず 3 点 path と 1 枚の不連続面でこの責務分担を確認し、その後に点数と境界数を増やしていくのが安全です。
