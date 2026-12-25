
## 1. この文書の目的

この文書は、波線追跡機能を中心に、現在の実装骨格と今後の実装方針を 1 つの資料にまとめたものです。

整理対象は次の 3 つです。

- 現在 src 配下に存在する package と class の責務
- 波線追跡の current 実装と、step1 で完成させるべきアルゴリズム
- step2 から step4 に向けた拡張方針と、experiments を使った確認工程

この文書では、current 実装と roadmap を明確に分けて記述します。
特に、波線追跡については「いまコードにあるもの」と「これから実装するもの」を混ぜないことを重視します。

## 2. 全体方針の要約

現在の実装方針は次の流れです。

1. application service で入出力とユースケースの順序を固定する
2. domain で EarthModel、RayPath、RayTracingFactory の責務を分離する
3. experiments で各 step の数値挙動を可視化し、実装の妥当性を逐次確認する
4. 実地震データ適用前に、単一ケース実験とサンプリング実験で検証する

この方針を step ベースに言い換えると、次の 4 段階です。

- step1: 不連続層ありの直達波 tracing を正確に完成させる
- step2: 初期波線群を生成し、各候補を独立に収束させる
- step3: Excel 情報から初期波線制御情報を取り込み、候補生成と選択を制御する
- step4: input/real_data の実地震ファイルでサンプリングシミュレーションを回す

以降の roadmap では、各 step を「src 側の実装セット」と「検証用 experiments セット」の 1 組として扱います。
検証コードは src package の内部ではなく、src/ と tests/ の sibling である top-level experiments/ に配置する方針で統一します。

## 3. Current Package Diagram

```mermaid
%%{init: {'themeVariables': { 'fontSize': '12px'}}}%%
flowchart LR
    subgraph Input["input<br/>canonical CSV と real data"]
        Canonical["earth_model.csv<br/>sources.csv<br/>receivers.csv<br/>pickings.csv"]
        Discontinuities["discontinuities.csv<br/>固定深さ境界"]
        RealData["real_data 震源/検測データ"]
    end

    subgraph Bootstrap["src/seismic_tomography<br/>bootstrap"]
        Main["main.py<br/>CLI entrypoint"]
        Settings["settings.py<br/>run setting"]
    end

    subgraph Ports["src/seismic_tomography/port<br/>input-output boundary"]
        EarthPort["EarthModelPort"]
        SourcesPort["SourcesPort"]
        ReceiversPort["ReceiversPort"]
        PresenterPort["ResultPresenterPort"]
    end

    subgraph Infra["src/seismic_tomography/infra<br/>CSV adapter"]
        CSVEarth["CSVEarthModelPort<br/>depth profile loader"]
        CSVSources["CSVSourcesPort<br/>source + picking loader"]
        CSVReceivers["CSVReceiversPort<br/>receiver loader"]
    end

    subgraph Services["src/seismic_tomography/services<br/>use case orchestration"]
        TomographySvc["TomographyService<br/>workflow coordinator"]
        RayTracingSvc["RayTracingService<br/>tracing use case"]
        InversionSvc["InversionService<br/>placeholder inversion"]
    end

    subgraph Domain["src/seismic_tomography/domain<br/>core model"]
        Models["models.py<br/>Source<br/>Receiver<br/>Picking<br/>TracedRay"]
        RayPath["ray_path.py<br/>RayPath"]
        EarthModel["earth_model/earth_model.py<br/>EarthModel"]
        Factory["ray_tracing/ray_tracing_factory.py<br/>RayTracingFactory<br/>+ PseudoBendingAndSnellRayTracingFactory"]
    end

    subgraph Presenter["src/seismic_tomography/presenter<br/>result export"]
        CSVPresenter["CSVTomographyResultPresenter<br/>CSV writer"]
    end

    subgraph Experiments["src/seismic_tomography/experiments/domain_layer<br/>verification UI"]
        SimParams["pseudo_bending_simulation_parameters.py<br/>simulation condition loader"]
        Visualizer["pseudo_bending_visualizer.py<br/>iteration experiment"]
        Drawer["bending_drawer.py<br/>Matplotlib viewer"]
        Minimal["single_source_single_receiver.py<br/>minimum domain demo"]
    end

    Canonical --> CSVEarth
    Canonical --> CSVSources
    Canonical --> CSVReceivers
    Discontinuities --> CSVEarth
    RealData -. step4 で adapter 追加 .-> CSVSources

    Main --> Settings
    Main --> TomographySvc
    Main --> CSVPresenter
    CSVEarth --> EarthPort
    CSVSources --> SourcesPort
    CSVReceivers --> ReceiversPort
    CSVPresenter --> PresenterPort

    TomographySvc --> EarthPort
    TomographySvc --> SourcesPort
    TomographySvc --> ReceiversPort
    TomographySvc --> PresenterPort
    TomographySvc --> RayTracingSvc
    TomographySvc --> InversionSvc

    RayTracingSvc --> Factory
    Factory --> EarthModel
    Factory --> RayPath
    TomographySvc --> Models

    SimParams --> Visualizer
    Visualizer --> Factory
    Visualizer --> Drawer
    Visualizer --> EarthModel
    Minimal --> EarthModel
    Minimal --> RayPath
```

### 3.1 package ごとの責務

| package | current 責務 | step1-4 での役割 |
| --- | --- | --- |
| src/seismic_tomography | CLI 起動と依存解決 | 追加 adapter や将来 factory を組み立てる composition root |
| src/seismic_tomography/port | application service が依存する境界 | step3 の Excel control port、step4 の real_data port の追加先 |
| src/seismic_tomography/infra | canonical CSV の読み込み | step3 の Excel reader、step4 の real_data transformer を追加 |
| src/seismic_tomography/services | ユースケース順序の固定 | tracing candidate 評価やサンプリング実行の orchestration 追加 |
| src/seismic_tomography/domain | EarthModel、RayPath、solver 本体 | step1 で discontinuity-aware tracing、step2-3 で initial ray family 制御 |
| src/seismic_tomography/presenter | 実行結果 CSV 出力 | step2-4 で candidate summary や sampling summary を追加 |
| src/seismic_tomography/experiments | 実装中の数値挙動の可視化 | step ごとの確認 UI と回帰観察の中心 |
| experiments | top-level の verification case set | step1-a は実装済み。以後の step もここへ追加する |
| input/real_data | 実地震サンプル入力 | step4 で canonical DTO へ変換して tracing 対象にする |

### 3.2 step 別検証セットの target 配置

