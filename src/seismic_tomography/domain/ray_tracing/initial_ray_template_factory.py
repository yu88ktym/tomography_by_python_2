"""初期波線 template 群を生成するモジュールです。

step2 で使う direct / turning / headwave / surface-reflected family の seed geometry を、
地震学的な位相名と不連続面名に対応づけて生成します。
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Literal, cast

import numpy as np
from numpy.typing import NDArray

from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.models import Point3
from seismic_tomography.domain.ray_path import RayPath

Path3 = NDArray[np.float64]
InitialRayTemplateKind = Literal["direct", "layer_dive", "turning", "headwave"]
_DEFAULT_BOUNDARY_SOURCE_SPLIT_DISTANCE_KM = 5.0e-4
"""Type: float.

Default: 5.0e-4 km.
Constraints: 0 以上の有限値として使います。
Mutability: module 内定数として扱います。
"""

_SOURCE_INITIALIZATION_SUFFIX_PATTERN = re.compile(
    r"^(?P<base>.+?) \[source initialized (?P<direction>above|below) (?P<surface>[^\]]+)\]$"
)
"""Type: re.Pattern[str].

Default: source split suffix を読む正規表現です。
Constraints: `[source initialized above|below ...]` の形式だけに一致します。
Mutability: module 内定数として扱います。
"""


def _as_point3(point: Point3) -> NDArray[np.float64]:
    """3 次元点を template factory の内部表現へ正規化します。

    関数の目的:
        震源・観測点を shape (3,) の有限 float64 配列へ揃えます。

    Args:
        point: 3 要素の空間点です。

    Returns:
        NDArray[np.float64]: shape (3,) の有限配列を返します。

    Raises:
        ValueError: shape が (3,) でない、または非有限値を含む場合に送出します。
    """
    array = np.asarray(point, dtype=np.float64)
    if array.shape != (3,):
        raise ValueError(f"Expected shape (3,), got {array.shape}")
    if not np.all(np.isfinite(array)):
        raise ValueError("point must contain finite values")
    return array


def _as_path3(path: Path3) -> NDArray[np.float64]:
    """anchor point 列を template の内部表現へ正規化します。

    関数の目的:
        template が保持する経路点列を shape (N, 3) の有限配列へ揃えます。

    Args:
        path: 3 成分座標を N 点並べた path 列です。

    Returns:
        NDArray[np.float64]: shape (N, 3) の有限配列を返します。

    Raises:
        ValueError: 2 次元でない、各点が 3 成分でない、点数が 2 未満、
            または非有限値を含む場合に送出します。
    """
    array = np.asarray(path, dtype=np.float64)
    if array.ndim != 2 or array.shape[1] != 3:
        raise ValueError(f"Expected shape (N, 3), got {array.shape}")
    if array.shape[0] < 2:
        raise ValueError("initial ray template must contain at least two points")
    if not np.all(np.isfinite(array)):
        raise ValueError("initial ray template points must be finite")
    return array


def _normalize_template_kind(value: str) -> InitialRayTemplateKind:
    """template kind 名を正規化します。

    関数の目的:
        文字列入力を `direct` / `layer_dive` / `turning` / `headwave` のいずれかへ制約します。

    Args:
        value: template kind 文字列です。

    Returns:
        InitialRayTemplateKind: 正規化済み kind を返します。

    Raises:
        ValueError: 未対応 kind の場合に送出します。
    """
    normalized = str(value).strip().lower()
    if normalized not in {"direct", "layer_dive", "turning", "headwave"}:
        raise ValueError(f"Unsupported initial ray template kind: {value}")
    return cast(InitialRayTemplateKind, normalized)


def _model_max_depth(earth_model: EarthModel, fallback_depth: float) -> float:
    """EarthModel の最大深さを推定します。

    関数の目的:
        turning 候補や最深 fallback を作る際の深さ上限を決めます。

    Args:
        earth_model: 速度モデルを持つ EarthModel です。
        fallback_depth: 深さ軸情報が取得できない場合の代替深さです。

    Returns:
        float: モデルから読める最大深さ、または fallback_depth を返します。

    Raises:
        Raises はありません。
    """
    velocity_model_depths = getattr(earth_model.velocity_model, "depths", None)
    if velocity_model_depths is not None:
        return float(max(np.max(np.asarray(velocity_model_depths, dtype=np.float64)), fallback_depth))

    velocity_model_depth_bottoms = getattr(earth_model.velocity_model, "depth_bottoms", None)
    if velocity_model_depth_bottoms is not None:
        return float(max(np.max(np.asarray(velocity_model_depth_bottoms, dtype=np.float64)), fallback_depth))

    return float(fallback_depth)


def _collapse_consecutive_duplicate_points(points: NDArray[np.float64]) -> NDArray[np.float64]:
    """連続重複点を 1 点へ畳み込みます。

    関数の目的:
        surface reflection や境界挿入で生じる連続重複点を除去し、seed path を簡潔に保ちます。

    Args:
        points: shape (N, 3) の点列です。

    Returns:
        NDArray[np.float64]: 連続重複を除いた点列を返します。

    Raises:
        Raises はありません。
    """
    if points.shape[0] <= 1:
        return points

    kept_points = [points[0]]
    for point in points[1:]:
        if np.allclose(point, kept_points[-1]):
            continue
        kept_points.append(point)
    return np.asarray(kept_points, dtype=np.float64)


def _display_discontinuity_name(name: str) -> str:
    """不連続面名を表示向けに整形します。

    関数の目的:
        `conrad` のような内部名を `Conrad` のような候補表示名へ変換します。

    Args:
        name: 不連続面名です。

    Returns:
        str: 先頭文字だけ大文字化した表示名を返します。

    Raises:
        Raises はありません。
    """
    normalized = str(name).strip()
    if not normalized:
        return normalized
    return normalized[0].upper() + normalized[1:]


def _recognized_phase_label(rule_name: str) -> str | None:
    """候補名先頭から位相 family を推定します。

    関数の目的:
        `P direct` や `pP via Conrad` のような rule 名から phase label を読み出します。

    Args:
        rule_name: rule 名文字列です。

    Returns:
        str | None: `P` / `S` / `pP` / `sS` / `pS` / `sP` のいずれか、
            認識できない場合は None を返します。

    Raises:
        Raises はありません。
    """
    first_token = str(rule_name).strip().split(maxsplit=1)[0]
    if not first_token:
        return None
    if first_token.upper() in {"P", "S"}:
        return first_token.upper()
    lowered = first_token.lower()
    phase_aliases = {
        "pp": "pP",
        "ss": "sS",
        "ps": "pS",
        "sp": "sP",
    }
    return phase_aliases.get(lowered)


def _canonical_rule_name(
    raw_name: str,
    template_kind: InitialRayTemplateKind,
    target_discontinuity_name: str | None,
) -> str:
    """legacy 名を current の正規候補名へ変換します。

    関数の目的:
        `P via Conrad` のような旧名を `P turning below Conrad` に揃え、
        viewer / test / docs 間の名称差異をなくします。

    Args:
        raw_name: 生の rule 名です。
        template_kind: rule の kind です。
        target_discontinuity_name: layer_dive / headwave の対象境界名です。

    Returns:
        str: 正規化済みの候補名を返します。

    Raises:
        Raises はありません。
    """
    normalized_name = " ".join(str(raw_name).strip().split())
    phase_label = _recognized_phase_label(normalized_name)
    if phase_label is None:
        return normalized_name

    if template_kind == "direct":
        direct_name = f"{phase_label} direct"
        if normalized_name == direct_name:
            return direct_name
        return normalized_name

    if template_kind == "layer_dive" and target_discontinuity_name is not None:
        discontinuity_label = _display_discontinuity_name(target_discontinuity_name)
        legacy_name = f"{phase_label} via {discontinuity_label}"
        canonical_name = f"{phase_label} turning below {discontinuity_label}"
        if normalized_name in {legacy_name, canonical_name}:
            return canonical_name

    return normalized_name


def format_source_initialized_name(base_name: str, surface_name: str, *, from_above: bool) -> str:
    """source split 由来の候補名 suffix を付与します。

    関数の目的:
        震源が境界近傍にあるとき、上側初期化か下側初期化かを候補名へ埋め込みます。

    Args:
        base_name: 基本候補名です。
        surface_name: 境界名です。
        from_above: 境界上側から初期化した候補かどうかです。

    Returns:
        str: `[source initialized above|below ...]` 付き候補名を返します。

    Raises:
        Raises はありません。
    """
    direction = "above" if from_above else "below"
    return f"{base_name} [source initialized {direction} {_display_discontinuity_name(surface_name)}]"


def strip_source_initialization_suffix(candidate_name: str) -> str:
    """source split suffix を除いた基本候補名を返します。

    関数の目的:
        viewer や選択結果表示で、物理的候補名と source 初期化ラベルを分けて扱います。

    Args:
        candidate_name: source split suffix を含む場合がある候補名です。

    Returns:
        str: suffix を除去した基本候補名を返します。

    Raises:
        Raises はありません。
    """
    normalized_name = str(candidate_name).strip()
    match = _SOURCE_INITIALIZATION_SUFFIX_PATTERN.match(normalized_name)
    if match is None:
        return normalized_name
    return match.group("base")


def source_initialization_label(candidate_name: str) -> str:
    """候補名から source 初期化ラベルだけを取り出します。

    関数の目的:
        viewer が `above Conrad` のような短い初期化ラベルを表示できるようにします。

    Args:
        candidate_name: source split suffix を含む場合がある候補名です。

    Returns:
        str: `none` または `above/below <surface>` を返します。

    Raises:
        Raises はありません。
    """
    normalized_name = str(candidate_name).strip()
    match = _SOURCE_INITIALIZATION_SUFFIX_PATTERN.match(normalized_name)
    if match is None:
        return "none"
    return f"{match.group('direction')} {match.group('surface')}"


@dataclass(frozen=True, slots=True)
class InitialRayGenerationRule:
    """初期波線 1 family の生成条件を表します。

    クラスの責務:
        direct / layer_dive / turning / headwave のいずれかの候補 family を作るために必要な
        kind、境界名、turning ratio、surface reflection 有無を保持します。

    ライフサイクル / 状態:
        生成時に kind・境界名・候補名を正規化し、kind ごとの必須条件を検証します。
        生成後は不変値オブジェクトとして扱います。

    注意すべき仕様・制限:
        - `turning` は `turning_depth_ratio` が必須です。
        - `layer_dive` / `headwave` は対象境界名が必須です。
        - 旧候補名は current の正規名へ変換されます。
    """

    name: str
    template_kind: InitialRayTemplateKind
    enabled: bool = True
    target_discontinuity_name: str | None = None
    turning_depth_ratio: float | None = None
    anchor_discontinuity_name: str | None = None
    surface_reflection: bool = False

    def __post_init__(self) -> None:
        """rule 名と kind 依存制約を正規化・検証します。

        関数の目的:
            step2 の候補生成ルールが曖昧な状態で使われないようにします。

        Returns:
            None: 不変値オブジェクトの生成を完了します。

        Raises:
            ValueError: 候補名が空、kind が未対応、必須境界名や turning ratio が不足、
                または不要項目が混入している場合に送出します。
        """
        normalized_name = str(self.name).strip()
        if not normalized_name:
            raise ValueError("Initial ray rule name must not be empty")

        normalized_kind = _normalize_template_kind(self.template_kind)
        object.__setattr__(self, "template_kind", normalized_kind)

        normalized_target_discontinuity_name = self._normalize_discontinuity_name(
            self.target_discontinuity_name,
            fallback=self.anchor_discontinuity_name,
        )
        object.__setattr__(self, "target_discontinuity_name", normalized_target_discontinuity_name)
        object.__setattr__(self, "anchor_discontinuity_name", normalized_target_discontinuity_name)
        object.__setattr__(
            self,
            "name",
            _canonical_rule_name(
                normalized_name,
                normalized_kind,
                normalized_target_discontinuity_name,
            ),
        )

        if normalized_kind == "turning":
            if self.turning_depth_ratio is None:
                raise ValueError("turning template requires turning_depth_ratio")
            if not 0.0 <= float(self.turning_depth_ratio) <= 1.0:
                raise ValueError("turning_depth_ratio must be between 0.0 and 1.0")
        elif self.turning_depth_ratio is not None:
            raise ValueError("turning_depth_ratio is only valid for turning templates")

        if normalized_kind in {"layer_dive", "headwave"}:
            if normalized_target_discontinuity_name is None:
                field_name = "target_discontinuity_name" if normalized_kind == "layer_dive" else "anchor_discontinuity_name"
                raise ValueError(f"{normalized_kind} template requires {field_name}")
        elif normalized_target_discontinuity_name is not None:
            raise ValueError("target_discontinuity_name is only valid for layer_dive or headwave templates")

    @staticmethod
    def _normalize_discontinuity_name(value: str | None, *, fallback: str | None) -> str | None:
        """境界名入力を空白処理付きで正規化します。

        Args:
            value: 優先する境界名です。
            fallback: value が None のときに使う代替境界名です。

        Returns:
            str | None: 空でない境界名、または None を返します。

        Raises:
            Raises はありません。
        """
        candidate = value if value is not None else fallback
        if candidate is None:
            return None
        normalized = str(candidate).strip()
        return normalized or None


@dataclass(frozen=True, slots=True)
class InitialRayTemplate:
    """初期波線の anchor point 列を保持する template です。

    クラスの責務:
        candidate 名と template 種別、anchor point 列を保持し、必要に応じて RayPath seed へ変換します。

    ライフサイクル / 状態:
        生成時に name・template_kind・anchor_points を正規化し、その後は不変 DTO として扱います。

    注意すべき仕様・制限:
        anchor_points は少なくとも 2 点必要です。
    """

    name: str
    template_kind: InitialRayTemplateKind
    anchor_points: Path3

    def __post_init__(self) -> None:
        """template 名と anchor point 列を正規化します。

        Returns:
            None: 不変 DTO の生成を完了します。

        Raises:
            ValueError: name が空、template kind が未対応、または anchor_points が不正な場合に送出します。
        """
        normalized_name = str(self.name).strip()
        if not normalized_name:
            raise ValueError("Initial ray template name must not be empty")
        object.__setattr__(self, "name", normalized_name)
        object.__setattr__(self, "template_kind", _normalize_template_kind(self.template_kind))
        object.__setattr__(self, "anchor_points", _as_path3(self.anchor_points))

    def to_ray_path(self, phase: str) -> RayPath:
        """template を RayPath seed へ変換します。

        関数の目的:
            初期候補生成後の tracing に使う RayPath を構築します。

        Args:
            phase: seed RayPath に設定する propagation phase です。

        Returns:
            RayPath: anchor point 列を持つ seed RayPath を返します。

        Raises:
            ValueError: RayPath 側の phase / path 制約に違反した場合に送出します。
        """
        return RayPath(
            phase=phase,
            receiver=self.anchor_points[0].copy(),
            source=self.anchor_points[-1].copy(),
            ray_path=self.anchor_points.copy(),
        )


class InitialRayTemplateFactory:
    """震源・観測点・rule 群から初期波線 template 群を生成します。

    クラスの責務:
        step2 で比較対象とする複数の初期波線候補を、EarthModel と rule 群から生成します。

    ライフサイクル / 状態:
        生成時に EarthModel と boundary-source split 距離を保持します。
        各 `create_templates(...)` 呼び出しは stateless に候補群を返します。

    注意すべき仕様・制限:
        - 震源が境界近傍にある場合は source split 候補が増えます。
        - 生成後に不連続面交点を明示点として挿入します。
    """

    def __init__(
        self,
        earth_model: EarthModel,
        boundary_source_split_distance_km: float = _DEFAULT_BOUNDARY_SOURCE_SPLIT_DISTANCE_KM,
    ):
        """factory の依存関係を受け取ります。

        Args:
            earth_model: 候補生成に使う EarthModel です。
            boundary_source_split_distance_km: 境界近傍 source を上側・下側へ置き分ける距離です。

        Raises:
            ValueError: boundary_source_split_distance_km が 0 以上の有限値でない場合に送出します。
        """
        self.earth_model = earth_model
        self.boundary_source_split_distance_km = self._validate_non_negative_distance(
            boundary_source_split_distance_km,
            "boundary_source_split_distance_km",
        )

    def create_templates(
        self,
        source_point: Point3,
        receiver_point: Point3,
        rules: tuple[InitialRayGenerationRule, ...] | list[InitialRayGenerationRule],
    ) -> list[InitialRayTemplate]:
        """rule 群から template 群を生成します。

        関数の目的:
            direct / turning / headwave / layer_dive 候補を作り、必要なら source split と
            不連続面交点挿入を施した template 一覧を返します。

        Args:
            source_point: 震源座標です。
            receiver_point: 観測点座標です。
            rules: 候補生成ルール列です。

        Returns:
            list[InitialRayTemplate]: enabled な rule から生成された template 群を返します。

        Raises:
            ValueError: 点座標や rule 条件が不正な場合に送出します。
            KeyError: 指定境界名が EarthModel に存在しない場合に下位呼び出しから送出されます。
        """
        source = _as_point3(source_point)
        receiver = _as_point3(receiver_point)

        templates: list[InitialRayTemplate] = []
        for rule in rules:
            if not rule.enabled:
                continue
            for template_name, anchor_points in self._build_template_variants(
                rule=rule,
                source=source,
                receiver=receiver,
            ):
                templates.append(
                    InitialRayTemplate(
                        name=template_name,
                        template_kind=rule.template_kind,
                        anchor_points=self._insert_discontinuity_points(anchor_points),
                    )
                )
        return templates

    def _build_template_variants(
        self,
        rule: InitialRayGenerationRule,
        source: NDArray[np.float64],
        receiver: NDArray[np.float64],
    ) -> list[tuple[str, NDArray[np.float64]]]:
        """1 rule から source split を含む template 変種群を作ります。"""
        anchor_points = self._build_anchor_points(rule=rule, source=source, receiver=receiver)
        split_surface = self._source_split_surface(source)
        if split_surface is None:
            return [(rule.name, anchor_points)]
        return [
            (
                format_source_initialized_name(rule.name, split_surface.name, from_above=True),
                self._inject_source_side_branch_point(anchor_points, source, split_surface, from_above=True),
            ),
            (
                format_source_initialized_name(rule.name, split_surface.name, from_above=False),
                self._inject_source_side_branch_point(anchor_points, source, split_surface, from_above=False),
            ),
        ]

    def _build_anchor_points(
        self,
        rule: InitialRayGenerationRule,
        source: NDArray[np.float64],
        receiver: NDArray[np.float64],
    ) -> NDArray[np.float64]:
        """rule 種別に応じた基本 anchor point 列を組み立てます。"""
        if rule.surface_reflection:
            return self._build_surface_reflected_anchor_points(rule=rule, source=source, receiver=receiver)
        if rule.template_kind == "direct":
            return np.vstack((receiver, source))
        if rule.template_kind == "layer_dive":
            return self._build_layer_dive_anchor_points(
                source=source,
                receiver=receiver,
                discontinuity_name=str(rule.target_discontinuity_name),
            )
        if rule.template_kind == "turning":
            return self._build_turning_anchor_points(
                source=source,
                receiver=receiver,
                turning_depth_ratio=float(rule.turning_depth_ratio),
            )
        return self._build_headwave_anchor_points(
            source=source,
            receiver=receiver,
            discontinuity_name=str(rule.target_discontinuity_name),
        )

    def _build_surface_reflected_anchor_points(
        self,
        rule: InitialRayGenerationRule,
        source: NDArray[np.float64],
        receiver: NDArray[np.float64],
    ) -> NDArray[np.float64]:
        """pP 系候補の地表反射付き anchor point 列を生成します。"""
        if float(source[2]) <= 0.0:
            raise ValueError("surface_reflection templates require a subsurface source")

        reflection_point = np.array(
            [source[0], source[1], 0.0],
            dtype=np.float64,
        )
        reflected_rule = InitialRayGenerationRule(
            name=rule.name,
            template_kind=rule.template_kind,
            enabled=rule.enabled,
            target_discontinuity_name=rule.target_discontinuity_name,
            turning_depth_ratio=rule.turning_depth_ratio,
            anchor_discontinuity_name=rule.anchor_discontinuity_name,
            surface_reflection=False,
        )
        reflected_subpath = self._build_anchor_points(
            rule=reflected_rule,
            source=reflection_point,
            receiver=receiver,
        )
        return _collapse_consecutive_duplicate_points(np.vstack((reflected_subpath, source)))

    def _build_layer_dive_anchor_points(
        self,
        source: NDArray[np.float64],
        receiver: NDArray[np.float64],
        discontinuity_name: str,
    ) -> NDArray[np.float64]:
        """指定不連続面の下側で turning する layer-dive seed を生成します。"""
        horizontal_midpoint = np.array(
            [
                0.5 * (receiver[0] + source[0]),
                0.5 * (receiver[1] + source[1]),
            ],
            dtype=np.float64,
        )
        layer_top_depth = self.earth_model.discontinuity_depth(discontinuity_name, horizontal_midpoint)
        if layer_top_depth < float(source[2]) - self.boundary_source_split_distance_km:
            raise ValueError("layer_dive target_discontinuity_name must be deeper than the source depth")

        layer_bottom_depth = self._next_deeper_depth(
            discontinuity_name=discontinuity_name,
            horizontal_point=horizontal_midpoint,
            fallback_depth=_model_max_depth(self.earth_model, float(max(source[2], receiver[2]))),
        )
        if layer_bottom_depth <= layer_top_depth:
            raise ValueError("target layer must have positive thickness")

        turning_point = np.array(
            [
                horizontal_midpoint[0],
                horizontal_midpoint[1],
                0.5 * (layer_top_depth + layer_bottom_depth),
            ],
            dtype=np.float64,
        )
        return np.vstack((receiver, turning_point, source))

    def _build_turning_anchor_points(
        self,
        source: NDArray[np.float64],
        receiver: NDArray[np.float64],
        turning_depth_ratio: float,
    ) -> NDArray[np.float64]:
        """モデル深さ上限に対する比率で turning point を置く seed を生成します。"""
        deepest_endpoint_depth = float(max(receiver[2], source[2]))
        max_model_depth = _model_max_depth(self.earth_model, deepest_endpoint_depth)
        turning_depth = deepest_endpoint_depth + turning_depth_ratio * (max_model_depth - deepest_endpoint_depth)
        turning_point = np.array(
            [
                0.5 * (receiver[0] + source[0]),
                0.5 * (receiver[1] + source[1]),
                turning_depth,
            ],
            dtype=np.float64,
        )
        return np.vstack((receiver, turning_point, source))

    def _build_headwave_anchor_points(
        self,
        source: NDArray[np.float64],
        receiver: NDArray[np.float64],
        discontinuity_name: str,
    ) -> NDArray[np.float64]:
        """指定不連続面に沿う headwave 風の 4 点 seed を生成します。"""
        receiver_depth = self.earth_model.discontinuity_depth(discontinuity_name, receiver)
        source_depth = self.earth_model.discontinuity_depth(discontinuity_name, source)
        points = np.array(
            [
                receiver,
                [receiver[0], receiver[1], receiver_depth],
                [source[0], source[1], source_depth],
                source,
            ],
            dtype=np.float64,
        )
        return _collapse_consecutive_duplicate_points(points)

    def _next_deeper_depth(
        self,
        discontinuity_name: str,
        horizontal_point: NDArray[np.float64],
        fallback_depth: float,
    ) -> float:
        """指定境界より一つ深い境界深さ、または fallback 深さを返します。"""
        current_depth = self.earth_model.discontinuity_depth(discontinuity_name, horizontal_point)
        deeper_depths = [
            float(surface.depth_at(horizontal_point))
            for surface in self.earth_model.discontinuities
            if float(surface.depth_at(horizontal_point)) > current_depth
        ]
        if not deeper_depths:
            return float(fallback_depth)
        return float(min(deeper_depths))

    def _insert_discontinuity_points(self, points: NDArray[np.float64]) -> NDArray[np.float64]:
        """seed path と不連続面の交点を明示頂点として挿入します。"""
        if points.shape[0] < 2 or not self.earth_model.discontinuities:
            return _collapse_consecutive_duplicate_points(points)

        rebuilt_points: list[NDArray[np.float64]] = [points[0].copy()]
        for segment_index in range(points.shape[0] - 1):
            start_point = points[segment_index]
            end_point = points[segment_index + 1]
            for parameter, crossing_point in self._segment_discontinuity_crossings(start_point, end_point):
                if parameter <= 1.0e-12 or parameter >= 1.0 - 1.0e-12:
                    continue
                if np.allclose(crossing_point, rebuilt_points[-1], atol=1.0e-12, rtol=0.0):
                    continue
                rebuilt_points.append(crossing_point)

            if not np.allclose(end_point, rebuilt_points[-1], atol=1.0e-12, rtol=0.0):
                rebuilt_points.append(end_point.copy())

        return _collapse_consecutive_duplicate_points(np.vstack(rebuilt_points))

    def _segment_discontinuity_crossings(
        self,
        start_point: NDArray[np.float64],
        end_point: NDArray[np.float64],
    ) -> list[tuple[float, NDArray[np.float64]]]:
        """1 区間が横切る不連続面交点を区間パラメータ順に返します。"""
        crossings: list[tuple[float, NDArray[np.float64]]] = []
        for surface in self.earth_model.discontinuities:
            parameter = self._intersection_parameter_with_surface(start_point, end_point, surface)
            if parameter is None:
                continue
            crossing_point = start_point + (end_point - start_point) * parameter
            crossing_point = np.asarray(crossing_point, dtype=np.float64)
            crossing_point[2] = surface.depth_at(crossing_point[:2])
            crossings.append((parameter, crossing_point))
        crossings.sort(key=lambda item: item[0])
        return crossings

    def _source_split_surface(self, source: NDArray[np.float64]):
        """震源近傍にある最も近い不連続面を返します。"""
        if self.boundary_source_split_distance_km <= 0.0:
            return None
        closest_surface = None
        closest_distance = np.inf
        for surface in self.earth_model.discontinuities:
            distance = abs(float(source[2]) - float(surface.depth_at(source[:2])))
            if distance > self.boundary_source_split_distance_km:
                continue
            if distance < closest_distance:
                closest_distance = distance
                closest_surface = surface
        return closest_surface

    def _inject_source_side_branch_point(
        self,
        anchor_points: NDArray[np.float64],
        source: NDArray[np.float64],
        surface,
        *,
        from_above: bool,
    ) -> NDArray[np.float64]:
        """source の手前に境界上側または下側の初期化点を 1 点挿入します。"""
        branch_point = source.copy()
        offset = self.boundary_source_split_distance_km
        branch_point[2] = float(surface.depth_at(source[:2])) + (-offset if from_above else offset)
        return _collapse_consecutive_duplicate_points(
            np.vstack((anchor_points[:-1], branch_point, anchor_points[-1]))
        )

    @staticmethod
    def _validate_non_negative_distance(value: float, parameter_name: str) -> float:
        """0 以上の有限距離パラメータを検証します。"""
        distance = float(value)
        if not np.isfinite(distance) or distance < 0.0:
            raise ValueError(f"{parameter_name} must be a non-negative finite number")
        return distance

    def _intersection_parameter_with_surface(
        self,
        start_point: NDArray[np.float64],
        end_point: NDArray[np.float64],
        surface,
    ) -> float | None:
        """区間と不連続面の交点パラメータを二分法で求めます。"""
        tolerance = 1.0e-12
        segment_vector = end_point - start_point

        start_signed_distance = float(start_point[2] - surface.depth_at(start_point[:2]))
        end_signed_distance = float(end_point[2] - surface.depth_at(end_point[:2]))

        if abs(start_signed_distance) <= tolerance and abs(end_signed_distance) <= tolerance:
            return None
        if abs(start_signed_distance) <= tolerance:
            return 0.0
        if abs(end_signed_distance) <= tolerance:
            return 1.0
        if start_signed_distance * end_signed_distance > 0.0:
            return None

        lower_parameter = 0.0
        upper_parameter = 1.0
        lower_signed_distance = start_signed_distance
        upper_signed_distance = end_signed_distance

        for _ in range(48):
            middle_parameter = 0.5 * (lower_parameter + upper_parameter)
            middle_point = start_point + segment_vector * middle_parameter
            middle_signed_distance = float(middle_point[2] - surface.depth_at(middle_point[:2]))

            if abs(middle_signed_distance) <= tolerance:
                return middle_parameter

            if lower_signed_distance * middle_signed_distance <= 0.0:
                upper_parameter = middle_parameter
                upper_signed_distance = middle_signed_distance
            else:
                lower_parameter = middle_parameter
                lower_signed_distance = middle_signed_distance

        return upper_parameter if abs(upper_signed_distance) < abs(lower_signed_distance) else lower_parameter
