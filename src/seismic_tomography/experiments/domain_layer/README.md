# Domain Layer Experiments

単一震源・単一観測点の最小ケースで、EarthModel と RayPath の責務分担を確認する実験コードです。

## 実行コマンド

```bash
uv run python -m seismic_tomography.experiments.domain_layer.single_source_single_receiver
```

## このフォルダで確認できること

- EarthModel.from_depth_profile で簡単な速度構造を組み立てる方法
- Source / Receiver / Picking を最小入力として作る方法
- RayPath.from_endpoints と update_path で不連続面交点を含む経路を作る方法
- EarthModel の速度問い合わせ結果から簡易走時を計算する流れ