current code では既存の experiment module が src/seismic_tomography/experiments 配下に残っています。
同時に、step1-a からは top-level experiments/ に verification case set を作り始めており、以降の step も同じ配置へ寄せて扱います。

```text
experiments/
    shared/
        viewer/
            bending_drawer.py
        schemas/
            ray_tracing_case.schema.json
    test_step1/
        base_pseudo_bending/
            cases/
            run_case_visualizer.py
            run_case_suite.py
        a_fixed_boundary/
            cases/
            run_case_visualizer.py
            run_case_suite.py
        b_snell/
            cases/
            run_case_visualizer.py
            run_case_suite.py
    test_step2/
        template_preview/
            cases/
            initial_ray_family_visualizer.py
        trace_candidates/
            cases/
            initial_ray_trace_visualizer.py
    test_step3/
        control_preview/
            cases/
            control_preview_visualizer.py
    test_step4/
        sampling_preview/
            cases/
            real_data_sampling_visualizer.py
```

各 run program は case 別 JSON を受け取り、少なくとも次の値を切り替えられるようにします。

| JSON 項目 | 用途 |
| --- | --- |
| source | 震源位置をケースごとに切り替える |
| receiver | 観測点位置をケースごとに切り替える |
| velocity_model.layers | 層数と各層の速度を切り替える |
| discontinuities | 不連続面の本数と各深さを切り替える |
| phase | P / S などの位相を切り替える |
| observed_travel_time | 収束確認用の観測走時を与える |
| solver | max_iterations や tolerance をケースごとに切り替える |

この構成にしておくと、実装状況の確認と case 別の可視化テストを常に 1 セットで扱えます。

## 4. Current Core Class Diagram

この節では、RayTracingService と RayTracingFactory を次のように読み分けます。

- RayTracingService: application 層のユースケース実行役です。phase の正規化、source-receiver 組の展開、使用する solver の解決を担当します。
- RayTracingFactory: domain 層の波線 solver 抽象です。単一の source-receiver ペアに対して、どのアルゴリズムで 1 本の RayPath を計算するかを定義します。
- PseudoBendingAndSnellRayTracingFactory: RayTracingFactory の current 実装です。boundary vertex の Snell 更新、interior point の pseudo-bending、topology 制約、停止判定を担う具象 solver です。

特に重要なのは、RayTracingService は「複数ペアをどう流すか」を決める application service であり、RayTracingFactory は「1 ペアをどう解くか」を決める domain algorithm だという点です。

```mermaid
classDiagram
    class Settings {
        +enable_ray_tracing: bool
        +phase: str | None
        +max_iterations: int
        +update_scale_start: float
        +update_scale_end: float
        +convergence_tolerance: float
        +initial_turning_depth_ratio: float
        +max_point_count: int
    }

    class TomographyService {
        +load_inputs() LoadedInputs
        +build_ray_tracing_service(inputs) RayTracingService
        +build_inversion_service() InversionService
        +run() TomographyResult
        +save_results(result) dict
    }

    class RayTracingService {
        +trace_ray(source, receiver, phase, observed_travel_time) RayPath
        +create_rays(observed_travel_time, sources, receivers, phase) list
        +_build_ray_tracer() RayTracingFactory
    }

    class RayTracingFactory {
        <<abstract>>
        +create_ray(start_point, end_point, phase, observed_travel_time) RayPath
        +_check_convergence() bool
    }

    class PseudoBendingAndSnellRayTracingFactory {
        +create_ray(start_point, end_point, phase, observed_travel_time) RayPath
        +iterate_ray_path(ray_path, observed_travel_time) list
        +_snell_law(ray_path) None
        +_pseudo_bending(ray_path, iteration_index) float
        +_add_discontinuities_cross_point(ray_path) None
    }

    class EarthModel {
        +from_depth_profile(...)
        +velocity_at(point, phase) float
        +gradient_at(point, phase) Point3
        +layer_index_at(point) int
    }

    class RayPath {
        +phase: str
        +receiver: Point3
        +source: Point3
        +discontinuity_cross_index: int[] | None
        +ray_path: Point3[]
        +cal_travel_time(earth_model) float
        +update_path(ray_path) None
        +update_discontinuity_cross_index(indices) None
    }

    class Source {
        +identifier: str
        +location: Point3
    }

    class Receiver {
        +identifier: str
        +location: Point3
    }

    class Picking {
        +source_id: str
        +receiver_id: str
        +travel_time: float
        +phase: str
    }

    class TracedRay {
        +source_id: str
        +receiver_id: str
        +ray_path: RayPath
    }

    class CSVTomographyResultPresenter {
        +present(result, settings) dict
    }

    TomographyService --> Settings
    TomographyService --> RayTracingService
    TomographyService --> CSVTomographyResultPresenter
    TomographyService --> Source
    TomographyService --> Receiver
    TomographyService --> Picking
    TomographyService --> TracedRay
    RayTracingService --> Settings
    RayTracingService --> RayTracingFactory : use solver contract
    RayTracingFactory <|-- PseudoBendingAndSnellRayTracingFactory
    PseudoBendingAndSnellRayTracingFactory --> EarthModel
    PseudoBendingAndSnellRayTracingFactory --> RayPath
    TracedRay --> RayPath
```

### 4.1 RayTracingService と RayTracingFactory の責務境界

| class | 主責務 | この class が持たない責務 |
| --- | --- | --- |
| RayTracingService | phase 解決、source-receiver 組の展開、settings に応じた solver 解決、複数 ray の orchestration | pseudo-bending や Snell 則そのものの数値更新 |
| RayTracingFactory | 単一 pair に対する RayPath 計算 contract の定義 | phase の業務解釈、CSV 入出力、複数 pair の workflow 管理 |
| PseudoBendingAndSnellRayTracingFactory | RayTracingFactory の具象実装として、初期波線生成、反復更新、収束判定を実行 | ユースケース全体の進行管理 |

つまり、`create_rays()` のような複数対象の制御は RayTracingService 側、`create_ray()` のような 1 本の数値計算は RayTracingFactory 側に置く、という整理です。

## 5. Current Sequence

### 5.1 CLI から CSV 出力まで

