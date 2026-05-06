# Domain Layer Reference

## 1. この文書の目的

この文書は、現在のドメイン層に存在する主要クラスと、その最小利用例をまとめた参照資料です。
実装そのものの責務とファイル配置を確認するときに使います。

最小実験コードは [src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py](../src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py) にあります。

```bash
uv run python -m seismic_tomography.experiments.domain_layer.single_source_single_receiver
```

## 2. 現在のドメイン層の見取り図

| ファイル | 主な中身 | 役割 |
| --- | --- | --- |
| src/seismic_tomography/domain/models.py | Source, Receiver, Picking, TracedRay | 観測系の基本 DTO |
| src/seismic_tomography/domain/ray_path.py | RayPath | 波線の幾何情報と位相を保持 |
| src/seismic_tomography/domain/earth_model/earth_model.py | EarthModel, VelocityModel 群, Discontinuity 群 | 速度問い合わせと層境界処理 |
| src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py | RayTracingFactory, PseudoBendingAndSnellRayTracingFactory | 波線計算アルゴリズムの接続点 |

## 3. models.py

### 3.1 クラス一覧

| 名称 | 責務 | 現在の要点 |
| --- | --- | --- |
| Source | 震源 ID と位置を持つ | 位相は持たない |
| Receiver | 観測点 ID と位置を持つ | 3 次元座標を保持する |
| Picking | 観測走時と観測位相を持つ | `phase` は必須で P/S に正規化される |
| TracedRay | source_id, receiver_id, RayPath を束ねる | `phase` は `ray_path.phase` を返す |

### 3.2 現在の重要な仕様

- Source は `identifier` と `location` だけを持ちます
- Picking が `phase` を所有します
- Receiver と Source の `location` は `shape == (3,)` の float64 配列へ正規化されます
- Picking.phase は `P` または `S` 以外を受け付けません

### 3.3 最小例

```python
source = Source(identifier="source-001", location=[30.0, 140.0, 80.0])
receiver = Receiver(identifier="receiver-001", location=[30.0, 140.0, 0.0])
picking = Picking(
    source_id="source-001",
    receiver_id="receiver-001",
    travel_time=12.0,
    phase="P",
)
```

## 4. ray_path.py

### 4.1 RayPath の責務

RayPath は次の情報をまとめて持ちます。

- `phase`
- `receiver`
- `source`
- `discontinuity_cross_index`
- `ray_path`
- `travel_time`

### 4.2 現在の契約

- `ray_path` の先頭点は receiver です
- `ray_path` の末尾点は source です
- 座標の並びは `(colatitude, longitude, depth)` です
- `phase` は必須で、`P` / `S` に正規化されます
- `discontinuity_cross_index` は `None` も受け取れます

### 4.3 主なメソッド

| 名称 | 入力 | 出力 | 役割 |
| --- | --- | --- | --- |
| `from_endpoints(source, receiver, phase)` | 端点 2 つ, 位相 | RayPath | 2 点の初期経路を作る |
| `update_path(ray_path)` | `(N, 3)` 点列 | None | 経路を差し替える |
| `update_discontinuity_cross_index(indices)` | index 配列または None | None | 交点 index を更新する |
| `coordinate_labels()` | なし | tuple[str, str, str] | 軸ラベルを返す |
| `point_at(index)` | index | Point3 | 指定点を返す |
| `colatitude_at(index)` | index | float | 余緯度を返す |
| `longitude_at(index)` | index | float | 経度を返す |
| `depth_at(index)` | index | float | 深さを返す |
| `cal_travel_time(earth_model)` | EarthModel | float | 走時計算用の補助メソッド |

### 4.4 注意点

`cal_travel_time` は RayPath 側に存在しますが、TomographyService や RayTracingFactory の通常経路ではまだ使われていません。
現行サービス層の中心は「RayPath を生成すること」であり、走時計算の接続は今後の数値実装側に残っています。

## 5. ray_tracing_factory.py

### 5.1 クラス一覧

| 名称 | 責務 | 現状 |
| --- | --- | --- |
| RayTracingFactory | 波線計算アルゴリズムの抽象基底 | `create_ray(start_point, end_point, phase)` を定義する |
| PseudoBendingAndSnellRayTracingFactory | 擬似曲げ法 + Snell の法則の置き場 | 経路初期化までは実装済み、数値本体は未実装 |

### 5.2 現在のメソッド

| 名称 | 役割 | 現状 |
| --- | --- | --- |
| `create_ray(start_point, end_point, phase)` | RayPath を返す | `RayPath.from_endpoints(...)` で初期 path を作る |
| `_add_discontinuities_cross_point(ray_path)` | 境界交点を挿入する | `pass` |
| `_snell_law(ray_path)` | 不連続面上の点を更新する | `pass` |
| `_pseudo_bending(ray_path)` | 内部点を更新する | `pass` |
| `_check_convergence()` | 収束判定を返す | `self.convergence` を返す |

### 5.3 サービス層からの使われ方

[src/seismic_tomography/services/ray_tracing_service.py](../src/seismic_tomography/services/ray_tracing_service.py) は、位相を解決したうえで `create_ray(source, receiver, phase)` を呼びます。
そのため RayTracingFactory 自体は「入力が正しい位相へ正規化済みである」という前提で動きます。

## 6. 最小ケースの流れ

単一震源・単一観測点の最小ケースでは、現在のドメイン層は次の順序で使われます。

1. EarthModel を `from_depth_profile(...)` で構築する
2. Source, Receiver, Picking を作る
3. Picking.phase を使って `RayPath.from_endpoints(...)` を呼ぶ
4. EarthModel から不連続面深さを問い合わせる
5. RayPath を 2 点から 3 点以上へ更新する
6. EarthModel から速度や層番号を問い合わせる

## 7. 実験コードとの対応

実験コード [src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py](../src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py) では、次の対応関係になっています。

| 実験コードの関数 | 見ている対象 |
| --- | --- |
| `build_demo_earth_model()` | EarthModel の構築 API |
| `build_demo_observation()` | Source / Receiver / Picking の基本形 |
| `build_demo_ray_path()` | Picking.phase を使った RayPath 初期化 |
| `approximate_travel_time()` | EarthModel の `velocity_at` を使った簡易走時計算 |
| `summarize_segments()` | RayPath の点列と EarthModel の問い合わせの対応 |

## 8. 読み手が押さえるべき点

- Source は位相を持たず、Picking が位相を持ちます
- RayPath は [src/seismic_tomography/domain/ray_path.py](../src/seismic_tomography/domain/ray_path.py) にあります
- EarthModel は問い合わせ窓口、RayPath は状態保持、RayTracingFactory は更新アルゴリズムの接続点です
- RayTracingFactory の数値本体は未実装なので、現時点では責務分担の骨格を読むのが主目的です
