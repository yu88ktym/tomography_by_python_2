from pathlib import Path

from openpyxl import Workbook

from seismic_tomography.infra.excel_initial_ray_control_adapter import ExcelInitialRayControlAdapter


def test_excel_initial_ray_control_adapter_reads_headered_rows(tmp_path: Path) -> None:
    workbook_path = tmp_path / "initial_ray_controls.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "controls"
    worksheet.append(
        [
            "name",
            "template_kind",
            "enabled",
            "priority",
            "required_phase",
            "max_source_depth",
            "target_discontinuity_name",
        ]
    )
    worksheet.append(["direct_main", "direct", True, 10, "P", None, None])
    worksheet.append(["via_moho", "layer_dive", True, 20, "P", 50.0, "moho"])
    workbook.save(workbook_path)

    rows = ExcelInitialRayControlAdapter().read_control_rows(workbook_path, sheet_name="controls")

    assert rows == (
        {
            "name": "direct_main",
            "template_kind": "direct",
            "enabled": True,
            "priority": 10,
            "required_phase": "P",
            "max_source_depth": None,
            "target_discontinuity_name": None,
        },
        {
            "name": "via_moho",
            "template_kind": "layer_dive",
            "enabled": True,
            "priority": 20,
            "required_phase": "P",
            "max_source_depth": 50.0,
            "target_discontinuity_name": "moho",
        },
    )
