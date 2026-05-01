from typing import Protocol

from seismic_tomography.domain.earth_model.earth_model import EarthModel


class EarthModelPort(Protocol):
    """
    ポート層
    インターフェイス層から流れてきた地球内部構造データを読み込み、
    ray tracing が直接問い合わせできる EarthModel に変換して返却するためのインターフェイスです。
    """

    def read_earth_model(self) -> EarthModel:
        raise NotImplementedError
