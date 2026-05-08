# Step2 Experiments

step2 では初期波線群の preview と trace-selection を top-level experiments 配下で確認します。

- [template_preview](template_preview): step2-a の current runnable です。case JSON の template_rules を InitialRayGenerationRule と InitialRayTemplateFactory へ渡し、direct / turning / headwave の候補 geometry を可視化します。
- [trace_candidates](trace_candidates): step2-b の runnable skeleton です。今後 InitialRayFamilyBuilder と candidate selection をここへ接続します。

実行コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step2/template_preview/initial_ray_family_visualizer.py
```

ヘッドレス保存コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step2/template_preview/initial_ray_family_visualizer.py --no-show --save-path output/step2_a_initial_ray_family.png
```

step2-b skeleton の確認コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py --no-show --save-path output/step2_b_trace_candidates.png
```
