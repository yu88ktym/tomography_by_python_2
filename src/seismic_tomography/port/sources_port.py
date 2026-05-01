from typing import Protocol
from seismic_tomography.domain.models import Source, Picking

class SourcesPort(Protocol):
    """
    ポート層
    インターフェイス層から流れてきた震源に関するデータをファイルから読み込み、
    ドメイン層で使用される形式に変換して返却するためのインターフェイスを提供する。
    """
    def read_sources_and_pickings(self) -> tuple[list[Source], list[Picking]]:
        """
        震源の位置情報と観測点での地震波到達時間データの読み込み
        """
        raise NotImplementedError
