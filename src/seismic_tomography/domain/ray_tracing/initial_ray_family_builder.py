"""初期波線 template を tracing 候補へ展開するモジュールです。"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from seismic_tomography.domain.ray_path import RayPath
from seismic_tomography.domain.ray_tracing.initial_ray_template_factory import InitialRayTemplate, InitialRayTemplateKind


@dataclass(frozen=True, slots=True)
class InitialRayCandidate:
    """step2 で比較対象になる 1 本の初期波線候補です。

    クラスの責務:
        template 名、template 種別、seed RayPath を束ね、候補選択 service の入力単位を表します。

    ライフサイクル / 状態:
        生成時に candidate 名の空文字と seed 点数を検証します。以後は不変 DTO として扱います。

    注意すべき仕様・制限:
        seed RayPath は少なくとも 2 点必要です。
    """

    name: str
    template_kind: InitialRayTemplateKind
    seed_ray_path: RayPath

    def __post_init__(self) -> None:
        """候補名と seed path の最小条件を検証します。

        関数の目的:
            候補選択 service に空名や 1 点 path が流れないようにします。

        Returns:
            None: 不変 DTO の生成を完了します。

        Raises:
            ValueError: name が空、または seed_ray_path の点数が 2 未満の場合に送出します。
        """
        if not self.name.strip():
            raise ValueError("Initial ray candidate name must not be empty")
        if self.seed_ray_path.N < 2:
            raise ValueError("Initial ray candidate must contain at least two path points")


class InitialRayFamilyBuilder:
    """初期波線 template 群を RayPath 候補群へ変換します。

    クラスの責務:
        InitialRayTemplateFactory が生成した幾何 template を propagation phase 付きの
        InitialRayCandidate 群へ機械的に展開します。

    ライフサイクル / 状態:
        状態を保持しない stateless service として使います。

    注意すべき仕様・制限:
        候補名や template_kind は template 側をそのまま引き継ぎます。
    """

    def build_candidates(
        self,
        templates: Sequence[InitialRayTemplate],
        phase: str,
    ) -> list[InitialRayCandidate]:
        """template 群から候補群を生成します。

        関数の目的:
            seed geometry 群を RayPath へ落とし込み、候補選択に渡せる形へ変換します。

        Args:
            templates: 生成済みの InitialRayTemplate 群です。
            phase: RayPath に設定する propagation phase です。

        Returns:
            list[InitialRayCandidate]: 各 template に対応する candidate 一覧を返します。

        Raises:
            ValueError: template 名や seed 点数が InitialRayCandidate の条件を満たさない場合に送出します。
        """
        return [
            InitialRayCandidate(
                name=template.name,
                template_kind=template.template_kind,
                seed_ray_path=template.to_ray_path(phase),
            )
            for template in templates
        ]
