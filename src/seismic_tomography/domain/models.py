from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

import numpy as np
from numpy.typing import NDArray

from seismic_tomography.domain.ray_tracing.ray_path import RayPath


Point3: TypeAlias = NDArray[np.float64]


def _as_point3(point: Point3 | np.ndarray | list[float] | tuple[float, ...]) -> Point3:
    """入出力境界で使う 3 次元座標を float64 配列へ正規化します."""
    array = np.asarray(point, dtype=np.float64)
    if array.shape != (3,):
        raise ValueError(f"Expected shape (3,), got {array.shape}")
    return array


def _normalize_phase(phase: str) -> str:
    """観測位相を大文字化し、サポート対象かを検証します."""
    normalized = str(phase).strip().upper()
    if normalized not in {"P", "S"}:
        raise ValueError(f"Unsupported phase: {phase}")
    return normalized


@dataclass(slots=True)
class Source:
    """インターフェイス層から流れてくる震源情報を表すデータモデルです."""

    identifier: str
    location: Point3

    def __post_init__(self) -> None:
        self.location = _as_point3(self.location)


@dataclass(slots=True)
class Picking:
    """観測された走時データを表すデータモデルです."""

    source_id: str
    receiver_id: str
    travel_time: float
    phase: str

    def __post_init__(self) -> None:
        self.phase = _normalize_phase(self.phase)


@dataclass(slots=True)
class Receiver:
    """観測点の位置情報を表すデータモデルです."""

    identifier: str
    location: Point3

    def __post_init__(self) -> None:
        self.location = _as_point3(self.location)


@dataclass(slots=True)
class TracedRay:
    """震源 ID、観測点 ID と RayPath を束ねたトレース結果です."""

    source_id: str
    receiver_id: str
    ray_path: RayPath

    @property
    def phase(self) -> str:
        return self.ray_path.phase
