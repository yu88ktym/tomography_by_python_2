# Domain And Usecase Overview

## 1. 構造図

次の図は、現行実装における主要パッケージと依存関係です。
現在は `main.py` が composition root として CSV adapter、service、presenter を組み立て、
`TomographyService` が ray tracing と inversion を orchestration します。

```mermaid
flowchart LR
    subgraph Bootstrap["src/seismic_tomography"]
        Main["main.py<br/>CLI bootstrap"]
        Settings["settings.py<br/>実行設定"]
    end

    subgraph Ports["src/seismic_tomography/port"]
        EarthPort["EarthModelPort<br/>入力 port"]
        SourcePort["SourcesPort<br/>入力 port"]
        ReceiverPort["ReceiversPort<br/>入力 port"]
        ResultPort["ResultPresenterPort<br/>出力 port"]
    end

    subgraph Infra["src/seismic_tomography/infra"]
        CSVPorts["csv_ports.py<br/>CSV adapter 群"]
    end

    subgraph Presenter["src/seismic_tomography/presenter"]
        CSVPresenter["CSVTomographyResultPresenter<br/>CSV writer"]
    end

    subgraph Services["src/seismic_tomography/services"]
        Tomography["TomographyService<br/>全体 orchestration"]
        RayTracing["RayTracingService<br/>波線追跡 use case"]
        Inversion["InversionService<br/>インバージョン接続点"]
    end

    subgraph Domain["src/seismic_tomography/domain"]
        EarthModel["EarthModel<br/>速度場・不連続面・層補正の統合窓口"]
        Factory["RayTracingFactory 群<br/>PseudoBendingAndSnellRayTracingFactory"]
        RayPath["RayPath<br/>波線点列"]
        Models["models.py<br/>Source / Receiver / Picking / TracedRay"]
    end

    Main --> Settings
    Main --> CSVPorts
    Main --> CSVPresenter
    CSVPorts --> EarthPort
    CSVPorts --> SourcePort
    CSVPorts --> ReceiverPort
    CSVPresenter --> ResultPort
    Main --> Tomography
    Tomography --> EarthPort
    Tomography --> SourcePort
    Tomography --> ReceiverPort
    Tomography --> ResultPort
    Tomography --> RayTracing
    Tomography --> Inversion
    RayTracing --> Factory
    Factory --> EarthModel
    Factory --> RayPath
    Tomography --> Models
```

### 図の読み方

- `main.py` は依存解決だけを担当します
- `csv_ports.py` は CSV という外部表現を domain object に変換します
- `TomographyService` は use case の実行順序だけを担当します
- `CSVTomographyResultPresenter` は結果保存だけを担当します
- `InversionService` は現在、観測方程式接続の枠組みまでを担います

## 2. クラス責務の一覧

| パッケージ | クラス | 主責務 | 主な入出力 |
| --- | --- | --- | --- |
| src/seismic_tomography/main.py | main | CLI 引数から依存を組み立てる | 入力: CLI args / 出力: service 実行 |
| src/seismic_tomography/services | TomographyService | 入力読込、ray tracing、inversion、保存の実行順序を管理する | 入力: ports, settings / 出力: TomographyResult |
| src/seismic_tomography/services | RayTracingService | EarthModel と端点群から RayPath を生成する | 入力: EarthModel, sources, receivers / 出力: list[RayPath] |
| src/seismic_tomography/services | InversionService | traced rays と pickings を突き合わせ、更新結果の枠組みを返す | 入力: TracedRay, Picking, Source / 出力: InversionResult |
| src/seismic_tomography/presenter | CSVTomographyResultPresenter | 実行結果を CSV 群へ保存する | 入力: TomographyResult, Settings / 出力: 保存先 path 一覧 |
| src/seismic_tomography/infra | CSVEarthModelPort | EarthModel 用 CSV を EarthModel へ変換する | 入力: earth_model.csv / 出力: EarthModel |
| src/seismic_tomography/infra | CSVSourcesPort | sources.csv と pickings.csv を Source / Picking へ変換する | 入力: sources.csv, pickings.csv / 出力: list[Source], list[Picking] |
| src/seismic_tomography/infra | CSVReceiversPort | receivers.csv を Receiver へ変換する | 入力: receivers.csv / 出力: list[Receiver] |
| src/seismic_tomography/domain | EarthModel | 速度場、不連続面、層補正を統合して問い合わせる | 入力: point / 出力: velocity, gradient, layer index |
| src/seismic_tomography/domain | RayTracingFactory | 波線計算アルゴリズムの抽象窓口 | 入力: start, end / 出力: RayPath |
| src/seismic_tomography/domain | RayPath | 波線点列と交点情報を保持する | 入力: source, receiver, path / 出力: ray_path |

