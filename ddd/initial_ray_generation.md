# 初期波線群生成ロジック解説

## 1. この文書の目的

この文書は、[src/seismic_tomography/domain/ray_tracing/initial_ray_template_factory.py](../src/seismic_tomography/domain/ray_tracing/initial_ray_template_factory.py) を中心に、step2 の「初期化波線群の生成ロジック」を詳しく説明する資料です。

step2 で本当に重要なのは、1 本の波線を上手に最適化することだけではありません。観測走時に対して複数の地震学的仮説を並べ、どの seed family が最終的に最も説明力を持つかを比較できることが重要です。

そのため current 実装では、初期波線生成を solver 本体から分離し、次の 4 段階に分けています。

1. `InitialRayGenerationRule` で候補 family の意味を定義する
2. `InitialRayTemplateFactory` で geometry の template を作る
3. `InitialRayFamilyBuilder` で `RayPath` seed へ変換する
4. `InitialRayCandidateSelectionService` で全候補を tracing して比較する

## 2. 関連コードの役割

| コード | 役割 |
| --- | --- |
| [src/seismic_tomography/domain/ray_tracing/initial_ray_template_factory.py](../src/seismic_tomography/domain/ray_tracing/initial_ray_template_factory.py) | 候補 family の geometry と canonical name を生成する |
| [src/seismic_tomography/domain/ray_tracing/initial_ray_family_builder.py](../src/seismic_tomography/domain/ray_tracing/initial_ray_family_builder.py) | template を seed `RayPath` へ変換する |
| [src/seismic_tomography/services/initial_ray_candidate_selection_service.py](../src/seismic_tomography/services/initial_ray_candidate_selection_service.py) | seed 候補を tracing し、残差最小候補を選ぶ |
| [src/seismic_tomography/services/ray_tracing_service.py](../src/seismic_tomography/services/ray_tracing_service.py) | step2 を起動する application service |
| [src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py](../src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py) | 各 seed を独立に収束させる solver |
| [tests/domain/ray_tracing/test_initial_ray_template_factory.py](../tests/domain/ray_tracing/test_initial_ray_template_factory.py) | 候補形状、命名、source split を固定するテスト |
| [experiments/test_step2/template_preview/initial_ray_family_visualizer.py](../experiments/test_step2/template_preview/initial_ray_family_visualizer.py) | seed family の静的 preview |
| [experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py](../experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py) | seed ごとの tracing 結果の比較 |

## 3. 地震学的な仮説とコードの対応

| 地震学的な意味 | current の候補名 | template_kind | 幾何学的な考え方 |
| --- | --- | --- | --- |
| 直達波 | `P direct` | `direct` | receiver と source をほぼ直線で結ぶ |
| Conrad より下で折れ返る波 | `P turning below Conrad` | `layer_dive` または `turning` | Conrad の下側に anchor を置いて折れ返る |
| Moho より下で折れ返る波 | `P turning below Moho` | `layer_dive` または `turning` | Moho の下側またはより深い turning depth を使う |
| 不連続面沿いの headwave 風候補 | 例: `P headwave at Moho` | `headwave` | 指定境界付近に水平脚を持つ 4 点折れ線 |
| 地表反射を含む候補 | 例: `pP turning below Conrad` | `layer_dive` + `surface_reflection=True` | 地表反射点を先頭側に加えた折れ線 |
| 境界近傍 source の上下初期化差分 | 例: `[source initialized above Conrad]` | 上記各 kind の suffix | source の手前に boundary 上下の分岐点を追加する |

ここで重要なのは、候補名が単なるラベルではないことです。候補名は「どの不連続面を基準に、どのような波線仮説を置いたか」を人間が追うための説明でもあり、tests や visualizer の比較軸でもあります。

## 4. `InitialRayGenerationRule` は何を定義するか

`InitialRayGenerationRule` は「どの family を 1 つ作るか」を表す不変値オブジェクトです。

