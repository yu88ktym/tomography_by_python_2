# Experiments Overview

## 1. この文書の目的

この文書は、この repository にある experiments 系プログラムの全体像を 1 つにまとめた資料です。

特に次の 3 点を明確にします。

- `src/seismic_tomography/experiments` と top-level `experiments/` の役割の違い
- 各 step の verification case set がどこにあり、何を確認するためのものか
- 各プログラムをそのまま貼り付けて実行できるコマンド

この文書では、step 名をクリックすると [ray_tracing_implementation_strategy.md](ray_tracing_implementation_strategy.md) の該当通番へ飛べるようにします。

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
- `experiments/test_step2`: [step2-a / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-a) / [step2-b / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-b) の current runnable と、[step2-c / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-c) の current verification set
- `experiments/test_step3`: [step3-a / 9.2](ray_tracing_implementation_strategy.md#strategy-step3-a) の current runnable
- `experiments/test_step4`: [step4-a / 9.3](ray_tracing_implementation_strategy.md#strategy-step4-a) / [step4-b / 9.3](ray_tracing_implementation_strategy.md#strategy-step4-b) preview の skeleton

## 3. 現在の進捗サマリ

top-level `experiments/` の現在位置を step ごとにまとめると次の通りです。

| strategy 通番 | status | 現在見える実装面 | 主な確認入口 |
| --- | --- | --- | --- |
| [step1-base / 7.5](ray_tracing_implementation_strategy.md#strategy-step1-base) | 受け皿のみ | top-level 移行先の placeholder | `experiments/test_step1/base_pseudo_bending/run_case_visualizer.py` |
| [step1-a / 8.2](ray_tracing_implementation_strategy.md#strategy-step1-a) | 実装済み | 不連続面交点を固定した反復 | `experiments/test_step1/a_fixed_boundary/run_case_visualizer.py` |
| [step1-b / 8.3](ray_tracing_implementation_strategy.md#strategy-step1-b) | 実装済み | Snell 則による境界点更新、角度表示、suite 比較 | `experiments/test_step1/b_snell/run_case_visualizer.py` |
| [step1-c / 8.4](ray_tracing_implementation_strategy.md#strategy-step1-c) | 実装済み | fixed Conrad / Moho surface + sampled 1D velocity profile で multi-seed 収束を追跡 | `experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py` |
| [step1-d / 8.5](ray_tracing_implementation_strategy.md#strategy-step1-d) | 実装済み | step1-a / step1-b / step1-c をまたいで convergence mode を検証 | `experiments/test_step1/a_fixed_boundary/run_case_visualizer.py` ほか |
| [step2-a / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-a) | 実装済み | direct / layer_dive の初期波線群 preview | `experiments/test_step2/template_preview/initial_ray_family_visualizer.py` |
| [step2-b / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-b) | 実装済み | 候補波線の個別追跡と選択比較 | `experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py` |
| [step2-c / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-c) | 部分実装済み | family topology を保つ制約の current 確認と、完全版との差分整理 | `experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py`、`experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py` |
| [step3-a / 9.2](ray_tracing_implementation_strategy.md#strategy-step3-a) | 実装済み | control row を rule に正規化し accept / skip を preview | `experiments/test_step3/control_preview/control_preview_visualizer.py` |
| [step3-b / 9.2](ray_tracing_implementation_strategy.md#strategy-step3-b) | 未着手 | control factory と採否説明 presenter の統合 | 今後追加 |
| [step4-a / 9.3](ray_tracing_implementation_strategy.md#strategy-step4-a) | 骨格のみ | real-data event/pick sampling preview の配置先 | `experiments/test_step4/sampling_preview/real_data_sampling_visualizer.py` |
| [step4-b / 9.3](ray_tracing_implementation_strategy.md#strategy-step4-b) | 骨格のみ | sampled result の tracing / residual 可視化は未実装 | `experiments/test_step4/sampling_preview/real_data_sampling_visualizer.py` |

見方:

- 実装済み: current repository で runnable entrypoint と対応 case がそろっている
- 部分実装済み: solver の主要ロジックは入っているが、専用 entrypoint ではなく既存 viewer を使って current 差分を確認する
- 受け皿のみ: ディレクトリと入口はあるが、中身は placeholder 段階
- 骨格のみ: レイアウト確認用の preview だけがあり、実データ処理は未実装

## 4. ディレクトリ構成

- `src/seismic_tomography/experiments/`
   current 実装側の viewer と最小実験です。
- `src/seismic_tomography/experiments/domain_layer/`
   `pseudo_bending_visualizer.py`、`pseudo_bending_simulation_parameters.py`、`single_source_single_receiver.py` を置きます。
- `experiments/shared/`
   top-level experiments の共通 loader、schema、viewer helper を置きます。
- `experiments/test_step1/base_pseudo_bending/`
   [step1-base / 7.5](ray_tracing_implementation_strategy.md#strategy-step1-base) の受け皿です。
- `experiments/test_step1/a_fixed_boundary/`
   [step1-a / 8.2](ray_tracing_implementation_strategy.md#strategy-step1-a) の case と runnable を置きます。
- `experiments/test_step1/b_snell/`
   [step1-b / 8.3](ray_tracing_implementation_strategy.md#strategy-step1-b) の case と runnable を置きます。
- `experiments/test_step1/c_pseudo_bending_and_snell/`
   [step1-c / 8.4](ray_tracing_implementation_strategy.md#strategy-step1-c) の sampled 1D profile multi-seed viewer と case を置きます。
- `experiments/test_step2/template_preview/`
   [step2-a / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-a) の geometry preview を置きます。
- `experiments/test_step2/trace_candidates/`
   [step2-b / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-b) の candidate 個別 trace と selection 確認、および [step2-c / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-c) の family topology 制約確認を置きます。
- `experiments/test_step3/control_preview/`
   [step3-a / 9.2](ray_tracing_implementation_strategy.md#strategy-step3-a) の control preview を置きます。
- `experiments/test_step4/sampling_preview/`
   [step4-a / 9.3](ray_tracing_implementation_strategy.md#strategy-step4-a) / [step4-b / 9.3](ray_tracing_implementation_strategy.md#strategy-step4-b) の preview skeleton を置きます。

## 5. current の実験系 package の役割

| path | current の役割 | 備考 |
| --- | --- | --- |
| [src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py](../src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py) | EarthModel と RayPath の最小ケース確認 | current runnable |
| [src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py](../src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py) | pseudo-bending の反復可視化 | current runnable |
| [src/seismic_tomography/experiments/bending_drawer.py](../src/seismic_tomography/experiments/bending_drawer.py) | shared viewer | library |
| [experiments/shared/ray_tracing_case.py](../experiments/shared/ray_tracing_case.py) | top-level experiments 用 case JSON loader | library |
| [experiments/test_step1/a_fixed_boundary/run_case_visualizer.py](../experiments/test_step1/a_fixed_boundary/run_case_visualizer.py) | [step1-a / 8.2](ray_tracing_implementation_strategy.md#strategy-step1-a) の固定交点ケース可視化 | current runnable |
| [experiments/test_step1/a_fixed_boundary/run_case_suite.py](../experiments/test_step1/a_fixed_boundary/run_case_suite.py) | [step1-a / 8.2](ray_tracing_implementation_strategy.md#strategy-step1-a) の case 一括実行 | current runnable |
| [experiments/test_step1/base_pseudo_bending](../experiments/test_step1/base_pseudo_bending) | [step1-base / 7.5](ray_tracing_implementation_strategy.md#strategy-step1-base) の移行先 | placeholder |
| [experiments/test_step1/b_snell](../experiments/test_step1/b_snell) | [step1-b / 8.3](ray_tracing_implementation_strategy.md#strategy-step1-b) の Snell 境界更新ケース | current runnable |
| [experiments/test_step1/c_pseudo_bending_and_snell](../experiments/test_step1/c_pseudo_bending_and_snell) | [step1-c / 8.4](ray_tracing_implementation_strategy.md#strategy-step1-c) の sampled 1D profile multi-seed viewer | current runnable |
| [experiments/test_step2](../experiments/test_step2) | initial ray family と family topology 制約の verification 先 | [step2-a / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-a) / [step2-b / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-b) current runnable、[step2-c / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-c) current verification set |
| [experiments/test_step3](../experiments/test_step3) | Excel control preview の verification 先 | [step3-a / 9.2](ray_tracing_implementation_strategy.md#strategy-step3-a) current runnable |
| [experiments/test_step4](../experiments/test_step4) | real data sampling preview の verification 先 | [step4-a / 9.3](ray_tracing_implementation_strategy.md#strategy-step4-a) / [step4-b / 9.3](ray_tracing_implementation_strategy.md#strategy-step4-b) runnable skeleton |

## 6. visualizer の標準ひな形

current の visualizer は、step ごとの比較がしやすいように次のレイアウトへ揃えます。

- 左: 点・線・速度プロファイルの凡例
- 中央: 波線経路の主図と速度プロファイル
- 右: case_id、走時、残差、収束状態などの文字情報
- 下段: 収束指標の更新量、打ち切り誤差、収束指標または objective residual の履歴グラフ

top-level `experiments/` の ray tracing 系 visualizer では、solver の打切り条件を
`theoretical_travel_time_delta` に固定しています。
そのため下段グラフのうち「収束履歴」は理論走時ベースになり、observed travel time がある case でも
最終比較は別途 objective residual として右側情報欄や suite summary に表示します。
この mode では `final_residual` は収束判定に対応する量としては定義しないため、visualizer では
`unknown (theoretical mode)` と表示し、比較用の数値は `objective_residual` として別行で表示します。

step1 以降の top-level ray tracing case では、層境界を benchmark 用の鋭い不連続として扱います。
右側情報欄の `fixed_tt` / `final_tt` / `travel_time` は、境界点を含む RayPath に対して
不連続面の上下を one-sided に読み分ける同一の走時計算で評価した値です。

現在このひな形に沿っている runnable program は次の 8 つです。

- [src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py](../src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py)
- [experiments/test_step1/a_fixed_boundary/run_case_visualizer.py](../experiments/test_step1/a_fixed_boundary/run_case_visualizer.py)
- [experiments/test_step1/b_snell/run_case_visualizer.py](../experiments/test_step1/b_snell/run_case_visualizer.py)
- [experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py](../experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py)
- [experiments/test_step2/template_preview/initial_ray_family_visualizer.py](../experiments/test_step2/template_preview/initial_ray_family_visualizer.py)
- [experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py](../experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py)
- [experiments/test_step3/control_preview/control_preview_visualizer.py](../experiments/test_step3/control_preview/control_preview_visualizer.py)
- [experiments/test_step4/sampling_preview/real_data_sampling_visualizer.py](../experiments/test_step4/sampling_preview/real_data_sampling_visualizer.py)

例図:

![visualizer template example](../output/pseudo_bending_visualizer.png)

この例図は次のコマンドで再生成できます。

```bash
cd /home/yu88_/tomography_by_python && uv run python src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py --no-show --save-path output/pseudo_bending_visualizer.png
```

## 7. 実行可能プログラム一覧

この節では、実行入口だけを列挙します。
共有 module や helper はここには含めません。

current の標準表記は、module 実行の `python -m package.module` ではなく、直接ファイルを渡す次の形です。

```bash
cd /home/yu88_/tomography_by_python && uv run python path/to/file.py
```

`-m` 形式では Python module 名を dotted path で渡すため、末尾は `.py` になりません。
current の runnable program は、直感的に追いやすいように直接 `.py` 実行の形へ揃えます。

### 7.1 current step1 runnable programs

#### [step1-base / 7.5](ray_tracing_implementation_strategy.md#strategy-step1-base) current reference

1. [src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py](../src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py)

   役割: EarthModel、RayPath、discontinuity index の最小ケースを手で確認するための実験です。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python src/seismic_tomography/experiments/domain_layer/single_source_single_receiver.py
   ```

2. [src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py](../src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py)

   役割: pseudo-bending の反復履歴、RMS、分割数、速度プロファイルを可視化する current viewer です。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py
   ```

   ヘッドレス保存コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py --no-show --save-path output/pseudo_bending_visualizer.png
   ```

#### [step1-a / 8.2](ray_tracing_implementation_strategy.md#strategy-step1-a) fixed boundary

3. [experiments/test_step1/a_fixed_boundary/run_case_visualizer.py](../experiments/test_step1/a_fixed_boundary/run_case_visualizer.py)

   役割: [step1-a / 8.2](ray_tracing_implementation_strategy.md#strategy-step1-a) として、不連続面交点を不動点にしたケースを 1 件可視化します。
   top-level experiments では `solver.ray_tracing_convergence_mode=theoretical_travel_time_delta` を既定にし、
   打切りは理論走時更新量、最終比較は objective residual で確認します。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/a_fixed_boundary/run_case_visualizer.py
   ```

   既定ケースを保存だけしたい場合:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/a_fixed_boundary/run_case_visualizer.py --no-show --save-path output/step1_a_fixed_boundary.png
   ```

4. [experiments/test_step1/a_fixed_boundary/run_case_suite.py](../experiments/test_step1/a_fixed_boundary/run_case_suite.py)

   役割: [step1-a / 8.2](ray_tracing_implementation_strategy.md#strategy-step1-a) の `cases/` 配下を一括実行して、交点数・収束状態・残差を要約出力します。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/a_fixed_boundary/run_case_suite.py
   ```

#### [step1-b / 8.3](ray_tracing_implementation_strategy.md#strategy-step1-b) Snell

5. [experiments/test_step1/b_snell/run_case_visualizer.py](../experiments/test_step1/b_snell/run_case_visualizer.py)

   役割: [step1-b / 8.3](ray_tracing_implementation_strategy.md#strategy-step1-b) として、直達 1 境界ケースで Snell 更新前後の boundary point 移動を可視化します。
   observed travel time は fixed boundary との比較用に保持しつつ、収束判定は理論走時更新量で固定しています。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/b_snell/run_case_visualizer.py
   ```

   既定ケースを保存だけしたい場合:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/b_snell/run_case_visualizer.py --no-show --save-path output/step1_b_snell.png
   ```

6. [experiments/test_step1/b_snell/run_case_suite.py](../experiments/test_step1/b_snell/run_case_suite.py)

   役割: [step1-b / 8.3](ray_tracing_implementation_strategy.md#strategy-step1-b) の `cases/` 配下を一括実行して、fixed boundary と Snell 更新後の residual を要約出力します。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/b_snell/run_case_suite.py
   ```

#### [step1-c / 8.4](ray_tracing_implementation_strategy.md#strategy-step1-c) pseudo-bending + Snell

7. [experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py](../experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py)

   役割: [step1-c / 8.4](ray_tracing_implementation_strategy.md#strategy-step1-c) として、固定 Conrad / Moho surface と sampled 1D velocity profile に対し、`P direct`、`P turning below Conrad`、`P turning below Moho` を 1 本ずつ切り替えながら、
   pseudo-bending + Snell の収束履歴を追跡します。`↑` / `↓` で seed 切替、`←` / `→` で iteration 移動、
   Shift+キーまたは Shift+click で 10 iteration ずつ移動できます。

   実行コマンド:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py
   ```

   既定ケースを保存だけしたい場合:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py --no-show --save-path output/step1_c_pseudo_bending_and_snell.png
   ```

   boundary 近傍 source の branch split を確認したい場合:

   ```bash
   cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py --case-path experiments/test_step1/c_pseudo_bending_and_snell/cases/conrad_boundary_source_branch_split.json
   ```

### 7.2 step2 以降の runnable programs

以下は step2 以降の current entrypoint です。
[step2-a / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-a) は case JSON と domain の template factory を使う current runnable で、[step2-b / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-b) は candidate trace と selection を比較できる current runnable です。[step2-c / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-c) は専用 viewer 追加前の current verification set で、step1-c と step2-b を併用して family topology 制約の現状と差分を確認します。[step3-a / 9.2](ray_tracing_implementation_strategy.md#strategy-step3-a) も current runnable になっており、[step4-a / 9.3](ray_tracing_implementation_strategy.md#strategy-step4-a) / [step4-b / 9.3](ray_tracing_implementation_strategy.md#strategy-step4-b) は標準ひな形の runnable skeleton です。

補足として、top-level experiments への移行受け皿である [step1-base / 7.5](ray_tracing_implementation_strategy.md#strategy-step1-base) の placeholder entrypoint もここに置いています。

#### [step1-base / 7.5](ray_tracing_implementation_strategy.md#strategy-step1-base) top-level placeholder

[experiments/test_step1/base_pseudo_bending/run_case_visualizer.py](../experiments/test_step1/base_pseudo_bending/run_case_visualizer.py)

役割: [step1-base / 7.5](ray_tracing_implementation_strategy.md#strategy-step1-base) の pseudo-bending visualizer を top-level experiments へ移すための受け皿です。

実行コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/base_pseudo_bending/run_case_visualizer.py
```

[experiments/test_step1/base_pseudo_bending/run_case_suite.py](../experiments/test_step1/base_pseudo_bending/run_case_suite.py)

役割: [step1-base / 7.5](ray_tracing_implementation_strategy.md#strategy-step1-base) の case 群一括実行用 placeholder です。

実行コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/base_pseudo_bending/run_case_suite.py
```

#### [step2-a / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-a) initial ray family preview

[experiments/test_step2/template_preview/initial_ray_family_visualizer.py](../experiments/test_step2/template_preview/initial_ray_family_visualizer.py)

役割: [step2-a / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-a) として、sampled 1D velocity profile と discontinuity jump を持つ case JSON から、`P direct`、`P turning below Conrad`、`P turning below Moho`、`pP direct`、`pP turning below Conrad`、`pP turning below Moho` の initial ray family を生成して geometry preview を確認します。

実行コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step2/template_preview/initial_ray_family_visualizer.py
```

既定ケースを保存だけしたい場合:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step2/template_preview/initial_ray_family_visualizer.py --no-show --save-path output/step2_a_initial_ray_family.png
```

#### [step2-b / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-b) candidate trace + selection

[experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py](../experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py)

役割: [step2-b / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-b) として、InitialRayFamilyBuilder と InitialRayCandidateSelectionService を使い、`P` と `pP` の candidate family をそれぞれ独立に収束させ、candidate を 1 本ずつ切り替えながら収束と選択を確認します。
top-level experiments では打切りを理論走時更新量で揃え、candidate の選択理由そのものは observed residual で比較します。viewer は `↑` / `↓` で candidate 切替、`←` / `→` で iteration 移動に対応しています。

実行コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py
```

既定ケースを保存だけしたい場合:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py --no-show --save-path output/step2_b_trace_candidates.png
```

boundary 近傍 source の branch split と stop reason 表示を確認したい場合:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py --case-path experiments/test_step2/trace_candidates/cases/conrad_boundary_source_candidate_trace.json
```

#### [step2-c / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-c) family topology constraint check

[experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py](../experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py)

[experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py](../experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py)

役割: [step2-c / 9.1](ray_tracing_implementation_strategy.md#strategy-step2-c) として、current solver が family topology をどこまで守れているかを確認するための verification set です。
step1-c では 1 本ずつ seed を見ながら source 近傍の短い脚と反復の動きを確認し、step2-b では `P turning below Conrad` / `pP turning below Conrad` が Moho の下へ落ちずに上部の許容層で stalled することを確認します。
この確認は「今は後段で押し戻している」ことを見るためのもので、将来の完全版では短い source-boundary segment を最初から rigid にする設計へ進みます。

実行コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py --case-path experiments/test_step1/c_pseudo_bending_and_snell/cases/conrad_moho_seed_iteration.json
```

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py
```

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py --case-path experiments/test_step1/c_pseudo_bending_and_snell/cases/conrad_boundary_source_branch_split.json
```

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step2/trace_candidates/initial_ray_trace_visualizer.py --case-path experiments/test_step2/trace_candidates/cases/conrad_boundary_source_candidate_trace.json
```

```bash
cd /home/yu88_/tomography_by_python && uv run pytest tests/domain/ray_tracing/test_ray_tracing_factory.py tests/experiments/test_step2_trace_candidates_visualizer.py
```

#### [step3-a / 9.2](ray_tracing_implementation_strategy.md#strategy-step3-a) control preview

[experiments/test_step3/control_preview/control_preview_visualizer.py](../experiments/test_step3/control_preview/control_preview_visualizer.py)

役割: [step3-a / 9.2](ray_tracing_implementation_strategy.md#strategy-step3-a) として、control row を domain rule に正規化し、accept / skip 理由を preview する current runnable です。

実行コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step3/control_preview/control_preview_visualizer.py
```

#### [step4-a / 9.3](ray_tracing_implementation_strategy.md#strategy-step4-a) real-data sampling preview

[experiments/test_step4/sampling_preview/real_data_sampling_visualizer.py](../experiments/test_step4/sampling_preview/real_data_sampling_visualizer.py)

役割: [step4-a / 9.3](ray_tracing_implementation_strategy.md#strategy-step4-a) の real data sampling preview を確認する runnable skeleton です。

実行コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step4/sampling_preview/real_data_sampling_visualizer.py
```

#### [step4-b / 9.3](ray_tracing_implementation_strategy.md#strategy-step4-b) sampled result preview skeleton

[experiments/test_step4/sampling_preview/real_data_sampling_visualizer.py](../experiments/test_step4/sampling_preview/real_data_sampling_visualizer.py)

役割: [step4-b / 9.3](ray_tracing_implementation_strategy.md#strategy-step4-b) の sampled result tracing / residual 可視化に進むための入口を兼ねる runnable skeleton です。現時点では [step4-a / 9.3](ray_tracing_implementation_strategy.md#strategy-step4-a) と同じ preview 入口を使います。

実行コマンド:

```bash
cd /home/yu88_/tomography_by_python && uv run python experiments/test_step4/sampling_preview/real_data_sampling_visualizer.py
```

## 7. case JSON の現在の責務

top-level experiments では、program ごとにコード側へ値を埋め込むのではなく、case JSON で検証条件を切り替える方針です。

現在の [experiments/shared/ray_tracing_case.py](../experiments/shared/ray_tracing_case.py) が受ける主項目は次です。

- `source`
- `receiver`
- `velocity_model.layers`
- `discontinuities`
- `phase`
- `observed_travel_time`
- `solver`

`solver` には `ray_tracing_convergence_mode` も含まれます。
top-level experiments の同梱 case JSON は、比較条件を一定にするため `theoretical_travel_time_delta` を明示しています。

したがって、[step1-a / 8.2](ray_tracing_implementation_strategy.md#strategy-step1-a) のケースでは「震源位置、観測点位置、速度モデル、不連続面の本数と深さ」を JSON 側で切り替えられます。

例外として [experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py](../experiments/test_step1/c_pseudo_bending_and_snell/run_case_visualizer.py) は [step1-c / 8.4](ray_tracing_implementation_strategy.md#strategy-step1-c) 専用の local loader を持ち、速度構造だけは sampled 1D profile として次のキーで受けます。

- `velocity_model.depths`
- `velocity_model.p_velocities`
- `velocity_model.s_velocities`

## 8. 今後の読み方

現状では、experiments の理解は次の順で読むのが最も分かりやすいです。

1. [src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py](../src/seismic_tomography/experiments/domain_layer/pseudo_bending_visualizer.py) で current viewer の振る舞いを掴む
2. [experiments/shared/ray_tracing_case.py](../experiments/shared/ray_tracing_case.py) で top-level case JSON の責務を確認する
3. [experiments/test_step1/a_fixed_boundary/run_case_visualizer.py](../experiments/test_step1/a_fixed_boundary/run_case_visualizer.py) で [step1-a / 8.2](ray_tracing_implementation_strategy.md#strategy-step1-a) の verification flow を確認する
4. [ddd/ray_tracing_implementation_strategy.md](ray_tracing_implementation_strategy.md) で step1-step4 の全体 roadmap を確認する
