"""観測系 DTO を定義するモジュールです。

Source、Receiver、Picking、TracedRay を通じて、地震学でいう観測入力と
trace 結果の受け渡し規約を統一します。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

import numpy as np
from numpy.typing import NDArray


from seismic_tomography.domain.ray_path import RayPath

Point3: TypeAlias = NDArray[np.float64]
"""Type: NDArray[np.float64].

Default: 代入時に明示指定します。
Constraints: shape は (3,) で、順序は `(colatitude, longitude, depth)` です。
Mutability: 型エイリアス定義のため変更しません。
"""


def _as_point3(point: Point3 | np.ndarray | list[float] | tuple[float, ...]) -> Point3:
    """3 次元座標入力を共通表現へ正規化します。

    関数の目的:
        DTO が保持する位置情報を shape (3,) の float64 配列へ統一します。

    Args:
        point: 3 要素の座標列です。

    Returns:
        Point3: shape (3,) の float64 配列を返します。

    Raises:
        ValueError: shape が (3,) でない場合に送出します。
    """
    array = np.asarray(point, dtype=np.float64)
    if array.shape != (3,):
        raise ValueError(f"Expected shape (3,), got {array.shape}")
    return array


def _normalize_phase(phase: str) -> str:
    """観測位相を DTO が扱う表記へ正規化します。

    関数の目的:
        Picking が保持する位相名を `P` または `S` に限定します。

    Args:
        phase: 位相名です。

    Returns:
        str: 大文字化された `P` または `S` を返します。

    Raises:
        ValueError: `P` と `S` 以外の位相が与えられた場合に送出します。
    """
    normalized = str(phase).strip().upper()
    if normalized not in {"P", "S"}:
        raise ValueError(f"Unsupported phase: {phase}")
    return normalized


@dataclass(slots=True)
class Source:
    """震源カタログから読み込んだ震源を表します。

    クラスの責務:
        震源 ID と震源位置だけを保持し、phase を持たない source DTO として扱います。

    ライフサイクル / 状態:
        生成時に `location` を shape (3,) の float64 配列へ正規化します。
        以後は application/service 層で read-only に扱う前提です。

    注意すべき仕様・制限:
        - 位相情報は保持しません。
        - 座標順は `(colatitude, longitude, depth)` 固定です。

    Attributes:
        identifier:
            Type: str.
            Default: 明示指定必須です。
            Constraints: 非空文字列を想定します。
            Mutability: 可変です。
        location:
            Type: Point3.
            Default: 明示指定必須です。
            Constraints: shape は (3,) です。
            Mutability: `__post_init__` で正規化後も可変です。
    """

    identifier: str
    location: Point3

    def __post_init__(self) -> None:
        """位置情報を正規化します。

        関数の目的:
            Source.location を Point3 規約へ揃えます。

        Returns:
            None: インスタンスを更新します。

        Raises:
            ValueError: location の shape が (3,) でない場合に送出します。
        """
        self.location = _as_point3(self.location)


@dataclass(slots=True)
class Picking:
    """検測済みの観測走時 1 件を表します。

    クラスの責務:
        震源 ID、観測点 ID、観測走時、観測位相を束ね、ray tracing の入力単位を表現します。

    ライフサイクル / 状態:
        生成時に `phase` を大文字化し、`P` / `S` へ正規化します。
        TomographyService はこの DTO を起点に tracing を実行します。

    注意すべき仕様・制限:
        - current CLI path では位相所有者は Picking です。
        - `phase` は `P` / `S` 以外を許容しません。

    Attributes:
        source_id:
            Type: str.
            Default: 明示指定必須です。
            Constraints: source catalog と対応する ID を想定します。
            Mutability: 可変です。
        receiver_id:
            Type: str.
            Default: 明示指定必須です。
            Constraints: receiver catalog と対応する ID を想定します。
            Mutability: 可変です。
        travel_time:
            Type: float.
            Default: 明示指定必須です。
            Constraints: 正常系では 0 以上の有限値を想定します。
            Mutability: 可変です。
        phase:
            Type: str.
            Default: 明示指定必須です。
            Constraints: `P` または `S` に正規化されます。
            Mutability: `__post_init__` で正規化後も可変です。
    """

    source_id: str
    receiver_id: str
    travel_time: float
    phase: str

    def __post_init__(self) -> None:
        """位相表記を正規化します。

        関数の目的:
            Picking.phase を DTO 規約の大文字表記へ揃えます。

        Returns:
            None: インスタンスを更新します。

        Raises:
            ValueError: `P` / `S` 以外の位相が与えられた場合に送出します。
        """
        self.phase = _normalize_phase(self.phase)


@dataclass(slots=True)
class Receiver:
    """観測点カタログから読み込んだ観測点を表します。

    クラスの責務:
        観測点 ID と観測点位置を保持する receiver DTO として振る舞います。

    ライフサイクル / 状態:
        生成時に `location` を shape (3,) の float64 配列へ正規化します。

    注意すべき仕様・制限:
        座標順は `(colatitude, longitude, depth)` 固定です。
    """

    identifier: str
    location: Point3

    def __post_init__(self) -> None:
        """位置情報を正規化します。

        関数の目的:
            Receiver.location を Point3 規約へ揃えます。

        Returns:
            None: インスタンスを更新します。

        Raises:
            ValueError: location の shape が (3,) でない場合に送出します。
        """
        self.location = _as_point3(self.location)


@dataclass(slots=True)
class TracedRay:
    """1 本の tracing 結果を source/receiver ID とともに保持します。

    クラスの責務:
        RayPath 単体では持たない source_id / receiver_id を紐づけ、application 出力 DTO として使います。

    ライフサイクル / 状態:
        生成後は `ray_path` を参照し続け、`phase` プロパティは常に `ray_path.phase` を返します。

    注意すべき仕様・制限:
        位相は独立保持せず、常に `ray_path.phase` を正とします。
    """

    source_id: str
    receiver_id: str
    ray_path: RayPath

    @property
    def phase(self) -> str:
        """trace 結果の propagation phase を返します。

        関数の目的:
            TracedRay 利用側が RayPath を直接辿らずに位相を参照できるようにします。

        Returns:
            str: `ray_path.phase` を返します。
        """
        return self.ray_path.phase
