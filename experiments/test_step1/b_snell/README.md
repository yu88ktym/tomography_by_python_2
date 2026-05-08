# Step1-b Snell

このディレクトリは、step1-b として Snell 則による境界点更新を確認する実験セットです。
現在は、1 つの固定深さ不連続面を跨ぐ直達波ケースを用意しており、fixed boundary の交点と Snell 更新後の交点を比較できます。

## 目的

- 直達波の初期 path に不連続面交点を 1 点挿入する
- `_snell_law()` により、その交点が surface 上を移動することを確認する
- fixed boundary case より residual が改善することを確認する

## ファイル構成

- `cases/two_layer_direct_single_boundary.json`
	2 層 + 1 境界の synthetic case です。
- `run_case_visualizer.py`
	1 ケースを可視化し、fixed crossing と Snell crossing を比較します。
- `run_case_suite.py`
	`cases/` 配下を一括実行し、fixed residual / final residual / crossing shift を要約出力します。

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
