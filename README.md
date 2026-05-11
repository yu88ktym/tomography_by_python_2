
# Seismic Tomography Program

このリポジトリは、地球内部構造モデル、震源、観測点、観測走時を CSV から読み込み、
波線追跡とインバージョンの実行枠組みを提供するトモグラフィープログラムです。

現時点で完成している大枠は次の通りです。

- `main.py` は CLI から settings と adapter を組み立てる bootstrap です
- `infra/csv_ports.py` は CSV を domain object に変換する adapter です
- `services/tomography_service.py` は全体 orchestration を行う application service です
- `services/ray_tracing_service.py` は波線追跡のユースケースです
- `services/inversion_service.py` はインバージョンの接続点です
- `presenter/csv_tomography_result_presenter.py` は計算結果を CSV 群へ保存します

ray tracing domain では現在、次までは実装済みです。

- pseudo-bending による interior point 更新
- 不連続面交点の挿入と固定境界ケース
- Snell 則による境界点更新
- 複数初期候補の独立 tracing と候補選択
- 収束判定の mode 切替
	- `observed_residual_delta`: observed travel time との差の更新量で打ち切る
	- `theoretical_travel_time_delta`: 理論走時そのものの更新量で打ち切る

## 実行方法

```bash
uv run python src/seismic_tomography/main.py \
	--earth-model-csv input/earth_model.csv \
	--sources-csv input/sources.csv \
	--receivers-csv input/receivers.csv \
	--pickings-csv input/pickings.csv \
	--discontinuities-csv input/discontinuities.csv \
	--output-dir output/run_001 \
	--max-iterations 10 \
	--ray-tracing-convergence-mode observed_residual_delta \
	--solve-velocity \
	--solve-hypocenters
```

`--solve-velocity` と `--solve-hypocenters` を付けると、インバージョンの接続経路まで実行されます。
ただし、現時点の `InversionService` は数値 solver 本体ではなく、観測方程式接続用の scaffold です。

## 入力 CSV 仕様

### earth_model.csv

深さ 1 次元速度プロファイルを定義します。

| 列名 | 必須 | 意味 |
| --- | --- | --- |
| depth | 必須 | 深さ |
| p_velocity | 必須 | P 波速度 |
| s_velocity | 必須 | S 波速度 |

```csv
depth,p_velocity,s_velocity
0,6.0,3.5
100,8.0,4.5
200,10.0,5.5
```

### discontinuities.csv

固定深さ不連続面を定義します。省略可能です。

| 列名 | 必須 | 意味 |
| --- | --- | --- |
| name | 必須 | 不連続面名 |
| depth | 必須 | 境界深さ |

```csv
name,depth
moho,35.0
```

### sources.csv

震源一覧を定義します。

| 列名 | 必須 | 意味 |
| --- | --- | --- |
| source_id | 必須 | 震源 ID |
| colatitude | 必須 | 余緯度 |
| longitude | 必須 | 経度 |
| depth | 必須 | 深さ |

```csv
source_id,colatitude,longitude,depth
source-001,10.0,20.0,300.0
```

### receivers.csv

観測点一覧を定義します。

| 列名 | 必須 | 意味 |
| --- | --- | --- |
| receiver_id | 必須 | 観測点 ID |
| colatitude | 必須 | 余緯度 |
| longitude | 必須 | 経度 |
| depth | 必須 | 深さ |

```csv
receiver_id,colatitude,longitude,depth
receiver-001,11.0,21.0,0.0
```

### pickings.csv

観測走時を定義します。インバージョン経路を使わない場合は省略できます。

| 列名 | 必須 | 意味 |
| --- | --- | --- |
| source_id | 必須 | 震源 ID |
| receiver_id | 必須 | 観測点 ID |
| travel_time | 必須 | 観測走時 |
| phase | 必須 | 観測位相 |

```csv
source_id,receiver_id,travel_time,phase
source-001,receiver-001,12.5,P
```

domain solver 自体は `theoretical_travel_time_delta` を使えば observed travel time なしでも動かせます。
ただし main flow で pickings を省略して ray tracing だけを行う場合は、CLI から明示的に `--phase` を指定してください。

## 出力 CSV 仕様

settings に応じて次の CSV が出力されます。

| ファイル | 出力条件 | 内容 |
| --- | --- | --- |
| run_summary.csv | 常に出力 | 実行設定と件数の要約 |
| ray_paths.csv | ray tracing 結果があるとき | 波線ごとの点列 |
| pickings.csv | pickings があるとき | 観測走時 |
| inversion_summary.csv | inversion を有効化したとき | インバージョン結果の要約 |
| travel_time_residuals.csv | inversion で residual を作れたとき | 観測走時と計算走時の比較 |
| velocity_updates.csv | `solve_velocity=True` のとき | 速度更新の出力枠 |
| hypocenter_updates.csv | `solve_hypocenters=True` のとき | 震源更新の出力枠 |

## 現時点の到達点

このプログラムは、CSV 入力、波線追跡、インバージョン接続、CSV 出力までの大枠は通っています。
波線追跡については step1-d までの core 実装が入り、top-level `experiments/` で検証できる状態です。
主な未完了範囲は、Excel 制御の step3、real data sampling の step4、そして inversion solver 本体です。
