# DDD Documents

このフォルダは、現在の実装を読み解くための補助資料です。
設計案や将来構想ではなく、src 配下にある現行コードの責務分担、入出力、制約をまとめています。

## 各資料の役割

- [domain_usecase_overview.md](domain_usecase_overview.md)
  現在の package 構成、port と adapter の関係、TomographyService を中心にした実行シーケンスをまとめています。
- [ray_tracing_implementation_strategy.md](ray_tracing_implementation_strategy.md)
  波線追跡機能を中心に、current 実装、ray tracing アルゴリズム、experiments を使った確認工程、step1-step4 の拡張ロードマップをまとめています。
- [initial_ray_generation.md](initial_ray_generation.md)
  step2 の初期波線 family 生成、canonical name、source split の意味と current 実装を詳しく説明しています。
- [pseudo_bending_and_snell_ray_tracing_factory.md](pseudo_bending_and_snell_ray_tracing_factory.md)
  PseudoBendingAndSnellRayTracingFactory の反復フロー、Snell 更新、pseudo-bending、topology 制約、停止条件を詳しく説明しています。
- [experiments_overview.md](experiments_overview.md)
  `src/seismic_tomography/experiments` と top-level `experiments/` の役割分担、各実験プログラムの状態、貼り付け可能な実行コマンドをまとめています。
- [earth_model_api.md](earth_model_api.md)
  現行 EarthModel 実装の API リファレンスです。
  1 次元速度モデル、3 次元速度グリッド、不連続面、層補正がどのように組み合わされているかを整理しています。
- [domain_layer_reference.md](domain_layer_reference.md)
  Source / Receiver / Picking / TracedRay / RayPath / RayTracingFactory など、ドメイン層の主要クラスと最小実験の読み方をまとめています。

## 読み順

1. まず [domain_usecase_overview.md](domain_usecase_overview.md) で全体フローを確認する
2. 次に [domain_layer_reference.md](domain_layer_reference.md) で個別のドメインクラスを確認する
3. 続けて [initial_ray_generation.md](initial_ray_generation.md) で step2 の初期波線 family を確認する
4. その後 [pseudo_bending_and_snell_ray_tracing_factory.md](pseudo_bending_and_snell_ray_tracing_factory.md) で solver 本体の反復を確認する
5. 次に [ray_tracing_implementation_strategy.md](ray_tracing_implementation_strategy.md) で波線追跡の current 実装と roadmap を確認する
6. その後 [experiments_overview.md](experiments_overview.md) で experiments の確認動線と実行入口を確認する
7. 最後に [earth_model_api.md](earth_model_api.md) で EarthModel の問い合わせ API を把握する

## この資料が前提にしている現状

- 実行入口は [src/seismic_tomography/main.py](../src/seismic_tomography/main.py)
- 入力 adapter は [src/seismic_tomography/infra/csv_ports.py](../src/seismic_tomography/infra/csv_ports.py)
- orchestration は [src/seismic_tomography/services/tomography_service.py](../src/seismic_tomography/services/tomography_service.py)
- 波線追跡本体は step2 まで実装済みで、主な scaffold は inversion solver と step3 制御統合に残っています

そのため、このフォルダの文書も「現在すでに動く tracing 実装」と「今後拡張する接続点」を区別して記述しています。
