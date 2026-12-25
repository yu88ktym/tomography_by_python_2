# Domain And Usecase Overview

## 1. この文書の目的

この文書は、現在の実装がどのような責務分担で動いているかを俯瞰するための資料です。
構造図、主要クラスの責務、CLI から CSV 出力までのシーケンスを、実際のコード配置に合わせて整理しています。

## 2. 現行パッケージ構成

```mermaid
flowchart LR
    subgraph Bootstrap["src/seismic_tomography"]
        Main["main.py<br/>CLI entrypoint"]
        Settings["settings.py / advanced_settings.py<br/>実行設定"]
    end

    subgraph Ports["src/seismic_tomography/port"]
        EarthPort["EarthModelPort"]
        SourcesPort["SourcesPort"]
        ReceiversPort["ReceiversPort"]
        PresenterPort["ResultPresenterPort"]
    end

    subgraph Infra["src/seismic_tomography/infra"]
        CSVPorts["csv_ports.py<br/>CSV adapter"]
        MemoryPorts["in_memory_ports.py<br/>test helper"]
    end

    subgraph Services["src/seismic_tomography/services"]
        Tomography["TomographyService"]
        RayTracing["RayTracingService"]
        CandidateSelection["InitialRayCandidateSelectionService"]
        Inversion["InversionService"]
    end

    subgraph Domain["src/seismic_tomography/domain"]
        Models["models.py<br/>Source / Receiver / Picking / TracedRay"]
        RayPath["ray_path.py<br/>RayPath"]
        EarthModel["earth_model/*.py<br/>EarthModel / VelocityModel / DiscontinuitySurface"]
        InitialTemplates["ray_tracing/initial_ray_template_factory.py<br/>InitialRayGenerationRule / InitialRayTemplateFactory"]
        InitialFamily["ray_tracing/initial_ray_family_builder.py<br/>InitialRayCandidate / InitialRayFamilyBuilder"]
        Factory["ray_tracing/ray_tracing_factory.py<br/>PseudoBendingAndSnellRayTracingFactory"]
    end

    subgraph Presenter["src/seismic_tomography/presenter"]
        CSVPresenter["CSVTomographyResultPresenter"]
    end

    Main --> Settings
    Main --> CSVPorts
    Main --> CSVPresenter
    CSVPorts --> EarthPort
    CSVPorts --> SourcesPort
    CSVPorts --> ReceiversPort
    MemoryPorts --> EarthPort
    MemoryPorts --> SourcesPort
    MemoryPorts --> ReceiversPort
    CSVPresenter --> PresenterPort
    Main --> Tomography
    Tomography --> EarthPort
    Tomography --> SourcesPort
    Tomography --> ReceiversPort
    Tomography --> PresenterPort
    Tomography --> RayTracing
    Tomography --> Inversion
    RayTracing --> CandidateSelection
    RayTracing --> InitialTemplates
    RayTracing --> InitialFamily
    RayTracing --> Factory
    CandidateSelection --> Factory
    InitialTemplates --> EarthModel
    InitialFamily --> RayPath
    Factory --> EarthModel
    Factory --> RayPath
    Tomography --> Models
```

### 構造上の要点

- [src/seismic_tomography/main.py](../src/seismic_tomography/main.py) は composition root です
- [src/seismic_tomography/infra/csv_ports.py](../src/seismic_tomography/infra/csv_ports.py) は CSV を domain object に変換する adapter です
- [src/seismic_tomography/services/tomography_service.py](../src/seismic_tomography/services/tomography_service.py) が現在の picking-driven workflow を統括しています
- [src/seismic_tomography/services/ray_tracing_service.py](../src/seismic_tomography/services/ray_tracing_service.py) は direct tracing と step2 candidate family tracing を切り替えます
- [src/seismic_tomography/services/initial_ray_candidate_selection_service.py](../src/seismic_tomography/services/initial_ray_candidate_selection_service.py) が step2 の候補比較を担います
- [src/seismic_tomography/presenter/csv_tomography_result_presenter.py](../src/seismic_tomography/presenter/csv_tomography_result_presenter.py) が結果保存を担当します
- [src/seismic_tomography/domain/earth_model/earth_model.py](../src/seismic_tomography/domain/earth_model/earth_model.py) は earth_model package を束ねる公開窓口です
- step2 の seed family を詳しく読むときは [initial_ray_generation.md](initial_ray_generation.md) を参照してください
- solver 本体の反復更新を詳しく読むときは [pseudo_bending_and_snell_ray_tracing_factory.md](pseudo_bending_and_snell_ray_tracing_factory.md) を参照してください

## 3. 主要クラスの責務