主な項目は次の通りです。

- `name`
- `template_kind`
- `target_discontinuity_name`
- `turning_depth_ratio`
- `surface_reflection`
- `enabled`

### 4.1 `template_kind` ごとの意味

- `direct`
  端点をほぼそのまま結ぶ候補です。
- `layer_dive`
  指定不連続面の下側で折り返す候補です。Conrad や Moho の下を通る仮説を直接表現できます。
- `turning`
  モデル全体の深さ上限に対する比率で turning point を置く候補です。どの境界を基準にするかではなく、全体深さの割合で seed を作りたいときに使います。
- `headwave`
  指定不連続面に沿う水平脚を持つ候補です。

### 4.2 旧名から canonical name への正規化

current 実装では `_canonical_rule_name(...)` が legacy 名を正規名へ変換します。

例:

- `P via Conrad` → `P turning below Conrad`
- `P via Moho` → `P turning below Moho`

この処理があることで、tests、viewer、docstring、画面表示が同じ名前体系でそろいます。

## 5. `InitialRayTemplateFactory.create_templates(...)` の流れ

処理の本筋は次の通りです。

1. source と receiver を正規化する
2. enabled な rule だけを順に処理する
3. rule ごとの基本 anchor point 列を作る
4. 震源が境界近傍なら source split 変種を作る
5. 各変種に不連続面交点を挿入する
6. `InitialRayTemplate` 一覧として返す

### 5.1 基本 anchor point 列の作り方

#### `direct`

基本は receiver と source の 2 点です。solver が後段で必要に応じて中点を増やすので、seed 段階ではもっとも単純です。

#### `layer_dive`

`_build_layer_dive_anchor_points(...)` が、source と receiver の水平中点付近に「対象不連続面の下側へ入る anchor」を置きます。

この候補の意味は「指定境界の下の層を通る仮説」です。Conrad を指定すれば地殻内の浅い turning、Moho を指定すればより深い turning を表現できます。

#### `turning`

`_build_turning_anchor_points(...)` は、最深端点深さからモデル最深部までの比率で turning point を置きます。

これは境界名ではなく depth ratio を直接与える候補です。成層境界に対する具体名よりも、「とにかく深めの seed が欲しい」というときに向いています。

#### `headwave`

`_build_headwave_anchor_points(...)` は、指定境界に沿う水平脚を持つ 4 点折れ線を作ります。

これは厳密な headwave solver ではなく、「その境界に沿った伝播を試す初期仮説」を与える geometry だと理解するとよいです。

### 5.2 `surface_reflection=True` の扱い

`surface_reflection=True` を付けると `_build_surface_reflected_anchor_points(...)` が使われ、seed の先頭側に地表反射点が入ります。

これは `pP` のような「いったん地表へ向かい、その後で下へ潜る」候補を作るための機能です。

ここで point 列の順序は常に receiver 側から source 側です。したがって `pP` でも、実際の physical path のイメージを source からたどるときは逆順で見る必要があります。

## 6. 不連続面交点を seed 段階で挿入する理由

`InitialRayTemplateFactory` は template を返す前に `_insert_discontinuity_points(...)` を呼びます。

これは非常に重要です。なぜなら solver は boundary vertex を `discontinuity_cross_index` として扱うため、seed の段階で「ここは境界を横切る点だ」と明示されていた方が、その後の Snell 更新や topology constraint が安定するからです。

つまり step2 の initial ray generation は、単なる見た目の polyline 生成ではなく、

- どこで不連続面を横切るか
- どこを boundary vertex として固定・更新すべきか

まで含めた、solver に適した幾何情報の前処理です。

## 7. 震源が境界近傍にあるときの source split

current step2 でとくに重要なのが、`[source initialized above ...]` / `[source initialized below ...]` の source split です。

### 7.1 なぜ必要か

