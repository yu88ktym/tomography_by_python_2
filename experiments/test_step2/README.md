# Step2 Experiments

step2 では初期波線群の preview と trace-selection を top-level experiments 配下で確認します。

- [template_preview](template_preview): step2-a の current runnable です。case JSON の template_rules を InitialRayGenerationRule と InitialRayTemplateFactory へ渡し、sampled 1D velocity profile 上で P / pP の初期候補 geometry を可視化します。
- [trace_candidates](trace_candidates): step2-b の current runnable です。InitialRayFamilyBuilder と InitialRayCandidateSelectionService を使って、candidate ごとの独立収束結果を 1 本ずつ確認しながら、最終的な選択理由を比較します。

標準ケースでは、step1-c と同じ sampled 1D velocity profile を背景に、15 km の Conrad 面と 35 km の Moho 面に対する jump を重ねて使います。
初期波線は次の規則で置きます。

- `P direct`: 受振点から震源へ直結する seed です。途中で不連続面を横切るなら、その交点を seed に含めます。
- `P turning below Conrad`: Conrad の下の層へ一度入り、下部地殻内で折り返して戻る seed です。
- `P turning below Moho`: Moho の下の層へ一度入り、上部マントル側で折り返して戻る seed です。
- `pP direct`: いったん地表 `z=0` で反射してから震源へ戻る seed です。
- `pP turning below Conrad`: 地表反射後に Conrad の下の層へ一度入り、下部地殻内で折り返して戻る seed です。
- `pP turning below Moho`: 地表反射後に Moho の下の層へ一度入り、上部マントル側で折り返して戻る seed です。

`trace_candidates` の ray tracing は top-level experiments の方針に合わせて
`solver.ray_tracing_convergence_mode=theoretical_travel_time_delta` で固定しています。
そのため、candidate ごとの iteration history は理論走時ベースで表示し、
最終的な候補選択は observed travel time に対する objective residual で比較します。
viewer では、`↑` / `↓` で candidate を順番に切り替え、`←` / `→` で現在 candidate の iteration を前後に移動できます。

実行コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step2/template_preview/initial_ray_family_visualizer.py
```

ヘッドレス保存コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step2/template_preview/initial_ray_family_visualizer.py --no-show --save-path output/step2_a_initial_ray_family.png
```

step2-b 実行コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py
```

step2-b ヘッドレス保存コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py --no-show --save-path output/step2_b_trace_candidates.png
```