| 位置 | 名称 | 主責務 | 主な入出力 |
| --- | --- | --- | --- |
| src/seismic_tomography/main.py | build_argument_parser / build_settings_from_args / build_tomography_service / main | CLI 引数を Settings と adapter 群に変換し、TomographyService を起動する | 入力: CLI args / 出力: 実行結果の保存 |
| src/seismic_tomography/settings.py | Settings | 実行全体の設定を保持する | phase, solve flags, algorithm 名, max_iterations |
| src/seismic_tomography/advanced_settings.py | RayTracingAdvancedSettings | pseudo-bending の詳細パラメータを保持する | epsilon, fixed_point_steps, topology_violation_streak_limit, min_subdividable_segment_length_km, boundary_source_split_distance_km |
| src/seismic_tomography/infra/csv_ports.py | CSVEarthModelPort | earth_model.csv と discontinuities.csv から EarthModel を構築する | 入力: depth profile CSV / 出力: EarthModel |
| src/seismic_tomography/infra/csv_ports.py | CSVSourcesPort | sources.csv と pickings.csv から Source / Picking を構築する | 入力: source rows, picking rows / 出力: list[Source], list[Picking] |
| src/seismic_tomography/infra/csv_ports.py | CSVReceiversPort | receivers.csv から Receiver を構築する | 入力: receiver rows / 出力: list[Receiver] |
| src/seismic_tomography/services/tomography_service.py | TomographyService | 入力ロード、ray tracing、inversion、保存を順に実行する | 入力: ports, settings / 出力: TomographyResult |
| src/seismic_tomography/services/tomography_service.py | LoadedInputs | port から取得した入力を一時的に束ねる | earth_model, sources, receivers, pickings |
| src/seismic_tomography/services/tomography_service.py | TomographyResult | トモグラフィー処理の出力 DTO | traced_rays, pickings, inversion_result |
| src/seismic_tomography/services/ray_tracing_service.py | RayTracingService | 既にロード済みの EarthModel と端点から RayPath を作る | 入力: EarthModel, source/receiver 座標, phase, observed_travel_time / 出力: RayPath または list[RayPath] |
| src/seismic_tomography/services/initial_ray_candidate_selection_service.py | InitialRayCandidateSelectionService | seed 候補を個別に tracing し、残差最小の候補を選ぶ | 入力: InitialRayCandidate 群, observed_travel_time / 出力: selected_candidate と traced 候補一覧 |
| src/seismic_tomography/services/inversion_service.py | InversionService | traced rays と pickings を突き合わせ、残差表と更新 DTO を返す | 入力: traced_rays, pickings, sources / 出力: InversionResult |
| src/seismic_tomography/presenter/csv_tomography_result_presenter.py | CSVTomographyResultPresenter | TomographyResult を CSV 群へ保存する | 入力: TomographyResult, Settings / 出力: 保存先 path 一覧 |
| src/seismic_tomography/domain/models.py | Source / Receiver / Picking / TracedRay | 観測系データと tracing 結果を表す | Source は位置、Picking は位相付き観測走時 |
| src/seismic_tomography/domain/ray_path.py | RayPath | receiver -> source の点列、位相、交点 index、走時を保持する | 入力: source, receiver, phase / 出力: 点列操作 API |
| src/seismic_tomography/domain/earth_model/earth_model.py | EarthModel | 速度場、不連続面、層補正を統合して速度と勾配を返す | 入力: point または points, phase / 出力: velocity, gradient, layer index, discontinuity depth |
| src/seismic_tomography/domain/ray_tracing/initial_ray_template_factory.py | InitialRayGenerationRule / InitialRayTemplate / InitialRayTemplateFactory | step2 の初期波線 family を生成する | 入力: source, receiver, rule 群 / 出力: InitialRayTemplate 群 |
| src/seismic_tomography/domain/ray_tracing/initial_ray_family_builder.py | InitialRayCandidate / InitialRayFamilyBuilder | template を seed RayPath 候補へ変換する | 入力: template 群, phase / 出力: InitialRayCandidate 群 |
| src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py | RayTracingFactory / PseudoBendingAndSnellRayTracingFactory | 波線計算アルゴリズムの抽象化と実装 | 入力: start_point, end_point, phase, observed_travel_time または seed RayPath / 出力: RayPath, diagnostics |

## 4. 現在の実行シーケンス

### 4.1 CLI から CSV 出力まで

