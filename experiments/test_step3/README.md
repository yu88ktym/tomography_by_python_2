# Step3 Control Preview

step3-a では Excel control row を domain control rule へ正規化し、
case 条件に対して accept / skip される候補制御を preview します。

- control_preview: current runnable です。case JSON の control_rows を InitialRayControlLoader へ渡し、
	phase_gate、required_surface、max_depth で accept / skip を確認します。

実行コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step3/control_preview/control_preview_visualizer.py
```
