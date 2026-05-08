# Experiments Overview

## 1. この文書の目的

この文書は、この repository にある experiments 系プログラムの全体像を 1 つにまとめた資料です。

特に次の 3 点を明確にします。

- `src/seismic_tomography/experiments` と top-level `experiments/` の役割の違い
- 各 step の verification case set がどこにあり、何を確認するためのものか
- 各プログラムをそのまま貼り付けて実行できるコマンド

## 2. experiments 全体の位置づけ

この repository の experiments は、現在 2 系統あります。

1. `src/seismic_tomography/experiments`
   既存の可視化コードや最小ドメイン実験を置いている current 実装側の実験群です。

2. top-level `experiments/`
   `src/` や `tests/` と同階層に置く verification case set です。
   今後はこちらを、step1-step4 の確認用 entrypoint と case JSON の標準配置にしていきます。

現時点では、次の整理で読むのが自然です。

- `src/seismic_tomography/experiments`: current の既存 viewer と最小実験
- `experiments/shared`: top-level experiments の共通部品
- `experiments/test_step1`: step1 用 case set
- `experiments/test_step2` 以降: これから埋めていく skeleton

## 3. ディレクトリ構成

```text
src/seismic_tomography/experiments/
  bending_drawer.py
  domain_layer/
    pseudo_bending_simulation_parameters.py
    pseudo_bending_visualizer.py
    single_source_single_receiver.py

experiments/
  shared/
    ray_tracing_case.py
    schemas/
      ray_tracing_case.schema.json
    viewer/
      bending_drawer.py
  test_step1/
    base_pseudo_bending/
      run_case_visualizer.py
      run_case_suite.py
    a_fixed_boundary/
      cases/
      run_case_visualizer.py
      run_case_suite.py
    b_snell/
      run_case_visualizer.py
      run_case_suite.py
  test_step2/
    template_preview/
      initial_ray_family_visualizer.py
    trace_candidates/
      initial_ray_trace_visualizer.py
  test_step3/
    control_preview/
      control_preview_visualizer.py
  test_step4/
    sampling_preview/
      real_data_sampling_visualizer.py
```

## 4. current の実験系 package の役割

| path | current の役割 | 備考 |
| --- | --- | --- |
| [src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py](../src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py) | EarthModel と RayPath の最小ケース確認 | current runnable |
| [src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py](../src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py) | pseudo-bending の反復可視化 | current runnable |
| [src/seismic_tomography/experiments/bending_drawer.py](../src/seismic_tomography/experiments/bending_drawer.py) | shared viewer | library |
| [experiments/shared/ray_tracing_case.py](../experiments/shared/ray_tracing_case.py) | top-level experiments 用 case JSON loader | library |
| [experiments/test_step1/a_fixed_boundary/run_case_visualizer.py](../experiments/test_step1/a_fixed_boundary/run_case_visualizer.py) | step1-a の固定交点ケース可視化 | current runnable |
| [experiments/test_step1/a_fixed_boundary/run_case_suite.py](../experiments/test_step1/a_fixed_boundary/run_case_suite.py) | step1-a の case 一括実行 | current runnable |
| [experiments/test_step1/base_pseudo_bending](../experiments/test_step1/base_pseudo_bending) | step1-base の移行先 | placeholder |
| [experiments/test_step1/b_snell](../experiments/test_step1/b_snell) | step1-b の移行先 | placeholder |
| [experiments/test_step2](../experiments/test_step2) | initial ray family の verification 先 | placeholder |
| [experiments/test_step3](../experiments/test_step3) | Excel control preview の verification 先 | placeholder |
| [experiments/test_step4](../experiments/test_step4) | real data sampling preview の verification 先 | placeholder |

## 5. 実行可能プログラム一覧

この節では、実行入口だけを列挙します。
共有 module や helper はここには含めません。

### 5.1 current runnable programs