```mermaid
sequenceDiagram
    actor User as 利用者
    participant Main as main.py
    participant EP as CSVEarthModelPort
    participant SP as CSVSourcesPort
    participant RP as CSVReceiversPort
    participant TS as TomographyService
    participant RTS as RayTracingService
    participant TF as InitialRayTemplateFactory
    participant FB as InitialRayFamilyBuilder
    participant CS as InitialRayCandidateSelectionService
    participant RF as PseudoBendingAndSnellRayTracingFactory
    participant IS as InversionService
    participant PR as CSVTomographyResultPresenter

    User->>Main: CLI で実行
    Main->>Main: Settings を構築
    Main->>TS: TomographyService を生成

    Main->>TS: run()
    TS->>EP: read_earth_model()
    EP-->>TS: EarthModel
    TS->>SP: read_sources_and_pickings()
    SP-->>TS: sources, pickings
    TS->>RP: read_receivers()
    RP-->>TS: receivers

    alt enable_ray_tracing == True
        loop picking ごと
            TS->>RTS: trace_ray(source.location, receiver.location, picking.phase, picking.travel_time)
            alt solver が PseudoBendingAndSnellRayTracingFactory かつ observed_travel_time がある
                RTS->>RTS: default initial ray rules を生成
                RTS->>TF: create_templates(source, receiver, rules)
                TF-->>RTS: InitialRayTemplate[]
                RTS->>FB: build_candidates(templates, phase)
                FB-->>RTS: InitialRayCandidate[]
                RTS->>CS: trace_candidates(candidates, picking.travel_time)
                loop candidate ごと
                    CS->>RF: create_ray_from_seed(seed, picking.travel_time)
                    RF-->>CS: final RayPath, diagnostics
                end
                CS-->>RTS: selected_candidate
                RTS-->>TS: selected final RayPath
            else 直接 solver 呼び出し
                RTS->>RF: create_ray(source, receiver, phase, picking.travel_time)
                RF-->>RTS: RayPath
                RTS-->>TS: RayPath
            end
            TS->>TS: TracedRay に変換
        end
    end

    alt solve_velocity or solve_hypocenters
        TS->>IS: run(traced_rays, pickings, sources)
        IS-->>TS: InversionResult
    end

    TS-->>Main: TomographyResult
    Main->>TS: save_results(result)
    TS->>PR: present(result, settings)
    PR-->>TS: 保存先 path 一覧
    TS-->>Main: 保存先 path 一覧
```

### 4.2 phase の決まり方

現行実装では位相の所有者は Source ではなく Picking です。

- pickings がある場合: [src/seismic_tomography/services/tomography_service.py](../src/seismic_tomography/services/tomography_service.py) が `picking.phase` をそのまま RayTracingService へ渡します
- Picking は [src/seismic_tomography/domain/models.py](../src/seismic_tomography/domain/models.py) で `P` / `S` に正規化されるため、CSV/CLI の通常経路で流れる位相は現在この 2 種です
- [src/seismic_tomography/services/ray_tracing_service.py](../src/seismic_tomography/services/ray_tracing_service.py) は direct call の場合に限り `pP` を受け付け、内部の propagation phase は `P` に解決したうえで surface reflection family を生成します
- `pS` / `sP` / `sS` は current step2 workflow では `ValueError` になります
- `create_rays()` は RayTracingService に残っていますが、現行の [src/seismic_tomography/services/tomography_service.py](../src/seismic_tomography/services/tomography_service.py) は pickings 行を起点に `trace_ray(...)` を呼ぶ実装で、pickings なしの全組 tracing は main workflow へ接続していません

## 5. 現時点で完成していること

- CSV から EarthModel / Source / Receiver / Picking をロードできる
- TomographyService が入出力と use case の順序を統括している
- RayPath は位相、端点、交点 index、走時を保持できる
- EarthModel は point-wise API に加えて batch API も提供している
- PseudoBendingAndSnellRayTracingFactory は境界交点挿入、Snell 更新、pseudo-bending、反復診断、stop reason まで実装済みである
- RayTracingService は observed travel time が与えられた tracing で step2 の初期候補生成と残差最小候補選択を実行できる
- InversionService は残差表と更新 DTO を返せる
- CSVTomographyResultPresenter は run_summary, ray_paths, pickings, inversion 系 CSV を保存できる

## 6. 現時点で scaffold のまま残っていること

- [src/seismic_tomography/services/inversion_service.py](../src/seismic_tomography/services/inversion_service.py) の数値 solver 本体
- [src/seismic_tomography/domain/ray_tracing/initial_ray_control.py](../src/seismic_tomography/domain/ray_tracing/initial_ray_control.py) を使った step3 の候補制御ポリシー本体
- CSV/CLI の通常入力経路で reflected / converted phase を一般化する部分

つまり、現状は「ray tracing 本体は step2 まで実装済みで、主な scaffold は inversion と step3 の制御統合に残っている」段階です。

## 7. 実装を追う順序

1. 入口を確認するなら [src/seismic_tomography/main.py](../src/seismic_tomography/main.py)
2. ワークフロー全体を確認するなら [src/seismic_tomography/services/tomography_service.py](../src/seismic_tomography/services/tomography_service.py)
3. step2 の tracing 分岐を見るなら [src/seismic_tomography/services/ray_tracing_service.py](../src/seismic_tomography/services/ray_tracing_service.py)
4. 候補生成と選択を見るなら [src/seismic_tomography/services/initial_ray_candidate_selection_service.py](../src/seismic_tomography/services/initial_ray_candidate_selection_service.py) と [src/seismic_tomography/domain/ray_tracing/initial_ray_template_factory.py](../src/seismic_tomography/domain/ray_tracing/initial_ray_template_factory.py)
5. EarthModel の問い合わせ API を確認するなら [earth_model_api.md](earth_model_api.md)
6. ドメインクラスの詳細を確認するなら [domain_layer_reference.md](domain_layer_reference.md)
