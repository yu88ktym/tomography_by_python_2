# Domain And Usecase Overview

## 1. この文書の目的

この文書は、現在の実装がどのような責務分担で動いているかを俯瞰するための資料です。
構造図、主要クラスの責務、CLI から CSV 出力までのシーケンスを、実際のコード配置に合わせて整理しています。

## 2. 現行パッケージ構成

```mermaid
flowchart LR
    subgraph Bootstrap["src/seismic_tomography"]
        Main["main.py<br/>CLI entrypoint"]
        Settings["settings.py<br/>実行設定"]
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
        Inversion["InversionService"]
    end

    subgraph Domain["src/seismic_tomography/domain"]
        Models["models.py<br/>Source / Receiver / Picking / TracedRay"]
        RayPath["ray_path.py<br/>RayPath"]
        EarthModel["earth_model/earth_model.py<br/>EarthModel"]
        Factory["ray_tracing/ray_tracing_factory.py<br/>RayTracingFactory"]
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
    RayTracing --> Factory
    Factory --> EarthModel
    Factory --> RayPath
    Tomography --> Models
```

### 構造上の要点

- [src/seismic_tomography/main.py](../src/seismic_tomography/main.py) は composition root です
- [src/seismic_tomography/infra/csv_ports.py](../src/seismic_tomography/infra/csv_ports.py) は CSV を domain object に変換する adapter です
- [src/seismic_tomography/services/tomography_service.py](../src/seismic_tomography/services/tomography_service.py) が orchestration をまとめています
- [src/seismic_tomography/presenter/csv_tomography_result_presenter.py](../src/seismic_tomography/presenter/csv_tomography_result_presenter.py) が結果保存を担当します
- [src/seismic_tomography/domain/earth_model/earth_model.py](../src/seismic_tomography/domain/earth_model/earth_model.py) が速度問い合わせの中核です

## 3. 主要クラスの責務

| 位置 | 名称 | 主責務 | 主な入出力 |
| --- | --- | --- | --- |
| src/seismic_tomography/main.py | build_argument_parser / build_settings_from_args / build_tomography_service / main | CLI 引数を Settings と adapter 群に変換し、TomographyService を起動する | 入力: CLI args / 出力: 実行結果の保存 |
| src/seismic_tomography/settings.py | Settings | 実行全体の設定を保持する | phase, solve flags, algorithm 名, max_iterations |
| src/seismic_tomography/infra/csv_ports.py | CSVEarthModelPort | earth_model.csv と discontinuities.csv から EarthModel を構築する | 入力: depth profile CSV / 出力: EarthModel |
| src/seismic_tomography/infra/csv_ports.py | CSVSourcesPort | sources.csv と pickings.csv から Source / Picking を構築する | 入力: source rows, picking rows / 出力: list[Source], list[Picking] |
| src/seismic_tomography/infra/csv_ports.py | CSVReceiversPort | receivers.csv から Receiver を構築する | 入力: receiver rows / 出力: list[Receiver] |
| src/seismic_tomography/services/tomography_service.py | TomographyService | 入力ロード、ray tracing、inversion、保存を順に実行する | 入力: ports, settings / 出力: TomographyResult |
| src/seismic_tomography/services/tomography_service.py | LoadedInputs | port から取得した入力を一時的に束ねる | earth_model, sources, receivers, pickings |
| src/seismic_tomography/services/tomography_service.py | TomographyResult | トモグラフィー処理の出力 DTO | traced_rays, pickings, inversion_result |
| src/seismic_tomography/services/ray_tracing_service.py | RayTracingService | 既にロード済みの EarthModel と端点から RayPath を作る | 入力: EarthModel, source/receiver 座標, phase / 出力: RayPath または list[RayPath] |
| src/seismic_tomography/services/inversion_service.py | InversionService | traced rays と pickings を突き合わせ、残差表と更新 DTO を返す | 入力: traced_rays, pickings, sources / 出力: InversionResult |
| src/seismic_tomography/presenter/csv_tomography_result_presenter.py | CSVTomographyResultPresenter | TomographyResult を CSV 群へ保存する | 入力: TomographyResult, Settings / 出力: 保存先 path 一覧 |
| src/seismic_tomography/domain/models.py | Source / Receiver / Picking / TracedRay | 観測系データと tracing 結果を表す | Source は位置、Picking は位相付き観測走時 |
| src/seismic_tomography/domain/ray_path.py | RayPath | receiver -> source の点列、位相、交点 index、走時を保持する | 入力: source, receiver, phase / 出力: 点列操作 API |
| src/seismic_tomography/domain/earth_model/earth_model.py | EarthModel | 速度場、不連続面、層補正を統合して速度と勾配を返す | 入力: point, phase / 出力: velocity, gradient, discontinuity depth |
| src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py | RayTracingFactory / PseudoBendingAndSnellRayTracingFactory | 波線計算アルゴリズムの抽象化と接続点 | 入力: start_point, end_point, phase / 出力: RayPath |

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

    alt enable_ray_tracing == True and pickings がある
        loop picking ごと
            TS->>RTS: trace_ray(source.location, receiver.location, picking.phase)
            RTS-->>TS: RayPath
            TS->>TS: TracedRay に変換
        end
    else enable_ray_tracing == True and pickings がない
        TS->>RTS: create_rays(phase=settings.phase)
        RTS-->>TS: RayPath 一覧
        TS->>TS: source x receiver の全組で TracedRay 化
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
- pickings がない場合: [src/seismic_tomography/services/ray_tracing_service.py](../src/seismic_tomography/services/ray_tracing_service.py) が `Settings.phase` を使います
- `phase` が未指定のまま pickings なしで ray tracing を行うと `ValueError` になります

## 5. 現時点で完成していること

- CSV から EarthModel / Source / Receiver / Picking をロードできる
- TomographyService が入出力と use case の順序を統括している
- RayPath は位相、端点、交点 index、走時を保持できる
- InversionService は残差表と更新 DTO を返せる
- CSVTomographyResultPresenter は run_summary, ray_paths, pickings, inversion 系 CSV を保存できる

## 6. 現時点で scaffold のまま残っていること

- [src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py](../src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py) の `_snell_law`
- [src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py](../src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py) の `_pseudo_bending`
- [src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py](../src/seismic_tomography/domain/ray_tracing/ray_tracing_factory.py) の `_add_discontinuities_cross_point`
- [src/seismic_tomography/services/inversion_service.py](../src/seismic_tomography/services/inversion_service.py) の数値 solver 本体

つまり、現状は「入出力と責務分離は通っているが、数値アルゴリズム本体はこれから実装する段階」です。

## 7. 実装を追う順序

1. 入口を確認するなら [src/seismic_tomography/main.py](../src/seismic_tomography/main.py)
2. ワークフロー全体を確認するなら [src/seismic_tomography/services/tomography_service.py](../src/seismic_tomography/services/tomography_service.py)
3. EarthModel の問い合わせ API を確認するなら [earth_model_api_design.md](earth_model_api_design.md)
4. ドメインクラスの詳細を確認するなら [domain_layer_reference.md](domain_layer_reference.md)
