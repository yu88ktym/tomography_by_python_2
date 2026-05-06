# Domain Layer Experiments

単一震源・単一観測点の最小ケースで、EarthModel と RayPath の責務分担を確認する実験コードです。

## 実行コマンド

```bash
uv run python -m seismic_tomography.experiments.domain_layer.single_source_single_receiver
uv run python -m seismic_tomography.experiments.domain_layer.pseudo_bending_visualizer
```

## このフォルダで確認できること

- EarthModel.from_depth_profile で、浅部は緩やかだが深部で増速勾配が強くなる 1D 速度構造を組み立てる方法
- Source / Receiver / Picking を最小入力として作る方法
- RayPath.from_endpoints と update_path で不連続面交点を含む経路を作る方法
- EarthModel の速度問い合わせ結果から簡易走時を計算する流れ
- pseudo-bending の各イテレーションを matplotlib で確認する方法
- 描画ロジックを [src/seismic_tomography/experiments/bending_drawer.py](src/seismic_tomography/experiments/bending_drawer.py) へ分離した構成

## pseudo_bending_visualizer の操作

- 初期波線は 4 点のみです: 観測点、観測点直下、震源直下、震源
- デフォルト実験では 1 次元速度構造の x 軸を水平距離 [km] とみなし、震源の深さに対して観測点との水平距離を 5 倍にしています
- 初回を除く偶数回目のイテレーションごとに中点を追加し、移動可能な内部点を増やします
- 不連続面上の点がある場合は、その前後セグメントでは中点を追加しません
- 収束判定は、単一波線では sqrt((計算した理論走時 - 観測走時)^2) で計算される走時 RMS 残差で行います
- 図の右側に、各値の単位付きで、現在のイテレーション番号、MAX イテレーション回数、観測走時、計算した理論走時、走時残差、走時 RMS 残差、走時 RMS 更新量、RMS 残差比、打切り誤差、現在分割数、イテレーション完了時間を表示します
- ボタンの ← と → で 1 イテレーションずつ表示を切り替えます
- Shift を押しながらボタンをクリックすると 10 イテレーションずつ移動します
- 初期波線は [src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py](src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py) の `build_initial_ray_path` で設定しています
- `--turning-depth-ratio` で折れ線の潜り込み深さを、`--update-scale-start` と `--update-scale-end` で更新倍率を調整できます
- `--update-scale-end` の既定値は `1.0` です
- `--number-format scientific|standard` で指数表記と通常表記を切り替えられます
- `--in-japanese` と `--no-in-japanese` で図中ラベルの言語を切り替えられます
- 各点の前ステップからの移動量は点線矢印で表示します
- ヘッドレス環境で確認したい場合は `--no-show --save-path output/pseudo_bending_visualizer.png` を使えます