```mermaid
sequenceDiagram
    actor User as User<br/>CLI operator
    participant Main as main.py<br/>entrypoint
    participant TS as TomographyService<br/>application service
    participant EP as CSVEarthModelPort<br/>earth loader
    participant SP as CSVSourcesPort<br/>source + picking loader
    participant RP as CSVReceiversPort<br/>receiver loader
    participant RTS as RayTracingService<br/>tracing use case
    participant RF as PseudoBendingAndSnellRayTracingFactory<br/>solver
    participant PR as CSVTomographyResultPresenter<br/>writer

    User->>Main: run CLI
    Main->>Main: build Settings
    Main->>TS: build service
    Main->>TS: run()
    TS->>EP: read_earth_model()
    EP-->>TS: EarthModel
    TS->>SP: read_sources_and_pickings()
    SP-->>TS: Source list<br/>Picking list
    TS->>RP: read_receivers()
    RP-->>TS: Receiver list

    loop each Picking
        TS->>RTS: trace_ray(source.location,<br/>receiver.location,<br/>picking.phase,<br/>picking.travel_time)
        RTS->>RF: create_ray(...)
        RF-->>RTS: RayPath
        RTS-->>TS: RayPath
        TS->>TS: build TracedRay
    end

    TS-->>Main: TomographyResult
    Main->>TS: save_results(result)
    TS->>PR: present(result, settings)
    PR-->>TS: saved path map
    TS-->>Main: saved path map
```

### 5.2 experiments による確認シーケンス

```mermaid
sequenceDiagram
    actor Dev as Developer<br/>implementation check
    participant Params as pseudo_bending_simulation_parameters.py<br/>parameter loader
    participant Viz as pseudo_bending_visualizer.py<br/>experiment runner
    participant Factory as PseudoBendingAndSnellRayTracingFactory<br/>solver
    participant Earth as EarthModel<br/>velocity query
    participant Drawer as bending_drawer.py<br/>viewer

    Dev->>Params: load JSON<br/>or use default parameters
    Params-->>Viz: PseudoBendingSimulationParameters
    Viz->>Viz: build EarthModel<br/>build endpoints<br/>build initial RayPath
    Viz->>Factory: iterate_ray_path(ray_path,<br/>observed_travel_time)
    loop each iteration
        Factory->>Earth: velocity_at()<br/>gradient_at()
        Earth-->>Factory: local velocity field
        Factory-->>Viz: PseudoBendingIterationDiagnostic
    end
    Viz->>Drawer: create_iteration_figure(result)
    Drawer-->>Dev: wave path view<br/>RMS history<br/>current iteration info
```

## 6. Current Responsibility Table

| file | current 責務 | 補足 |
| --- | --- | --- |
| src/seismic_tomography/main.py | CLI 引数を Settings と adapter に変換し、TomographyService を起動する | composition root |
| src/seismic_tomography/infra/csv_ports.py | canonical CSV を Source、Receiver、Picking、EarthModel へ変換する | real_data の列構造は未対応 |
| src/seismic_tomography/services/tomography_service.py | 入力ロード、ray tracing、inversion、保存の順序を固定する | workflow coordinator |
| src/seismic_tomography/services/ray_tracing_service.py | application 層で phase を解決し、source-receiver 組を展開し、RayTracingFactory を選んで呼び出す | tracing use case。アルゴリズム本体は持たない |
| src/seismic_tomography/domain/models.py | 観測系 DTO を保持する | phase の所有者は Picking |
| src/seismic_tomography/domain/ray_path.py | 波線の点列、交点 index、走時を保持する | geometry state |
| src/seismic_tomography/domain/earth_model/earth_model.py | 速度、勾配、層番号、不連続面深さの問い合わせを提供する | point-wise API |
| src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py | RayTracingFactory 抽象と、その具象 solver PseudoBendingAndSnellRayTracingFactory を定義する | 単一 pair の波線数値計算を担う。current は pseudo-bending 本体が中心 |
| src/seismic_tomography/presenter/csv_tomography_result_presenter.py | TomographyResult を CSV 群へ保存する | run summary、ray path、pickings、inversion |
| src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py | current の step1 検証 entrypoint | roadmap では experiments/test_step1 配下へ分離する |
| src/seismic_tomography/experiments/bending_drawer.py | current の shared viewer | roadmap では experiments/shared/viewer へ移す |
| experiments/shared/ray_tracing_case.py | case JSON から EarthModel、endpoint、solver 設定を組み立てる | step1-a で実装済み |
| experiments/test_step1/a_fixed_boundary/run_case_visualizer.py | step1-a の固定交点ケースを読み込み、可視化する | step1-a で実装済み |
| experiments/test_step1/a_fixed_boundary/run_case_suite.py | step1-a の case 群を一括実行して要約する | step1-a で実装済み |

## 7. 波線追跡機能の current 実装

### 7.1 current create_ray の流れ

current 実装の solver は、次の 3 段階で RayPath を作ります。

1. headwave 風の 4 点初期波線を作る
2. `_add_discontinuities_cross_point()` で不連続面交点を挿入する
3. `iterate_ray_path()` で Snell 更新、pseudo-bending、必要に応じた中点追加を反復する

`_add_discontinuities_cross_point()` は step1-a として実装済みで、segment と不連続面の交差を path 順に挿入し、`discontinuity_cross_index` を boundary vertex として更新します。
`_snell_law(ray_path)` は step1-b として実装済みで、boundary vertex を surface 上で局所走時が短くなる位置へ補正します。

したがって、現時点の数値更新は「境界上は Snell 更新、層内は pseudo-bending、candidate family の維持は topology 制約」という分業で動いています。
詳細は [pseudo_bending_and_snell_ray_tracing_factory.md](pseudo_bending_and_snell_ray_tracing_factory.md) を参照してください。

### 7.2 current pseudo-bending アルゴリズム

current の `_pseudo_bending()` は、各 interior point を次の考え方で更新します。

1. 前後点の中点と chord を計算する
2. EarthModel から中点速度と速度勾配を取得する
3. 勾配を chord 接線方向と法線方向へ分解する
4. pseudo-bending 半径を fixed-point iteration で解く
5. 法線方向へ interior point を移動する
6. update scale を掛けて最終移動量を決める

更新対象は interior point 全体ではなく、`_movable_point_mask()` が True を返す点だけです。
つまり、discontinuity_cross_index に登録された点は pseudo-bending では動かしません。

### 7.3 current iterate_ray_path の流れ

