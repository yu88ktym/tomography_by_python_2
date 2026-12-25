# Domain Layer Reference

## 1. この文書の目的

この文書は、現在のドメイン層に存在する主要クラスと、その最小利用例をまとめた参照資料です。
実装そのものの責務とファイル配置を確認するときに使います。

step2 の初期波線 family 生成を詳しく追いたい場合は [initial_ray_generation.md](initial_ray_generation.md)、
solver 本体の反復更新を詳しく追いたい場合は [pseudo_bending_and_snell_ray_tracing_factory.md](pseudo_bending_and_snell_ray_tracing_factory.md) を併読してください。

最小実験コードは [src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py](../src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py) にあります。

```bash
uv run python -m seismic_tomography.experiments.domain_layer.single_source_single_receiver
```

## 2. 現在のドメイン層の見取り図

| ファイル | 主な中身 | 役割 |
| --- | --- | --- |
| src/seismic_tomography/domain/models.py | Source, Receiver, Picking, TracedRay | 観測系の基本 DTO |
| src/seismic_tomography/domain/ray_path.py | RayPath | 波線の幾何情報、交点 index、走時を保持 |
| src/seismic_tomography/domain/earth_model/earth_model.py | EarthModel | 速度場・不連続面・層補正を束ねる公開窓口 |
| src/seismic_tomography/domain/earth_model/velocity_models.py | VelocityModel, LayeredVelocityModel, PiecewiseConstantLayeredVelocityModel, GridVelocityModel | 速度と勾配の基底計算 |
| src/seismic_tomography/domain/earth_model/discontinuities.py | DiscontinuitySurface, FixedDepthDiscontinuity, GriddedDiscontinuity | 不連続面の深さ問い合わせ |
| src/seismic_tomography/domain/earth_model/layer_adjustments.py | LayerVelocityAdjustments | 層ごとの速度倍率補正 |
| src/seismic_tomography/domain/ray_tracing/initial_ray_template_factory.py | InitialRayGenerationRule, InitialRayTemplate, InitialRayTemplateFactory | step2 の初期波線 family 生成 |
| src/seismic_tomography/domain/ray_tracing/initial_ray_family_builder.py | InitialRayCandidate, InitialRayFamilyBuilder | template を seed RayPath 候補へ変換 |
| src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py | RayTracingFactory, PseudoBendingAndSnellRayTracingFactory, PseudoBendingIterationDiagnostic | 波線計算アルゴリズム本体と反復診断 |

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
- step2 実験で使う `pP` は `Picking` ではなく service 層から `RayTracingService.trace_ray(..., phase="pP")` へ直接渡す位相名です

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

`cal_travel_time` は step2 以降の tracing で実際に使われています。
[src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py](../src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py) が各反復の理論走時評価と、最終 `RayPath.travel_time` の確定に呼び出します。
最小実験コード側では、観測走時との残差比較にも使われます。

## 5. ray_tracing_factory.py

### 5.1 クラス一覧

| 名称 | 責務 | 現状 |
| --- | --- | --- |
| RayTracingFactory | 波線計算アルゴリズムの抽象基底 | `create_ray(start_point, end_point, phase, observed_travel_time)` の契約を定義する |
| PseudoBendingAndSnellRayTracingFactory | 擬似曲げ法 + Snell の法則の本体 | `create_ray_from_seed(...)` と `iterate_ray_path(...)` まで実装済み |
| PseudoBendingIterationDiagnostic | 反復ごとの診断 DTO | 残差、update_scale、subdivision 数、理論走時などを保持する |

### 5.2 現在のメソッド

| 名称 | 役割 | 現状 |
| --- | --- | --- |
| `create_ray(start_point, end_point, phase, observed_travel_time)` | solver 既定の seed から RayPath を返す | headwave 形の 4 点 seed を組み、`create_ray_from_seed(...)` へ委譲する |
| `create_ray_from_seed(initial_ray_path, observed_travel_time=None)` | step2 の seed RayPath から tracing を開始する | 境界交点の挿入、反復、最終走時確定を行う |
| `iterate_ray_path(ray_path, observed_travel_time=None)` | 収束または停止条件到達まで反復する | Snell 更新、pseudo-bending、必要に応じた中点挿入、診断列の生成を行う |
| `_add_discontinuities_cross_point(ray_path)` | 境界交点を挿入する | セグメントと不連続面の交点を明示点にし、`discontinuity_cross_index` を更新する |
| `_snell_law(ray_path)` | 不連続面上の点を更新する | 境界点ごとに Snell 条件を満たす位置へ補正する |
| `_pseudo_bending(ray_path, iteration_index=0)` | 内部点を更新する | 速度勾配を使って内部点を動かし、topology 制約を適用する |
| `_check_convergence()` | 収束判定を返す | `self.convergence` を返す |

### 5.3 サービス層からの使われ方

[src/seismic_tomography/services/ray_tracing_service.py](../src/seismic_tomography/services/ray_tracing_service.py) は、位相を解決したうえで solver を呼びます。