## 3. 現行実装の全体シーケンス図

次の図は、CLI 実行から CSV 保存までを含む現行実装の全体シーケンスです。
inversion は settings に応じて実行され、結果保存は presenter が担います。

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
    participant Out as output/*.csv

    User->>Main: CLI 引数で実行
    Main->>Main: Settings を構築
    Main->>EP: EarthModel 用 adapter を生成
    Main->>SP: Sources / Pickings 用 adapter を生成
    Main->>RP: Receivers 用 adapter を生成
    Main->>PR: CSV presenter を生成
    Main->>TS: settings と ports を注入して生成

    Main->>TS: run()
    TS->>EP: read_earth_model()
    EP-->>TS: EarthModel
    TS->>SP: read_sources_and_pickings()
    SP-->>TS: sources, pickings
    TS->>RP: read_receivers()
    RP-->>TS: receivers

    alt ray tracing が有効
        TS->>RTS: create_rays()
        RTS-->>TS: RayPath 一覧
        TS->>TS: source_id と receiver_id を付与して TracedRay 化
    end

    alt inversion が有効
        TS->>IS: run(traced_rays, pickings, sources)
        IS-->>TS: InversionResult
    end

    TS-->>Main: TomographyResult
    Main->>TS: save_results(result)
    TS->>PR: present(result, settings)
    PR->>Out: run_summary.csv を保存
    PR->>Out: ray_paths.csv を保存
    PR->>Out: pickings.csv を保存
    PR->>Out: inversion_summary.csv などを保存
    PR-->>TS: 保存先 path 一覧
    TS-->>Main: 保存先 path 一覧
    Main-->>User: 件数と保存先を表示
```

### このシーケンスの意味

- `main.py` は実行時設定と依存解決だけを持ちます
- `TomographyService` は orchestration に集中し、CSV の読み書きを直接知りません
- `InversionService` は今後 solver 本体を置く位置としてすでに接続されています
- `CSVTomographyResultPresenter` により、保存形式の変更は service から分離されています

## 4. 現行実装における読み手の着眼点

### まず追うべき流れ

- 外部入力は `csv_ports.py` で domain object に変換される
- use case の順序は `TomographyService` に集約される
- 結果保存は `CSVTomographyResultPresenter` に委譲される

### 数値アルゴリズムを実装する場所

- 波線追跡の数値本体は `PseudoBendingAndSnellRayTracingFactory` に入れる
- インバージョンの solver 本体は `InversionService` に入れる

### 運用上の見方

- CSV schema を変えるときは `csv_ports.py` と README を見る
- 出力形式を変えるときは presenter だけを直せばよい
- orchestration を変えるときは `TomographyService` を見る

## 5. 読み手が押さえるべき要点

このプロジェクトでは、地球モデル、波線、観測走時、出力保存を別責務に分けつつ、
`TomographyService` がそれらを一本のワークフローへ束ねています。

設計上の中心は次の 3 行に集約できます。

- ports は外部表現を domain object へ変換する
- services は use case の順序を管理する
- presenter は結果を外部表現へ戻す
