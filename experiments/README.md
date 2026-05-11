# Experiments

このディレクトリは top-level の verification case set です。

ray tracing 系の case は、打切り条件を `theoretical_travel_time_delta` に固定しています。
observed travel time がある case でも、収束判定と最終比較指標は分けて扱います。

## 現在の進捗

| step | status | 現在確認できる内容 | 主な入口 |
| --- | --- | --- | --- |
| step1-base | 受け皿のみ | top-level 側への移行先 | `experiments/test_step1/base_pseudo_bending/` |
| step1-a | 実装済み | 不連続面交点を固定した pseudo-bending | `experiments/test_step1/a_fixed_boundary/run_case_visualizer.py` |
| step1-b | 実装済み | Snell 則で境界点を更新する 1 境界 case | `experiments/test_step1/b_snell/run_case_visualizer.py` |
| step1-c | 実装済み | 複数 seed から pseudo-bending + Snell の独立収束を追跡 | `experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py` |
| step2-a | 実装済み | 初期波線群の幾何 preview | `experiments/test_step2/template_preview/initial_ray_family_visualizer.py` |
| step2-b | 実装済み | 候補ごとの追跡結果と選択比較 | `experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py` |
| step3-a | 実装済み | control row の accept / skip preview | `experiments/test_step3/control_preview/control_preview_visualizer.py` |
| step3-b | 未着手 | control factory と採否説明の統合 | 今後追加 |
| step4 | 骨格のみ | real-data sampling preview の配置先 | `experiments/test_step4/sampling_preview/real_data_sampling_visualizer.py` |

この表でいう「実装済み」は、対応する visualizer / suite / case JSON が current repository で動作確認済みであることを指します。

全体像、役割分担、各プログラムの実行コマンドは [ddd/experiments_overview.md](../ddd/experiments_overview.md) に集約しました。

最初に確認するなら次の 2 つが入口です。

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/a_fixed_boundary/run_case_visualizer.py
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py
```

