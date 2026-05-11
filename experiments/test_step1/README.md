# Step1 Case Sets

step1 では、product code の進捗と case JSON ベースの確認を 1 セットで扱います。

top-level `experiments/test_step1` の ray tracing case は、すべて
`solver.ray_tracing_convergence_mode=theoretical_travel_time_delta` を前提にしています。
打切りは理論走時更新量で行い、observed travel time がある case の最終比較は objective residual で見ます。

- `base_pseudo_bending/`: 連続媒体での baseline
- `a_fixed_boundary/`: 不連続面交点を不動点として扱う step1-a
- `b_snell/`: Snell 則導入後の step1-b
- `c_pseudo_bending_and_snell/`: 複数 seed から pseudo-bending + Snell の独立収束を追う step1-c

打切り条件の mode 切替そのものは product code 側で step1-d として実装済みで、
top-level `experiments/test_step1` では比較を安定させるため理論走時更新量に固定しています。