```mermaid
sequenceDiagram
    participant RTS as RayTracingService<br/>use case
    participant RF as PseudoBendingAndSnellRayTracingFactory<br/>solver
    participant RP as RayPath<br/>geometry state
    participant EM as EarthModel<br/>velocity query

    RTS->>RF: create_ray(start, end, phase,<br/>observed_travel_time)
    RF->>RF: build_headwave_initial_ray_path()
    RF->>RF: insert discontinuity-cross points

    loop iteration = 1..max_iterations
        RF->>RF: apply boundary Snell update
        RF->>RF: apply pseudo-bending
        RF->>EM: velocity_at()<br/>gradient_at()
        EM-->>RF: local velocity field
        RF->>RP: cal_travel_time(earth_model)
        RP-->>RF: theoretical travel time
        RF->>RF: compute travel-time residual
        alt even iteration and residual is still large
            RF->>RF: _add_middle_points(ray_path)
        end
        RF->>RF: compute residual_delta
        alt residual_delta <= convergence_tolerance
            RF->>RF: mark convergence and stop iteration
        end
    end

    RF-->>RTS: updated RayPath
```

### 7.4 current convergence 判定

current code の収束判定は次の式です。

$$
\Delta \mathrm{RMS}_k = \left| \mathrm{RMS}_{k-1} - \mathrm{RMS}_k \right|
$$

$$
\mathrm{RMS}_k = \left| T_{\mathrm{theory},k} - T_{\mathrm{observed}} \right|
$$

そして、

$$
\Delta \mathrm{RMS}_k \le \text{convergence\_tolerance}
$$

なら収束とみなします。

### 7.5 current step1 実装セットと検証セット

step1 周辺は、実装状況の確認と case 別の可視化テストを 1 セットで扱います。
current code と target validation set を合わせて整理すると次のとおりです。

| セット | 実装対象 | current 状態 | 検証セット | case JSON で切り替える主項目 | 合格条件 |
| --- | --- | --- | --- | --- | --- |
| <a id="strategy-step1-base"></a>step1-base | `_pseudo_bending()`、`_add_middle_points()`、収束判定 | 実装済み | current: src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py<br/>target: experiments/test_step1/base_pseudo_bending/ | source、receiver、velocity_model.layers、solver | interior point の更新と RMS 履歴が観察できる |
| step1-a | EarthModel 上の不連続面表現、`_add_discontinuities_cross_point()` | 初版実装済み。固定深さ境界ケースで交点挿入を確認済み | experiments/test_step1/a_fixed_boundary/ | source、receiver、velocity_model.layers、discontinuities | 交点が挿入され、不動点のまま pseudo-bending が収束する |
| step1-b | `_snell_law()` による境界点更新 | 初版実装済み。1 境界の直達波ケースで、boundary vertex の surface 上移動と residual 改善を確認済み | experiments/test_step1/b_snell/ | source、receiver、velocity_model.layers、discontinuities、phase | 境界点が surface 上を移動し、fixed boundary case より residual が改善する |
| step1-c | 複数 seed からの pseudo-bending + Snell 独立収束 | 実装済み。Conrad / Moho 固定不連続面 + sampled 1D velocity profile case で seed 切替付き interactive viewer を追加済み | experiments/test_step1/c_pseudo_bending_and_snell/ | source、receiver、velocity_model.depths、velocity_model.p_velocities、velocity_model.s_velocities、discontinuities、template_rules | 初期 shape ごとの iteration history と最終 objective residual を 1 本ずつ追跡できる |
| step1-d | 収束判定と最終比較指標の分離 | 実装済み。settings / CLI から convergence mode を切替可能 | experiments/test_step1/a_fixed_boundary/, experiments/test_step1/b_snell/, experiments/test_step1/c_pseudo_bending_and_snell/ | solver.ray_tracing_convergence_mode、observed_travel_time | 観測走時なしでも tracing でき、比較用 objective residual は別に説明できる |

## 8. step1 の理想実装方針

step1 のゴールは、
「不連続層あり、初期波線が直達波のときでも、境界交点と Snell 更新を含めて正確に tracing できること」
です。

### 8.1 step1 の中目標と実装順

step1 は 1 回で完成させるのではなく、次の順序で進めます。

1. current baseline として pseudo-bending 本体と中点追加が動いていることを前提にする
2. EarthModel から不連続面の本数と深さを安定して取得できる状態を固定する
3. step1-a として、不連続面との交点を RayPath に挿入し、その点を不動点として pseudo-bending のみで収束するか確認する
4. step1-b として、Snell 則により境界点を surface 上で更新し、波線全体が収束するか確認する
5. step1-c として、複数の初期波線から pseudo-bending + Snell を独立に回し、seed ごとの収束履歴を検証できるようにする
6. step1-d として、観測走時あり/なしの両方で使えるように打切り条件を分離し、settings から切り替え可能にする

<a id="strategy-step1-a"></a>
### 8.2 step1-a: 不連続面交点を不動点として導入する

step1-a の目的は、Snell 則を入れる前に、境界交点の挿入だけで geometry と収束性を切り分けて確認することです。

1. 直達波初期波線を receiver-source の 2 点または 3 点で作る
2. segment と discontinuity surface の交差を検出し、RayPath に boundary vertex を挿入する
3. boundary vertex を `discontinuity_cross_index` に登録し、pseudo-bending では動かさない
4. boundary vertex 以外の interior point にのみ pseudo-bending を適用する
5. 観測走時があれば objective residual を評価し、後段の比較指標として保持する
6. 必要なら偶数 iteration で中点を追加し、境界近傍の分割を増やす
7. 選択された収束指標の更新量が閾値以下になるまで反復する

<a id="strategy-step1-b"></a>
### 8.3 step1-b: Snell 則を導入する

```mermaid
sequenceDiagram
    actor Dev as Developer<br/>step1 implementation
    participant Exp as experiments/test_step1/b_snell<br/>verification entry
    participant RF as PseudoBendingAndSnellRayTracingFactory<br/>solver
    participant RP as RayPath<br/>wave path state
    participant EM as EarthModel<br/>velocity and boundary query

    Dev->>Exp: run direct-wave experiment<br/>with discontinuities
    Exp->>RF: create_ray(start, end, phase,<br/>observed_travel_time)
    RF->>RP: build direct initial path
    RF->>EM: discontinuity_depths_at(point)
    EM-->>RF: boundary depth list
    RF->>RP: insert boundary vertices

    loop until selected convergence metric delta is small
        RF->>EM: velocity_above_discontinuity()<br/>velocity_below_discontinuity()
        EM-->>RF: upper and lower velocity
        RF->>RP: update boundary vertex<br/>by Snell constraint
        RF->>EM: velocity_at()<br/>gradient_at()
        EM-->>RF: local field
        RF->>RP: update interior points<br/>by pseudo-bending
        RF->>RP: cal_travel_time(earth_model)
        RF->>RF: evaluate objective residual<br/>and convergence metric<br/>add midpoints if needed
    end

    RF-->>Exp: iteration diagnostics
    Exp-->>Dev: figure with path and RMS history
```

