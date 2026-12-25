# PseudoBendingAndSnellRayTracingFactory 解説

## 1. この文書の目的

この文書は、[src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py](../src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py) にある `PseudoBendingAndSnellRayTracingFactory` の current 実装を、地震学的な意味とコード上の責務がつながる形で説明する資料です。

利用者が知りたいのは、単に「反復で波線を動かす」という話ではなく、次の対応関係です。

- 震源と観測点の間にある仮の波線が、コードではどの object で表現されるか
- 不連続面での屈折・反射を、どの段階で、どの頂点に対して適用するか
- pseudo-bending が何を動かし、Snell 更新が何を動かさないか
- なぜ step2 の candidate family が solver 内で崩れにくいのか
- visualizer と tests が何をもって「良い収束」とみなしているか

## 2. 関連するコードと責務

| コード | 主な役割 |
| --- | --- |
| [src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py](../src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py) | solver 本体。Snell 更新、pseudo-bending、細分化、停止判定を持つ |
| [src/seismic_tomography/domain/ray_path.py](../src/seismic_tomography/domain/ray_path.py) | 1 本の波線を `receiver -> ... -> source` の点列として保持する |
| [src/seismic_tomography/domain/earth_model/earth_model.py](../src/seismic_tomography/domain/earth_model/earth_model.py) | 速度、速度勾配、不連続面深さ、境界直上直下速度を返す |
| [src/seismic_tomography/services/ray_tracing_service.py](../src/seismic_tomography/services/ray_tracing_service.py) | solver を呼ぶ application service。phase 解決と step2 分岐を担当する |
| [src/seismic_tomography/services/initial_ray_candidate_selection_service.py](../src/seismic_tomography/services/initial_ray_candidate_selection_service.py) | 複数 seed を個別 tracing し、最終 residual が最も良い候補を選ぶ |
| [tests/domain/ray_tracing/test_ray_tracing_factory.py](../tests/domain/ray_tracing/test_ray_tracing_factory.py) | solver の境界更新、細分化、停止条件、拘束の回帰テスト |
| [experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py](../experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py) | 1 本の seed を反復し、iteration ごとの変化を見る viewer |
| [experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py](../experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py) | step2 の候補ごとの tracing 結果と選択理由を見る viewer |

## 3. 用語とコードの対応

| 地震学的な見方 | コード上の表現 | 補足 |
| --- | --- | --- |
| 震源 | `RayPath.source` | path の末尾点です |
| 観測点 | `RayPath.receiver` | path の先頭点です |
| 波線 | `RayPath.ray_path` | 3 次元点列で表現します |
| 境界交点 | `RayPath.discontinuity_cross_index` | 不連続面上に固定・準固定される頂点 index です |
| 不連続面での屈折調整 | `_snell_law(...)` | boundary vertex だけを surface 上で動かします |
| 層内での滑らかな曲がり | `_pseudo_bending(...)` | boundary vertex 以外の interior point を動かします |
| family の層構造維持 | `_initialize_segment_constraints(...)` と `_apply_topology_constraints(...)` | 点が意図しない層へ飛ばないようにします |
| 解像度を上げる再分割 | `_add_middle_points(...)` | 偶数 iteration で segment 中点を追加します |
| 収束履歴 | `PseudoBendingIterationDiagnostic` | iteration ごとの geometry と residual を保存します |

この対応が重要です。current solver は「波線全体を一様に最適化する」のではなく、

1. 境界上の点は Snell 更新で動かす
2. 層内の点は pseudo-bending で動かす
3. その結果が family の層構造を壊すなら clip して戻す

という分業で動いています。

## 4. solver の入口は 2 つある

### 4.1 `create_ray(...)`

`create_ray(...)` は solver の標準入口です。`source` と `receiver` しかない場合に使います。

処理の流れは次の通りです。

1. `build_headwave_initial_ray_path(...)` で 4 点の初期折れ線を作る
2. `create_ray_from_seed(...)` へ委譲する
3. 不連続面交点の追加、反復更新、最終走時計算を実行する

この入口は、初期波線を solver 側の既定形で作りたいときに使います。

### 4.2 `create_ray_from_seed(...)`

`create_ray_from_seed(...)` は step2 で重要です。`InitialRayTemplateFactory` と `InitialRayFamilyBuilder` が外部で作った seed geometry を、そのまま solver に渡せます。

この入口があることで、

- `P direct`
- `P turning below Conrad`
- `P turning below Moho`
- `pP turning below Conrad`
- `[source initialized above Conrad]` 付き候補

のように、地震学的な仮説ごとに別々の seed を公平に追跡できます。

## 5. 反復 1 回の中で何が起こるか

`iterate_ray_path(...)` の 1 iteration は、概念的には次の 5 段階です。

1. boundary vertex に Snell 更新をかける
2. interior point に pseudo-bending 更新をかける
3. family topology を壊す点を許容層へ戻す
4. 理論走時と residual を再評価する
5. 必要なら segment を細分化する

### 5.1 boundary vertex の Snell 更新

Snell 更新の対象は `discontinuity_cross_index` に登録された頂点だけです。

ここで solver は、ある 1 つの boundary vertex を、その前後 2 点と合わせた 3 点の局所問題として見ます。

- 前の点
- 境界上の現在点
- 次の点

そして、境界 surface 上を 1 次元的に滑らせたときに局所走時が最小になる位置を `minimize_scalar(...)` で探します。

重要なのは、境界点は surface を離れないことです。

つまり Snell 更新は「自由な 3 次元移動」ではなく、

- 水平位置だけを変える
- 深さは常にその surface の `depth_at(...)` に戻す

