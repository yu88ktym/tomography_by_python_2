# Experiments

このディレクトリは top-level の verification case set です。

全体像、役割分担、各プログラムの実行コマンドは [ddd/experiments_overview.md](../ddd/experiments_overview.md) に集約しました。

最初に確認するなら次の 2 つが入口です。

```bash
cd /home/yu88_/tomography_by_python && uv run python -m experiments.test_step1.a_fixed_boundary.run_case_visualizer
cd /home/yu88_/tomography_by_python && uv run python -m experiments.test_step1.a_fixed_boundary.run_case_suite
```

