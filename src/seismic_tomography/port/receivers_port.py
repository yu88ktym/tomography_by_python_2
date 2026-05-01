from typing import Protocol
from seismic_tomography.domain.models import Receiver

class ReceiversPort(Protocol):
    """
    ポート層
    インターフェイス層から流れてきた観測点に関するデータをファイルから読み込み、
    ドメイン層で使用される形式に変換して返却するためのインターフェイスを提供する。
    """
    def read_receivers(self) -> list[Receiver]:
        """
        観測点の位置情報の読み込み
        """
        raise NotImplementedError