<a id="strategy-step1-c"></a>
### 8.4 step1-c: 複数 seed から pseudo-bending + Snell を検証する

step1-c の目的は、solver 自体が seed 依存の見かけの安定性に隠れていないかを、
複数の初期波線から独立に追跡して確認することです。

- case は Conrad / Moho の固定不連続面を保ったまま、速度構造だけを sampled 1D velocity profile で与えます
- candidate は step2 と同じ family 定義を使いつつ、同時表示しません
- `P direct`、`P turning below Conrad`、`P turning below Moho` を 1 本ずつ切り替えて表示します
- 右側情報欄では現在の seed、iteration、理論走時、objective residual、収束指標を見ます
- `↑` / `↓` で seed を切り替え、`←` / `→` で iteration を進め戻しします
- Shift+キーまたは Shift+click では 10 iteration ずつ飛ばして、長い履歴を素早く追えます

この step の検証セットは `experiments/test_step1/c_pseudo_bending_and_snell/` です。
ここでは 15 km Conrad / 35 km Moho の固定不連続面と、深さサンプル列で与える 1D 速度プロファイル、長距離 offset を使い、
seed の違いで収束経路と最終 objective residual がどう変わるかを viewer で確認します。

<a id="strategy-step1-d"></a>
### 8.5 step1-d: 打切り条件を mode 切替にする

step1-d の目的は、観測走時が不明なケースでも solver を使えるようにしつつ、
観測走時があるケースでも打切り条件を settings から切り替えられるようにすることです。

- mode① `observed_residual_delta`
    収束判定に `|T_theory - T_obs|` の更新量を使う mode です。従来挙動を維持したい場合はこちらを使います。
- mode② `theoretical_travel_time_delta`
    収束判定に理論走時 `T_theory` 自体の更新量を使う mode です。観測走時が未指定でも波線追跡を回せます。

現在の current 実装では、application settings と CLI から両 mode を切り替えられます。
一方で top-level `experiments/` は比較を安定させるため、mode② `theoretical_travel_time_delta` で固定します。
このときも observed travel time は case JSON に残し、図と suite の最終比較には objective residual を使います。

### 8.6 step1 の検証セット

step1 は top-level experiments/test_step1 を使って確認します。

| 中目標 | 検証セット | case JSON で切り替える主項目 | 確認点 |
| --- | --- | --- | --- |
| step1-base | experiments/test_step1/base_pseudo_bending/ | source、receiver、velocity_model.layers、solver | pseudo-bending 単体の更新挙動と RMS 履歴 |
| step1-a | experiments/test_step1/a_fixed_boundary/ | source、receiver、velocity_model.layers、discontinuities | 実装済み。boundary vertex が正しく挿入され、不動点として保持されるか |
| step1-b | experiments/test_step1/b_snell/ | source、receiver、velocity_model.layers、discontinuities、phase | 実装済み。Snell 前後で境界点がどう動き、fixed boundary case より residual が改善するか |
| step1-c | experiments/test_step1/c_pseudo_bending_and_snell/ | source、receiver、velocity_model.depths、velocity_model.p_velocities、velocity_model.s_velocities、discontinuities、template_rules | 実装済み。複数 seed からの収束を独立に追い、iteration ごとの差を確認できるか |
| step1-d | experiments/test_step1/a_fixed_boundary/, experiments/test_step1/b_snell/, experiments/test_step1/c_pseudo_bending_and_snell/ | solver.ray_tracing_convergence_mode、observed_travel_time | 実装済み。打切り条件と最終比較指標が分離され、観測走時なしの tracing も可能か |

## 9. step2 から step4 の理想ロードマップ

<a id="strategy-step2"></a>
### 9.1 step2: 初期波線群を生成し、すべて独立に収束させる

#### 目的

- 1 本の初期波線に依存しない tracing にする
- 直達候補と、より深い層へ順に潜る候補を独立に収束させる
- 候補ごとの objective residual と最終 path を比較可能にする

#### 初期波線の定義

step2 以降の標準 candidate family は、観測点と震源の 1 組に対して次の順で定義します。

1. `P direct` / `S direct`
    受振点から震源へ一直線に結ぶ seed です。途中で不連続面を横切るなら、その交点を B 型点として seed に含めます。
2. `via` 候補 1 本目
    震源の 1 層下に対応する不連続面の下の層へ一度潜ってから、受振点へ戻る seed です。
3. `via` 候補 2 本目以降
    さらに 1 層下、さらに 1 層下、という順で、存在する不連続面の数だけ deeper-layer seed を追加します。
4. reflection 条件がある場合
    地表反射や特定不連続面反射の条件があるなら、その反射点を経由したあとで上の 1-3 を組み立てます。

現在の top-level experiments では、15 km の Conrad 面と 35 km の Moho 面を持つ標準成層モデルを使います。
この場合、震源が上部地殻にある case では `P direct`、`P turning below Conrad`、`P turning below Moho` の 3 候補を比較します。

#### 相名の簡潔規則

今後の domain では、相名は地震学で一般的な短い表記にそろえます。

- 反射や変換がない基本位相: `P`, `S`
- Moho で 1 回反射: `PmP`, `SmS`
- 地表と Moho を 2 回往復する反射: `PmPmP` または必要なら `PpPmP`
- 地表での反射や変換を伴う相: `pP`, `sP`, `pS` など
- プレート境界や未確定境界の反射: `PcP`, `PiP`, `PxP`

current の step2 visualizer では seed family を区別するため、基本位相に短い説明を添えた `P direct`、`P turning below Conrad`、`P turning below Moho` を表示名として使います。

#### 推奨責務分割

| 追加候補 package / class | 責務 |
| --- | --- |
| domain.ray_tracing.InitialRayGenerationRule | 候補生成ルールの定義 |
| domain.ray_tracing.InitialRayTemplateFactory | ルールから候補テンプレートを生成する |
| domain.ray_tracing.InitialRayFamilyBuilder | テンプレートを RayPath seed へ展開する |
| services.InitialRayCandidateSelectionService | 全候補を収束させて最良候補を選ぶ |
| experiments/test_step2/template_preview/initial_ray_family_visualizer.py | 初期波線群の静的確認 |
| experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py | 候補ごとの iteration と選択結果の確認 |

#### step2 の実装セットと検証セット

