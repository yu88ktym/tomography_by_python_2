# Domain And Usecase Overview

## 1. 構造図

次の図は、ray_path 系と earth_model 系のクラスをパッケージ単位で見たときの依存関係です。
ドメイン層の中心は EarthModel と RayPath で、RayTracingFactory がその両方を使って波線を更新します。

```mermaid
flowchart LR
    subgraph App["アプリ起動層"]
        Main["main.py<br/>設定読込と処理開始"]
    end

    subgraph Service["src/services"]
        ManualInput["ManualInputSettings<br/>設定の取得"]
        Tomography["TomographyService<br/>処理全体の入口"]
        RayTracing["RayTracingService<br/>波線計算ユースケース"]
    end

    subgraph Domain["src/domain"]
        EarthModel["EarthModel<br/>速度場・不連続面・<br/>層補正の統合窓口"]
        VelocityModel["VelocityModel 群<br/>LayeredVelocityModel<br/> / GridVelocityModel"]
        Discontinuity["DiscontinuitySurface 群<br/>FixedDepthDiscontinuity<br/> / GriddedDiscontinuity"]
        LayerAdjust["LayerVelocityAdjustments<br/>層ごとの倍率補正"]
        RayPath["RayPath<br/>波線座標と交点情報"]
        Factory["RayTracingFactory 群<br/>PseudoBendingAndSnellRayTracingFactory"]
    end

    Main --> ManualInput
    Main --> Tomography
    Tomography --> RayTracing
    RayTracing --> Factory
    Factory --> RayPath
    Factory --> EarthModel
    EarthModel --> VelocityModel
    EarthModel --> Discontinuity
    EarthModel --> LayerAdjust
```

### 図の読み方

- main.py は設定取得と処理開始の入口です
- RayTracingService はユースケース単位で波線計算を呼び出すサービスです
- RayTracingFactory はアルゴリズム本体を持つドメインサービスです
- RayPath は計算対象そのものの座標列を持つデータ構造です
- EarthModel は速度場、不連続面、層補正を 1 つの問い合わせ API にまとめる窓口です

## 2. クラス責務の一覧

| パッケージ | クラス | 主責務 | 主な入出力 |
| --- | --- | --- | --- |
| src/domain | RayPath | 波線座標列、端点、交点インデックス、走時の保持 | 入力: source, receiver, path / 出力: ray_path, point_at, N |
| src/domain | EarthModel | 速度場、不連続面、層補正を合成して問い合わせる | 入力: point or points / 出力: velocity, gradient, layer index |
| src/domain | LayeredVelocityModel | 深さ 1 次元の速度補間 | 入力: depth / 出力: velocity, depth gradient |
| src/domain | GridVelocityModel | 3 次元グリッドの速度補間 | 入力: (colatitude, longitude, depth) / 出力: velocity, 3D gradient |
| src/domain | FixedDepthDiscontinuity | 水平一様な境界深さの提供 | 入力: horizontal point / 出力: fixed depth |
| src/domain | GriddedDiscontinuity | 水平位置で変わる境界深さの提供 | 入力: horizontal point / 出力: interpolated depth |
| src/domain | LayerVelocityAdjustments | 層ごとの倍率補正の提供 | 入力: layer index, phase / 出力: factor |
| src/domain | RayTracingFactory | 波線計算アルゴリズムの抽象窓口 | 入力: start, end / 出力: RayPath |
| src/domain | PseudoBendingAndSnellRayTracingFactory | Snell の法則と pseudo bending による波線更新 | 入力: RayPath, EarthModel / 出力: updated RayPath |
| src/services | RayTracingService | ユースケースとして波線計算を起動 | 入力: source, receiver / 出力: RayPath |
| src/services | TomographyService | 全体ワークフローの入口 | 入力: settings / 出力: inversion process |

## 3. 現在のユースケースのシーケンス図

これは 1 つの震源と 1 つの観測点から波線を 1 本計算する、現在の責務分解に基づくシーケンスです。
ポイントは、EarthModel が現在は 1 点ずつ問い合わせる窓口であることです。

