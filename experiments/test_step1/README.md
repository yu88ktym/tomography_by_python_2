# Step1 Case Sets

step1 では、product code の進捗と case JSON ベースの確認を 1 セットで扱います。

top-level `experiments/test_step1` の ray tracing case は、すべて
`solver.ray_tracing_convergence_mode=theoretical_travel_time_delta` を前提にしています。
打切りは理論走時更新量で行い、observed travel time がある case の最終比較は objective residual で見ます。

- `base_pseudo_bending/`: 連続媒体での baseline
- `a_fixed_boundary/`: 不連続面交点を不動点として扱う step1-a
- `b_snell/`: Snell 則導入後の step1-b
