# Step1-c Pseudo-bending + Snell

このディレクトリは、step1-c として複数の初期波線から pseudo-bending + Snell を独立に収束させ、
seed ごとの iteration history を 1 本ずつ追跡する実験セットです。

## 目的

- 同じ sampled 1D velocity profile を背景勾配として使い、Conrad / Moho では別途 velocity jump を与えた条件で `P direct`、`P turning below Conrad`、`P turning below Moho` を別々に tracing する
- seed ごとに、initial path、current iteration、final converged path を比較する
- pseudo-bending 更新と Snell 境界更新が、初期 shape を変えてもどう収束するかを確認する

## 操作

- `↑` / `↓` または `seed ↑` / `seed ↓` ボタン: 表示する初期波線を切り替える
- `←` / `→` または `iter ←` / `iter →` ボタン: iteration を 1 回ずつ移動する
- `Shift+←` / `Shift+→` または Shift を押しながら iteration ボタンをクリック: 10 iteration ずつ移動する

## ファイル構成

- `cases/conrad_moho_seed_iteration.json`
	Conrad 15 km / Moho 35 km を固定不連続面として持ち、速度構造は sampled 1D velocity profile と layer adjustment による discontinuity jump の組み合わせで与える既定 case です。
- `run_case_visualizer.py`
	1 case を読み込み、candidate 切替と iteration 切替付きで可視化します。

## 実行コマンド

visualizer:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py
```

ヘッドレス保存:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py --no-show --save-path output/step1_c_pseudo_bending_and_snell.png
```
