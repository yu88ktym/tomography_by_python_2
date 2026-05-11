from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from openpyxl import load_workbook


@dataclass(slots=True)
class ExcelInitialRayControlAdapter:
    """Excel workbook の先頭行を header とみなし、row dict へ変換する adapter です."""

    def read_control_rows(
        self,
        workbook_path: Path,
        *,
        sheet_name: str | None = None,
    ) -> tuple[Mapping[str, object], ...]:
        workbook = load_workbook(workbook_path, read_only=True, data_only=True)
        try:
            worksheet = workbook[sheet_name] if sheet_name is not None else workbook.active
            rows = tuple(worksheet.iter_rows(values_only=True))
        finally:
            workbook.close()

        if not rows:
            return ()
        header_row = rows[0]
        headers = ["" if value is None else str(value).strip() for value in header_row]
        if not any(headers):
            return ()

        control_rows: list[Mapping[str, object]] = []
        for row in rows[1:]:
            if row is None or all(value is None or str(value).strip() == "" for value in row):
                continue
            control_rows.append(
                {
                    header: value
                    for header, value in zip(headers, row, strict=False)
                    if header
                }
            )
        return tuple(control_rows)