| セット | 実装対象 | 検証セット | case JSON で切り替える主項目 | 合格条件 |
| --- | --- | --- | --- | --- |
| <a id="strategy-step2-a"></a>step2-a | InitialRayGenerationRule、InitialRayTemplateFactory | experiments/test_step2/template_preview/ | source、receiver、velocity_model.layers、discontinuities、template_rules | 初版実装済み。候補群の geometry が case JSON から意図どおりに生成される |
| <a id="strategy-step2-b"></a>step2-b | InitialRayFamilyBuilder、InitialRayCandidateSelectionService | experiments/test_step2/trace_candidates/ | source、receiver、velocity_model.layers、discontinuities、template_rules、solver | 初版実装済み。全候補の収束結果と選択理由を比較できる |
| [step2-c / 9.1](#strategy-step2-c) | PseudoBendingAndSnellRayTracingFactory の family topology 制約整理 | experiments/test_step1/c_pseudo_bending_and_snell/、experiments/test_step2/trace_candidates/ | solver.topology_violation_streak_limit、境界近傍 source case、短い source-boundary segment | 一部実装済み。現在は「いったん自由に動かしてから許容層へ戻す」方式で family を守っており、完全版では最初から各点の動ける層と rigid segment を決める |

step2-a と step2-b の current 実装詳細は [initial_ray_generation.md](initial_ray_generation.md)、solver 側の current 挙動は [pseudo_bending_and_snell_ray_tracing_factory.md](pseudo_bending_and_snell_ray_tracing_factory.md) を参照してください。

#### step2 の sequence

```mermaid
sequenceDiagram
    actor Dev as Developer<br/>step2 verification
    participant TF as InitialRayTemplateFactory<br/>current step2-a
    participant Builder as InitialRayFamilyBuilder<br/>current step2-b
    participant Solver as PseudoBendingAndSnellRayTracingFactory<br/>solver
    participant Viz as experiments/test_step2/trace_candidates<br/>current step2-b

    Dev->>TF: generate templates<br/>for one source-receiver pair
    TF-->>Builder: template list
    Builder-->>Solver: RayPath seed list
    loop each seed independently
        Solver-->>Viz: iteration diagnostics<br/>final objective residual<br/>final path
    end
    Viz-->>Dev: all candidate comparison<br/>selected path highlight
```

#### step2 の確認工程

- experiments/test_step2/template_preview で候補 geometry を確認する
- experiments/test_step2/trace_candidates で全候補を独立に収束させ、最終 objective residual を比較する
- 選ばれなかった候補も図と CSV の両方で追跡できるようにする
- 標準確認 case は Conrad 15 km / Moho 35 km の成層モデルに固定し、`P direct`、`P turning below Conrad`、`P turning below Moho` の意味が図だけで分かることを確認する

<a id="strategy-step2-c"></a>
#### step2-c / 9.1 family topology constraint refinement

#### 平易に言うと、今の実装はどこまでできているか

- 今の solver は、seed を見て「この区間はこの層を通る」という通り道を先に覚えます。
- そのうえで pseudo-bending では、まず内部点を普通に動かしてみます。
- もし動かした点が本来入ってはいけない層へはみ出したら、あとから元の層の中へ押し戻します。
- つまり今は、「いったん動かしてみて、あとで通り道の中へ戻す」方式です。

この方式でも family topology を守る効果はあります。実際に `P turning below Conrad` や `pP turning below Conrad` は、Moho の下へ落ちずに Conrad-Moho 間へ押し戻されます。

#### 完全版では何が違うか

- 完全版では、各点に「最初からどの層の中だけを動くか」を持たせます。
- 更新候補そのものを、その層の中でしか作りません。
- source 直近で boundary へ向かう極短 segment は、曲げる対象にせず `source -> boundary 交点` の脚として固定します。
- つまり完全版は、「はみ出したあとで戻す」のではなく、「そもそもはみ出す候補を作らない」方式です。

#### 今の実装と完全版の差を 1 行で言うと

- 今: 通り道の外へ一度出た案を、あとで通り道の中へ戻す
- 完全版: 通り道の中でしか案を作らない

#### なぜこの差が大事か

- 震源が不連続面上やその近傍にあると、正しい family の波線でも更新途中ではみ出したように見えることがあります。
- 今の方式だと、数値的には直せても「なぜ何度も違反して見えるのか」が残ります。
- 完全版に寄せると、source 近傍の短い脚を rigid にできるので、その問題自体を作りにくくできます。

#### 用語の日本語意訳

| 原語 | ここでの意味 | 日本語での言い換え |
| --- | --- | --- |
| initial ray / seed | solver に最初に渡す波線のたたき台 | 初期波線、たたき台の波線 |
| candidate | 独立に収束させて比べる 1 本の候補 | 候補波線 |
| branch split | 境界上の source に対して、初期条件として震源位置を境界の上側・下側へ微小に置き分けること | 震源位置の微小上下分離、初期条件の上下分離 |
| from above | 震源を境界の上側へ微小にずらして作る初期条件 | 境界上側の初期条件 |
| from below | 震源を境界の下側へ微小にずらして作る初期条件 | 境界下側の初期条件 |
| family topology | どの候補がどの層を通るかという通り道の型 | 候補波線の通り道の型 |
| clamp | 許容層からはみ出した点を元の層へ戻すこと | 押し戻し、安全柵 |
| rigid short segment | 曲げずに固定したい極短の境界近傍脚 | 曲げない短い脚 |

#### 図で見る P turning below Conrad [source initialized below Conrad]

ここで扱っている `P turning below Conrad [source initialized below Conrad]` は、Conrad 面に沿った誘導波でも、Conrad での臨界屈折波でもありません。
地震学的には、「震源が Conrad 面上にある場合に、震源位置を Conrad 下側へごくわずかにずらした初期条件から出発し、下部地殻内を伝播してから折り返す P 波候補」です。

この候補の初期波線と、current 実装で許されている最終形のイメージを図で書くと次のようになります。

```text
深さ 0 km   receiver
                 *
                  \
                    \
深さ 15 km  ----- Conrad ----- source *
                                          |
                                          * 15.0005 km  ← Conrad 下側へ微小に置き分けた震源初期位置
                                            \
                                             \
深さ 25 km                         * 初期 turning point
                                                \
                                                 \
深さ 35 km  ----- Moho -----        ここより下へは current 制約でも行けない
```

```text
current 実装で起こっていること

1. 震源が Conrad 上にある場合、震源位置を Conrad 下側へごくわずかにずらした初期波線を 1 本作る
2. その初期波線は、Conrad の下側、すなわち下部地殻へ入射する P 波候補として扱う
3. 反復では Conrad-Moho 間の下部地殻内で深く潜ること自体は許す
4. ただし Moho より下の上部マントルへは入れない
5. その結果、P turning below Conrad [source initialized below Conrad] は
     「Conrad 面上の震源から下部地殻へ入射し、下部地殻内で折り返して受振点へ向かう P 波候補」になる
```

#### この実装で扱わない波

この section の `P turning below Conrad [source initialized below Conrad]` は、次のような波を表しているわけではありません。

- Conrad に沿った誘導波
- Conrad での臨界屈折波
- Conrad のごく近傍だけに拘束された境界波

この実装で扱っているのは、直達波候補と、各層の内部へ入ってから折り返す層内折り返し波候補です。

#### 検証結果を図表で言い直すと

| 確認したこと | 何を見たか | 結果 | 判定 |
| --- | --- | --- | --- |
| 震源位置の微小上下分離は物理的に小さいか | 0.0005 km を P 波速度で走時換算 | 片道で約 $8.3 \times 10^{-5}$ から $9.2 \times 10^{-5}$ 秒 | 十分小さい |
| P turning below Conrad [source initialized below Conrad] は下部地殻を通る候補として破綻していないか | 最大深さ | 34.999 km | Moho より下へは落ちていない |
| 見た目に不自然な候補波線が最終選択を支配していないか | step2-b の最終選択 | `pP turning below Moho [source initialized below Conrad]`、residual 約 0.00446 s | 問題候補が勝ってはいない |
| 残る論点は何か | 候補名だけで経路の地震学的意味が十分に伝わるか | 伝わりにくい | 命名と説明責任の論点 |

#### 物理的に十分かの current 検証

不連続面近傍の震源に対する震源位置微小分離については、実装整合だけでなく、少なくとも次の 3 点を確認しておきます。

- 震源位置の微小分離自体が物理量として十分小さいか
- topology 制約が候補波線の通過層構成を壊していないか
- 見た目に不自然な候補波線が最終選択を支配していないか

今回の標準確認 case では、`boundary_source_split_distance_km = 5.0e-4 km` を使っています。
この長さを source 直近の追加脚として見積もると、P 波速度で片道およそ $8.3 \times 10^{-5}$ から $9.2 \times 10^{-5}$ 秒の走時差に相当し、50 秒級の全走時に対しては無視できる大きさです。
したがって、この処理は「別の物理位相を新たに導入する」というより、「震源が境界上にあるときの初期条件を上側と下側に分け、上部地殻側へ出る候補と下部地殻側へ入る候補を数値的に区別する」ための微小な初期条件分離と見なせます。

一方で、これだけでは「family の物理的な意味が十分に保たれている」とまでは言えません。
実際に boundary-source case を step1-c / 8.4 と step2-b / 9.1 で確認すると、`P turning below Conrad [source initialized below Conrad]` は Moho の下へは落ちず、最大深さ 34.999 km で Conrad-Moho 間に保たれますが、Conrad 面直下のごく近傍だけを伝わるわけではなく、下部地殻内を Moho 直上まで深く進んでから折り返します。
この候補波線は step1-c / 8.4 では `max_iterations_reached`、最終 objective residual は約 1.76 s で、今回の case では最良候補にもなっていません。
step2-b / 9.1 でも最終選択は `pP turning below Moho [source initialized below Conrad]` で、最終 residual は約 0.00446 s でした。

この確認から言えることは次のとおりです。

- current 実装は、震源位置の微小上下分離を入れても走時を実質的に汚さない
- current 実装は、`via Conrad` 候補を少なくとも Moho より下へ崩さない
- ただし `turning below Conrad [source initialized below Conrad]` という候補名だけでも、「Conrad 面に沿う波ではなく、下部地殻へ入射して下部地殻内で折り返す候補」であることを補足説明なしに完全には伝えきれない

したがって、current 実装は「boundary 上の source を数値的に破綻なく扱う」という意味で物理 sanity check を通っています。
ここで残る論点は、波線初期化や追跡アルゴリズムの修正ではなく、`P turning below Conrad [source initialized below Conrad]` という候補名だけでは経路の地震学的意味を完全には言い切れない、という命名と説明責任の問題です。
このため current 実装に追加の物理拘束を導入する必要はなく、必要なのは「これは Conrad に沿う波ではなく、Conrad 面上の震源から下部地殻へ入射し、下部地殻内で折り返す P 波候補である」と文書上で明示することです。

#### 現時点の方針を平易に言うと

- 今の clamp は安全柵として残します。
- そのうえで、boundary 近傍の短い脚は bending させず固定します。
- さらに、source が boundary 上にある case は、震源位置を boundary の上側と下側へ微小に置き分けた別の候補波線を最初から用意します。
- 最終的には M 回違反停止を主役にせず、「制約付きで直したあとにもう改善しない」ときに止める設計へ寄せます。

#### どの確認セットで差分を見ればよいか

- [step1-c / 8.4](#strategy-step1-c): 1 本ずつ seed を見ながら、source 近傍の脚と反復の動き方を確認する
- [step2-b / 9.1](#strategy-step2-b): family ごとの candidate が、最終的にどこで止まり、どれが選ばれるかを確認する
- [step2-c / 9.1](#strategy-step2-c): 上の 2 つを使って、「今は後段で押し戻している」ことと、「今後は短い脚を最初から rigid にしたい」ことをまとめて確認する

<a id="strategy-step3"></a>
### 9.2 step3: Excel 情報から候補生成・打切り・収束・選択を制御する

#### 目的

- 候補生成ルールをコード埋め込みではなく外部定義へ出す
- 候補の生成可否、優先度、打切り条件、選択方針を業務データで制御する

#### 追加したい責務

| 追加候補 package / class | 責務 |
| --- | --- |
| port.InitialRayControlPort | Excel または中間表現から control 情報を読む境界 |
| infra.ExcelInitialRayControlAdapter | Excel を DataFrame / row dict に変換する adapter |
| services.InitialRayControlLoader | Excel row を domain rule へ正規化する |
| domain.ray_tracing.InitialRayControlFactory | control 情報から InitialRayGenerationRule を生成する |
| presenter.CandidateSummaryPresenter | 候補生成から選択までの判断結果を出力する |

#### step3 の実装セットと検証セット

| セット | 実装対象 | 検証セット | case JSON で切り替える主項目 | 合格条件 |
| --- | --- | --- | --- | --- |
| <a id="strategy-step3-a"></a>step3-a | InitialRayControlPort、ExcelInitialRayControlAdapter、InitialRayControlLoader | experiments/test_step3/control_preview/ | control_rows、source、receiver、velocity_model.layers、discontinuities | 初版実装済み。Excel row と同等の control_rows が domain control rule へ正しく正規化され、accept / skip 理由を preview できる |
| <a id="strategy-step3-b"></a>step3-b | InitialRayControlFactory、CandidateSummaryPresenter | experiments/test_step3/control_preview/ | control_rows、template_rules、solver、selection_policy | 生成・打切り・選択の判断結果を説明できる |

#### step3 の sequence

```mermaid
sequenceDiagram
    actor Planner as Analyst<br/>Excel editor
    participant Excel as Excel file<br/>candidate control sheet
    participant Adapter as ExcelInitialRayControlAdapter<br/>planned
    participant Control as InitialRayControlFactory<br/>planned
    participant Solver as candidate selection workflow<br/>planned
    participant Viz as experiments/test_step3/control_preview<br/>planned

    Planner->>Excel: define candidate rules<br/>priority<br/>termination policy
    Excel->>Adapter: load workbook
    Adapter-->>Control: normalized rows
    Control-->>Solver: InitialRayGenerationRule list
    Solver-->>Viz: generation result<br/>convergence result<br/>selection result
    Viz-->>Planner: figure and summary
```

#### step3 の実装上の注意

- 現在の canonical CSV adapter は Excel を読まないため、infra に新規 adapter が必要です
- rule の解釈ロジックは domain または application に寄せ、Excel 依存を solver 本体へ持ち込まないようにします
- experiments/test_step3/control_preview では「生成された候補」と「skip された候補」を両方表示できるようにします

<a id="strategy-step4"></a>
### 9.3 step4: 実地震でのシミュレーションを行う

#### real_data の current 形式

current workspace には次の実データがあります。

- input/real_data/eq_200404.csv
- input/real_data/pick_200404.csv
- input/real_data/manifest_200404.json

join key は `eqid` です。

| file | 主な列 | 役割 |
| --- | --- | --- |
| eq_200404.csv | eqid, origin_time, latitude, longitude, depth_km, magnitude | 震源イベント表 |
| pick_200404.csv | pick_id, eqid, station_id, station_lat, station_lon, station_elevation_km, phase_name, pick_time, travel_time_s | 観測 pick 表 |

#### current adapter との差分

current の [src/seismic_tomography/infra/csv_ports.py](../src/seismic_tomography/infra/csv_ports.py) が読む canonical 形式は次です。

- sources.csv: source_id, colatitude, longitude, depth
- receivers.csv: receiver_id, colatitude, longitude, depth
- pickings.csv: source_id, receiver_id, travel_time, phase

したがって step4 では、real_data をそのまま main flow に渡すのではなく、
次のどちらかが必要です。

1. real_data 専用 adapter を作って domain DTO へ直接変換する
2. real_data を canonical CSV に前処理してから既存 port を使う

#### 推奨責務分割

| 追加候補 package / class | 責務 |
| --- | --- |
| infra.RealDataEventPort | eq_yyyymm.csv から Source 候補を作る |
| infra.RealDataPickPort | pick_yyyymm.csv から Picking と Receiver 候補を作る |
| services.RealDataSamplingService | eqid 単位でイベントをサンプリングする |
| experiments/test_step4/sampling_preview/real_data_sampling_visualizer.py | サンプルイベントの tracing 結果を図示する |

#### step4 の実装セットと検証セット

| セット | 実装対象 | 検証セット | case JSON で切り替える主項目 | 合格条件 |
| --- | --- | --- | --- | --- |
| <a id="strategy-step4-a"></a>step4-a | RealDataEventPort、RealDataPickPort | experiments/test_step4/sampling_preview/ | manifest_path、eq_csv_path、pick_csv_path、phase_filter、sample_policy | eqid join と phase 正規化が正しい |
| <a id="strategy-step4-b"></a>step4-b | RealDataSamplingService | experiments/test_step4/sampling_preview/ | sample_policy、event_count、phase_filter、solver | サンプルイベントの residual と path を説明できる |

#### step4 の sequence

```mermaid
sequenceDiagram
    actor Analyst as Analyst<br/>real data study
    participant Manifest as manifest_yyyymm.json<br/>data summary
    participant Eq as eq_yyyymm.csv<br/>event table
    participant Pick as pick_yyyymm.csv<br/>pick table
    participant Sampler as RealDataSamplingService<br/>planned
    participant Canonical as Source / Receiver / Picking<br/>domain DTO
    participant Solver as Tomography workflow<br/>existing + planned
    participant Exp as experiments/test_step4/sampling_preview<br/>planned

    Analyst->>Manifest: inspect month and counts
    Analyst->>Sampler: choose sample policy<br/>event count<br/>phase filter
    Sampler->>Eq: load events
    Sampler->>Pick: load picks
    Sampler->>Sampler: join by eqid<br/>normalize phase_name<br/>build station table
    Sampler-->>Canonical: sampled Source / Receiver / Picking
    Canonical-->>Solver: tracing target set
    Solver-->>Exp: sampled result<br/>residual summary<br/>path figure
```

#### step4 の確認工程

- manifest で件数を確認し、サンプル規模を固定する
- EP / ES などの位相表現を P / S へ正規化する方針を明示する
- 数件のイベントで experiments/test_step4/sampling_preview を回し、geometry と residual を人間が確認する
- 問題がなければ月次サンプル数を増やす

## 10. step 別の推奨確認手順

| step | 実装対象 | 検証セット | 合格条件 |
| --- | --- | --- | --- |
| step1 | direct wave + discontinuity + Snell + multi-seed validation + convergence mode split | experiments/test_step1/base_pseudo_bending, a_fixed_boundary, b_snell, c_pseudo_bending_and_snell | 境界点が正しく入り、seed ごとの収束と objective residual / 収束指標の両方を説明できる |
| step2 | initial ray family | experiments/test_step2/template_preview, trace_candidates | 候補全体が見え、objective residual による選択理由が説明できる |
| step3 | Excel control | experiments/test_step3/control_preview | Excel 変更が候補生成へ反映される |
| step4 | real data sampling | experiments/test_step4/sampling_preview | eqid join と phase 正規化が正しく、サンプル結果を説明できる |

## 11. 実装順の推奨

current code を前提にすると、次の実装順が自然です。

1. step1-d の打切り条件分離まで揃ったので、次は step3 で Excel 取り込みを infra / port 拡張として追加する
2. その後に step4 で real_data adapter と sampling workflow を追加する

この順序にしておくと、solver 本体の正しさを先に固定してから、候補生成や実データ入出力を積み上げられます。