source が Conrad や Moho のごく近くにあると、同じ候補名でも「最初に境界の上側から出るのか、下側から出るのか」で、その後の tracing が大きく変わります。

この差を無視すると、

- 初期点が境界のどちら側に属するかが曖昧になる
- solver が最初の数 iteration で candidate family を取り違えやすくなる
- 境界近傍の短い脚が不安定になる

という問題が起きます。

### 7.2 実装上の流れ

1. `_source_split_surface(...)` が source に最も近い不連続面を探す
2. `boundary_source_split_distance_km` 以内なら split 対象にする
3. `_inject_source_side_branch_point(...)` が source の手前に 1 点追加する
4. `format_source_initialized_name(...)` が候補名へ suffix を付ける

この 1 点は、source そのものをずらすのではなく、「source のすぐ手前に、境界の上側または下側を示す branch point を足す」実装です。
そのため source の物理位置は変えずに、初期化の向きだけを分岐できます。

## 8. canonical name と表示ラベル

候補比較では、名前体系の一貫性が非常に重要です。current 実装は次の 3 層で名前を扱います。

1. 物理的候補名
   例: `P turning below Conrad`
2. source split を含む候補名
   例: `P turning below Conrad [source initialized above Conrad]`
3. viewer 用の短い初期化ラベル
   例: `above Conrad`

この分離は次の helper で扱います。

- `format_source_initialized_name(...)`
- `strip_source_initialization_suffix(...)`
- `source_initialization_label(...)`

これにより、表示上は「同じ family の上側初期化版と下側初期化版」を並べつつ、選択結果では base family 名も同時に追えます。

## 9. step2 で実際にどう使われるか

[src/seismic_tomography/services/ray_tracing_service.py](../src/seismic_tomography/services/ray_tracing_service.py) は、観測走時がある tracing で標準 rule 群を作り、`InitialRayTemplateFactory` を使って候補 family を生成します。

その後の流れは次の通りです。

1. `InitialRayTemplateFactory.create_templates(...)` が geometry を作る
2. `InitialRayFamilyBuilder.build_candidates(...)` が seed `RayPath` にする
3. `InitialRayCandidateSelectionService.trace_candidates(...)` が各候補を個別 tracing する
4. 最終 objective residual が最も小さい候補が採用される

したがって step2 は「テンプレート生成」と「候補選択」に分かれており、`InitialRayTemplateFactory` はその前半を担っています。

## 10. tests と visualizer は何を確認しているか

### 10.1 test の観点

[tests/domain/ray_tracing/test_initial_ray_template_factory.py](../tests/domain/ray_tracing/test_initial_ray_template_factory.py) では主に次を確認します。

- legacy 名が canonical 名へ正規化されること
- `layer_dive` や `headwave` が意図した不連続面名を使うこと
- seed に不連続面交点が挿入されること
- source split が上下 2 変種を正しく作ること
- suffix 付き候補名から base 名と label を取り出せること

### 10.2 visualizer の観点

[experiments/test_step2/template_preview/initial_ray_family_visualizer.py](../experiments/test_step2/template_preview/initial_ray_family_visualizer.py) は tracing 前の静的 geometry を見せるため、

- 候補数
- 候補名
- 各 anchor point
- どの不連続面を横切るか

を人間が確認する入口です。

一方 [experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py](../experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py) は、その候補が tracing 後にどう変わったかまで含めて比較します。

## 11. 読み順

1. [domain_usecase_overview.md](domain_usecase_overview.md)
2. [domain_layer_reference.md](domain_layer_reference.md)
3. [pseudo_bending_and_snell_ray_tracing_factory.md](pseudo_bending_and_snell_ray_tracing_factory.md)
4. [ray_tracing_implementation_strategy.md](ray_tracing_implementation_strategy.md)

この順に読むと、「誰が起動するか」→「どの候補を作るか」→「各候補をどう収束させるか」→「全体の実装計画は何か」の順で理解できます.
