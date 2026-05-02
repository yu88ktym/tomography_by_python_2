from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from seismic_tomography.services.tomography_service import TomographyResult
    from seismic_tomography.settings import Settings


class ResultPresenterPort(Protocol):
    """トモグラフィー結果を外部表現へ変換して保存する出力ポートです."""

    def present(self, result: "TomographyResult", settings: "Settings") -> dict[str, Path]:
        raise NotImplementedError
