from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

import numpy as np
from numpy.typing import NDArray


Point3: TypeAlias = NDArray[np.float64]


def _as_point3(point: Point3 | np.ndarray | list[float] | tuple[float, ...]) -> Point3:
    """入出力境界で使う 3 次元座標を float64 配列へ正規化します."""
    array = np.asarray(point, dtype=np.float64)
    if array.shape != (3,):
        raise ValueError(f"Expected shape (3,), got {array.shape}")
    return array


@dataclass(slots=True)
class Source:
    """インターフェイス層から流れてくる震源情報を表すデータモデルです."""

    identifier: str
    location: Point3
    phase: str = "P"

    def __post_init__(self) -> None:
        self.location = _as_point3(self.location)


@dataclass(slots=True)
class Picking:
    """観測された走時データを表すデータモデルです."""

    source_id: str
    receiver_id: str
    travel_time: float
    phase: str = "P"


@dataclass(slots=True)
class Receiver:
    """観測点の位置情報を表すデータモデルです."""

    identifier: str
    location: Point3

    def __post_init__(self) -> None:
        self.location = _as_point3(self.location)
