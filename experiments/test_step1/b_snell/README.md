# Step1-b Snell

このディレクトリは、step1-b として Snell 則による境界点更新を確認する実験セットです。
現在は、1 つの固定深さ不連続面を跨ぐ直達波ケースを用意しており、fixed boundary の交点と Snell 更新後の交点を比較できます。

## 目的

- 直達波の初期 path に不連続面交点を 1 点挿入する
- `_snell_law()` により、その交点が surface 上を移動することを確認する
- fixed boundary case より objective residual が改善することを確認する

## 収束判定について

top-level `experiments/` の step1-b case は、`solver.ray_tracing_convergence_mode` を
`theoretical_travel_time_delta` に固定しています。

- 打切り条件: 理論走時 `T_theory` の更新量
- 比較指標: `|T_theory - T_obs|` の objective residual

そのため、図の下段履歴は observed residual ではなく理論走時ベースで表示されます。
一方で右側情報欄と suite summary の `final_residual` は、fixed boundary との比較ができるように objective residual を表示します。

## ファイル構成

- `cases/two_layer_direct_single_boundary.json`
	2 層 + 1 境界の synthetic case です。
- `run_case_visualizer.py`
	1 ケースを可視化し、fixed crossing と Snell crossing を比較します。
- `run_case_suite.py`
	`cases/` 配下を一括実行し、fixed residual / final objective residual / crossing shift を要約出力します。

## 実行コマンド

この step では、module 名ではなく直接 `.py` を渡す形を標準にします。

visualizer:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/b_snell/run_case_visualizer.py
```

ヘッドレス保存:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/b_snell/run_case_visualizer.py --no-show --save-path output/step1_b_snell.png
```

suite:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/b_snell/run_case_suite.py
```
