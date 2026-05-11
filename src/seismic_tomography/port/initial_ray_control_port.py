from collections.abc import Mapping
from pathlib import Path
from typing import Protocol


class InitialRayControlPort(Protocol):
    """Excel または中間表現から initial ray control row を読む境界です."""

    def read_control_rows(
        self,
        workbook_path: Path,
        *,
        sheet_name: str | None = None,
    ) -> tuple[Mapping[str, object], ...]:
        raise NotImplementedError