```mermaid
sequenceDiagram
    actor User as 利用者
    participant RTS as RayTracingService
    participant Factory as PseudoBendingAndSnellRayTracingFactory
    participant RP as RayPath
    participant EM as EarthModel
    participant VM as VelocityModel
    participant DS as DiscontinuitySurface

    User->>RTS: trace_ray(source, receiver)
    RTS->>Factory: create_ray(source, receiver)
    Factory->>RP: from_endpoints(source, receiver)
    RP-->>Factory: 初期 RayPath

    Factory->>Factory: _add_discontinuities_cross_point(ray_path)
    Factory->>EM: discontinuity_depth(name, point)
    EM->>DS: depth_at(horizontal_point)
    DS-->>EM: depth
    EM-->>Factory: depth

    loop 収束するまで反復
        Factory->>Factory: _snell_law(ray_path)
        Factory->>EM: velocity_at(point, phase)
        EM->>VM: velocity_at(point, phase)
        VM-->>EM: base_velocity
        EM-->>Factory: velocity

        Factory->>Factory: _pseudo_bending(ray_path)
        Factory->>EM: gradient_at(point, phase)
        EM->>VM: gradient_at(point, phase)
        VM-->>EM: base_gradient
        EM-->>Factory: gradient
    end

    Factory-->>RTS: RayPath
    RTS-->>User: 計算済み RayPath
```

### このシーケンスの意味

- RayTracingService はユースケースの入口だけを担当します
- 実際の数値更新は RayTracingFactory に集まります
- EarthModel は、Factory が必要とする速度や境界深さを返す問い合わせ窓口です
- 現状の設計では、速度も勾配も点単位で取得する前提が強いです

## 4. 提案後のユースケースのシーケンス図

次の図は、EarthModel を batch-first API へ拡張した後に想定するシーケンスです。
RayPath の ray_path 配列をそのまま EarthModel へ流し込み、経路点全体をまとめて評価します。

```mermaid
sequenceDiagram
    actor User as 利用者
    participant RTS as RayTracingService
    participant Factory as PseudoBendingAndSnellRayTracingFactory
    participant RP as RayPath
    participant EM as EarthModel
    participant VM as VelocityModel
    participant DS as DiscontinuitySurface

    User->>RTS: trace_ray(source, receiver)
    RTS->>Factory: create_ray(source, receiver)
    Factory->>RP: from_endpoints(source, receiver)
    RP-->>Factory: ray_path.ray_path shape (N, 3)

    Factory->>EM: layer_indices_at(points)
    EM->>DS: depths_at(horizontal_points)
    DS-->>EM: depths
    EM-->>Factory: layer indices

    loop 収束するまで反復
        Factory->>EM: velocities_at(points, phase)
        EM->>VM: velocities_at(points, phase)
        VM-->>EM: velocity array
        EM-->>Factory: velocity array

        Factory->>EM: gradients_at(points, phase)
        EM->>VM: gradients_at(points, phase)
        VM-->>EM: gradient array
        EM-->>Factory: gradient array

        Factory->>RP: update_path(new_points)
    end

    Factory-->>RTS: RayPath
    RTS-->>User: 計算済み RayPath
```

### この提案シーケンスの意味

- RayPath はすでに (N, 3) を持っているため、EarthModel にそのまま渡せます
- EarthModel は複数点分の速度、勾配、層番号をまとめて返します
- Factory は Python の for loop で点ごとに問い合わせる代わりに、配列全体を受けて経路更新に集中できます
- この分離により、速度モデル側の NumPy 最適化がそのまま ray tracing に効きやすくなります

## 5. 利用者・運用者向けの見方

### 初期モデルだけ扱うとき

- 深さだけで速度を持つなら LayeredVelocityModel を使います
- 不連続面が一様なら FixedDepthDiscontinuity を使います

### 実運用に近い 3 次元モデルを扱うとき

- 横方向変化も必要なら GridVelocityModel を使います
- モホ面などが場所で変わるなら GriddedDiscontinuity を使います

### 波線計算アルゴリズムを実装するとき

- 数値ループの内側では RayPath.ray_path をまとめて EarthModel に渡す設計を優先します
- EarthModel の scalar API はデバッグ、テスト、単発確認用と考えると役割分担が明確です

## 6. 読み手が押さえるべき要点

このプロジェクトでは、地球モデルと波線は別オブジェクトですが、数値計算上はかなり密接に連携します。
そのため、責務の分離は保ちつつ、データ受け渡しの単位は ndarray に揃えるのが最も自然です。

言い換えると、設計上の中心は次の 2 行に集約できます。

- RayPath は、どの点列を今の波線として扱うかを持つ
- EarthModel は、その点列に対して何の物理量を返すかを持つ