という constrained optimization になっています。

これが「不連続面での屈折条件を満たすように境界点を動かす」という実装上の意味です。

### 5.2 pseudo-bending による interior point 更新

pseudo-bending は、boundary vertex ではない interior point にだけ適用します。

各点について solver が見ている量は次の通りです。

- 前後点の chord
- chord の中点
- 中点での速度
- 中点での速度勾配
- 勾配の接線成分と法線成分

直感的には、

- 接線成分は「今の chord に沿った速度変化」
- 法線成分は「波線を横に曲げたときに効く速度変化」

です。

solver は法線方向だけを使って interior point の移動候補を作ります。これは「どちらに曲げると走時が短くなるか」を速度勾配から読んでいる、と理解すると追いやすいです。

半径計算そのものは `_solve_pseudo_bending_radii(...)` が fixed-point iteration で解きます。current 実装では `pseudo_bending_fixed_point_steps` 回だけ更新し、その結果を `update_scale` で減衰させて実際の移動量にします。

### 5.3 topology constraint による戻し

pseudo-bending の生の更新候補だけを使うと、ある候補 family が別の層へ飛び込み、物理的な意味が変わってしまうことがあります。

例:

- `P turning below Conrad` の候補が Moho より深く潜ってしまう
- source 近傍の短い境界脚がつぶれて、候補 family の意味が崩れる

これを防ぐために solver は、各 segment がどの層にいるべきかを `_initialize_segment_constraints(...)` で覚えます。
そして `_apply_topology_constraints(...)` で、更新後の点をその層の上下境界のあいだへ clip します。

この仕組みにより、current step2-c では「いったん自由に動かし、その後で許容層へ戻す」方式で family を守っています。

### 5.4 中点追加による細分化

2 点や 4 点だけの path では、曲がり方の自由度が足りません。
そのため solver は `_should_add_middle_points(...)` が True を返した iteration で `_add_middle_points(...)` を呼び、segment の中点を挿入します。

current 実装では原則として次の条件を満たすときに細分化します。

- まだ十分に収束していない
- 1 回目ではない
- 偶数 iteration である
- 点数上限を超えない

これにより、まず粗い形で大きく曲げ、その後に必要な区間だけ細かくする流れになります。

## 6. 収束判定と stop reason

solver は毎 iteration 後に 3 つの量を計算します。

- `theoretical_travel_time`
- `objective_residual`
- `convergence_metric`

`convergence_metric` は mode によって変わります。

### 6.1 `observed_residual_delta`

観測走時があるときの既定 mode です。主指標は

$$
|T_{theory} - T_{observed}|
$$

です。ただし実際の停止判定に使うのは、その量そのものではなく前 iteration からの更新量です。

### 6.2 `theoretical_travel_time_delta`

観測走時がなくても回せる mode です。主指標は理論走時 `T_{theory}` 自身です。ここでも停止判定は前 iteration との差分で行います。

### 6.3 `last_stop_reason`

current 実装の stop reason は主に次の 3 種です。

- `converged`
- `projected_no_progress_stall`
- `max_iterations_reached`

`projected_no_progress_stall` は、拘束違反が続いたまま更新量も十分小さく、これ以上改善しにくいと solver が判断した状態です。境界近傍 source case や強い topology 制約がある case で重要な停止理由です。

## 7. tests と visualizer は何を見ているか

### 7.1 unit test の観点

[tests/domain/ray_tracing/test_ray_tracing_factory.py](../tests/domain/ray_tracing/test_ray_tracing_factory.py) は、次のような局所仕様を固定しています。

- Snell 更新で境界点が surface 上を移動し、局所走時が改善する
- pseudo-bending の vectorized 実装が scalar 参照計算と一致する
- 中点追加で `discontinuity_cross_index` が壊れない
- 短い source-boundary leg では insertable segment が抑制される
- layer-dive 候補が下の層へ落ちすぎないように clip される
- 拘束違反が解消しない case では stall reason で止まる

つまり tests は「きれいな最終図」よりも、「候補 family の意味が反復で壊れないか」を重点的に見ています。

### 7.2 visualizer の観点

viewer では `PseudoBendingIterationDiagnostic` が重要です。ここにある

- `ray_path`
- `previous_ray_path_for_display`
- `residual`
- `residual_delta`
- `objective_residual`
- `subdivision_count`
- `converged`
- `update_scale`

が、そのまま図の線や収束グラフ、右側の数値表示につながります。

そのため diagnostics は「ログ」ではなく、現在の solver を利用者へ説明する公開観測面だと見た方が分かりやすいです。

## 8. step2 とのつながり

step2 では solver 単体よりも、「どの seed が最終的に選ばれるか」が重要になります。

ここで大事なのは、solver が candidate の意味を変えないことです。

- `P direct` は直達波らしい topology のまま残る
- `P turning below Conrad` は Conrad の下で折れ返る family として残る
- `P turning below Moho` はより深い turning family として残る
- 境界近傍 source case は `[source initialized above ...]` / `[source initialized below ...]` を保ったまま比較される

この「候補 family の意味を保ったまま individual tracing する」という役割を担うのが current solver です。

## 9. 先に読むと理解しやすい資料

1. [domain_usecase_overview.md](domain_usecase_overview.md)
2. [domain_layer_reference.md](domain_layer_reference.md)
3. [initial_ray_generation.md](initial_ray_generation.md)
4. [ray_tracing_implementation_strategy.md](ray_tracing_implementation_strategy.md)

この順で読むと、application service、seed family、solver 本体、roadmap の順に流れを追えます.