1. [src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py](../src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py)

   役割: EarthModel、RayPath、discontinuity index の最小ケースを手で確認するための実験です。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python -m seismic_tomography.experiments.domain_layer.single_source_single_receiver
   ```

2. [src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py](../src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py)

   役割: pseudo-bending の反復履歴、RMS、分割数、速度プロファイルを可視化する current viewer です。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python -m seismic_tomography.experiments.domain_layer.pseudo_bending_visualizer
   ```

   ヘッドレス保存コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python -m seismic_tomography.experiments.domain_layer.pseudo_bending_visualizer --no-show --save-path output/pseudo_bending_visualizer.png
   ```

3. [experiments/test_step1/a_fixed_boundary/run_case_visualizer.py](../experiments/test_step1/a_fixed_boundary/run_case_visualizer.py)

   役割: step1-a として、不連続面交点を不動点にしたケースを 1 件可視化します。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python -m experiments.test_step1.a_fixed_boundary.run_case_visualizer
   ```

   既定ケースを保存だけしたい場合:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python -m experiments.test_step1.a_fixed_boundary.run_case_visualizer --no-show --save-path output/step1_a_fixed_boundary.png
   ```

4. [experiments/test_step1/a_fixed_boundary/run_case_suite.py](../experiments/test_step1/a_fixed_boundary/run_case_suite.py)

   役割: `cases/` 配下の step1-a case 群を一括実行して、交点数・収束状態・残差を要約出力します。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python -m experiments.test_step1.a_fixed_boundary.run_case_suite
   ```

### 5.2 placeholder programs

以下は path と command を先に確保している placeholder です。
現時点では実行すると planned message を返します。

1. [experiments/test_step1/base_pseudo_bending/run_case_visualizer.py](../experiments/test_step1/base_pseudo_bending/run_case_visualizer.py)

   役割: current の pseudo-bending visualizer を top-level experiments へ移すための受け皿です。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python -m experiments.test_step1.base_pseudo_bending.run_case_visualizer
   ```

2. [experiments/test_step1/base_pseudo_bending/run_case_suite.py](../experiments/test_step1/base_pseudo_bending/run_case_suite.py)

   役割: step1-base の case 群一括実行用 placeholder です。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python -m experiments.test_step1.base_pseudo_bending.run_case_suite
   ```

3. [experiments/test_step1/b_snell/run_case_visualizer.py](../experiments/test_step1/b_snell/run_case_visualizer.py)

   役割: step1-b の Snell 導入後 case を可視化する予定の entrypoint です。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python -m experiments.test_step1.b_snell.run_case_visualizer
   ```

4. [experiments/test_step1/b_snell/run_case_suite.py](../experiments/test_step1/b_snell/run_case_suite.py)

   役割: step1-b の case 群一括実行用 placeholder です。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python -m experiments.test_step1.b_snell.run_case_suite
   ```

5. [experiments/test_step2/template_preview/initial_ray_family_visualizer.py](../experiments/test_step2/template_preview/initial_ray_family_visualizer.py)

   役割: initial ray family の geometry preview 用 entrypoint です。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python -m experiments.test_step2.template_preview.initial_ray_family_visualizer
   ```

6. [experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py](../experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py)

   役割: candidate ごとの収束と選択を可視化する予定の entrypoint です。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python -m experiments.test_step2.trace_candidates.initial_ray_trace_visualizer
   ```

7. [experiments/test_step3/control_preview/control_preview_visualizer.py](../experiments/test_step3/control_preview/control_preview_visualizer.py)

   役割: Excel control の preview と rule summary を確認する予定の entrypoint です。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python -m experiments.test_step3.control_preview.control_preview_visualizer
   ```

8. [experiments/test_step4/sampling_preview/real_data_sampling_visualizer.py](../experiments/test_step4/sampling_preview/real_data_sampling_visualizer.py)

   役割: real_data sampling の preview を確認する予定の entrypoint です。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python -m experiments.test_step4.sampling_preview.real_data_sampling_visualizer
   ```

## 6. case JSON の現在の責務

top-level experiments では、program ごとにコード側へ値を埋め込むのではなく、case JSON で検証条件を切り替える方針です。

現在の [experiments/shared/ray_tracing_case.py](../experiments/shared/ray_tracing_case.py) が受ける主項目は次です。

- `source`
- `receiver`
- `velocity_model.layers`
- `discontinuities`
- `phase`
- `observed_travel_time`
- `solver`

したがって、step1-a のケースでは「震源位置、観測点位置、速度モデル、不連続面の本数と深さ」を JSON 側で切り替えられます。

## 7. 今後の読み方

現状では、experiments の理解は次の順で読むのが最も分かりやすいです。

1. [src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py](../src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py) で current viewer の振る舞いを掴む
2. [experiments/shared/ray_tracing_case.py](../experiments/shared/ray_tracing_case.py) で top-level case JSON の責務を確認する
3. [experiments/test_step1/a_fixed_boundary/run_case_visualizer.py](../experiments/test_step1/a_fixed_boundary/run_case_visualizer.py) で step1-a の verification flow を確認する
4. [ddd/ray_tracing_implementation_strategy.md](ray_tracing_implementation_strategy.md) で step1-step4 の全体 roadmap を確認する