- `observed_travel_time` がない通常経路では `create_ray(source, receiver, phase, observed_travel_time)` を呼びます
- `observed_travel_time` があり、solver が `PseudoBendingAndSnellRayTracingFactory` の場合は、step2 の候補 family を作って `create_ray_from_seed(...)` を複数回実行し、最良候補の `final_ray_path` を返します

そのため ray tracing factory 自体は「入力 phase は service 層で解決済み」「初期候補の生成は step2 domain/service が前段で担う」という前提で動きます。

solver の各 iteration で何が動くか、Snell 更新と pseudo-bending の役割分担がどうなっているかは、
[pseudo_bending_and_snell_ray_tracing_factory.md](pseudo_bending_and_snell_ray_tracing_factory.md) で詳しく説明しています。

## 6. initial_ray_template_factory.py / initial_ray_family_builder.py

### 6.1 クラス一覧

| 名称 | 責務 | 現在の要点 |
| --- | --- | --- |
| InitialRayGenerationRule | 候補生成ルールを表す値オブジェクト | `template_kind`、対象境界、surface reflection 有無などを保持する |
| InitialRayTemplate | anchor point 列を保持する template | `template_kind` と `anchor_points` を持つ |
| InitialRayTemplateFactory | source / receiver / rule 群から template 群を作る | direct / layer_dive / turning / headwave / surface reflected family を生成する |
| InitialRayCandidate | template を RayPath seed に変換した候補 | `name` と `seed_ray_path` を持つ |
| InitialRayFamilyBuilder | template 群を `InitialRayCandidate` 群へ変換する | `template.to_ray_path(phase)` を一括適用する |

### 6.2 現在の重要な仕様

- `template_kind` は `direct` / `layer_dive` / `turning` / `headwave` を受け取ります
- `layer_dive` は対象不連続面そのものを走るのではなく、その層の中央付近に turning point を置く seed を生成します
- `surface_reflection=True` を指定すると、地表反射点を挿入した `pP` 用 family を作れます
- 生成直後に `_insert_discontinuity_points(...)` を通し、seed の段階で不連続面交点を明示点として入れます
- 震源が境界近傍にある場合は `boundary_source_split_distance_km` を使い、`[source initialized above ...]` / `[source initialized below ...]` の 2 変種を生成します
- 旧名の `P via Conrad` のような rule 名は `P turning below Conrad` へ正規化されます

候補名、source split suffix、seed geometry の作り方は、
[initial_ray_generation.md](initial_ray_generation.md) で詳しく説明しています。

## 7. 最小ケースの流れ

step2 まで含めた単一震源・単一観測点の最小ケースでは、現在のドメイン層は次の順序で使われます。

1. EarthModel を `from_depth_profile(...)` で構築する
2. Source, Receiver, Picking を作る、または service 層から phase を直接渡す
3. `InitialRayGenerationRule` を用意し、`InitialRayTemplateFactory.create_templates(...)` で seed family を作る
4. `InitialRayFamilyBuilder.build_candidates(...)` で `InitialRayCandidate` 群へ変換する
5. `PseudoBendingAndSnellRayTracingFactory.create_ray_from_seed(...)` が各候補を反復更新する
6. `InitialRayCandidateSelectionService` が残差最小の候補を選ぶ
7. 反復中と終了時の走時計算で、EarthModel の速度・勾配・層番号 API が使われる

## 8. 実験コードとの対応

### 8.1 ドメイン層の最小実験

実験コード [src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py](../src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py) では、次の対応関係になっています。

| 実験コードの関数 | 見ている対象 |
| --- | --- |
| `build_demo_earth_model()` | EarthModel の構築 API |
| `build_demo_observation()` | Source / Receiver / Picking の基本形 |
| `build_demo_ray_path()` | Picking.phase を使った RayPath 初期化 |
| `approximate_travel_time()` | EarthModel の `velocity_at` を使った簡易走時計算 |
| `summarize_segments()` | RayPath の点列と EarthModel の問い合わせの対応 |

### 8.2 step2 の可視化実験

step2 の可視化実験では、次の対応関係になっています。

| 実験コード | 見ている対象 |
| --- | --- |
| [experiments/test_step2/template_preview/initial_ray_family_visualizer.py](../experiments/test_step2/template_preview/initial_ray_family_visualizer.py) | InitialRayTemplateFactory による family 生成と命名 |
| [experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py](../experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py) | candidate tracing、診断、stop reason、候補選択 |

## 9. 読み手が押さえるべき点

- Source は位相を持たず、Picking が位相を持ちます
- RayPath は [src/seismic_tomography/domain/ray_path.py](../src/seismic_tomography/domain/ray_path.py) にあります
- EarthModel は earth_model package に分割されており、point-wise と batch の両方の問い合わせ窓口を持ちます
- step2 で追加された domain の中心は `InitialRayTemplateFactory` と `InitialRayFamilyBuilder` です
- RayTracingFactory の数値本体は実装済みで、step2 の entrypoint は `create_ray_from_seed(...)` です
- 候補の採否判定そのものは domain ではなく application service の `InitialRayCandidateSelectionService` が担当します
