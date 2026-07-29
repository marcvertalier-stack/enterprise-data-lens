"""XLSX reading for inspection (read-only)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from enterprise_data_lens.values import is_empty


@dataclass
class ExcelSheetData:
    name: str
    grid: list[list[Any]]
    merged_ranges: list[str]
    excel_tables: list[dict[str, str]]
    used_range: str | None


def _used_bounds(worksheet: Worksheet) -> tuple[int, int, int, int] | None:
    if worksheet.dimensions is None:
        return None
    cells = list(worksheet.merged_cells.ranges)
    min_row = worksheet.min_row
    max_row = worksheet.max_row
    min_col = worksheet.min_column
    max_col = worksheet.max_column
    if min_row is None or max_row is None or min_col is None or max_col is None:
        return None
    for merged in cells:
        min_row = min(min_row, merged.min_row)
        max_row = max(max_row, merged.max_row)
        min_col = min(min_col, merged.min_col)
        max_col = max(max_col, merged.max_col)
    return min_row, max_row, min_col, max_col


def _range_address(min_row: int, max_row: int, min_col: int, max_col: int) -> str:
    return (
        f"{get_column_letter(min_col)}{min_row}:"
        f"{get_column_letter(max_col)}{max_row}"
    )


def read_xlsx_sheets(path: Path) -> list[ExcelSheetData]:
    workbook = load_workbook(path, data_only=True, read_only=False)
    sheets: list[ExcelSheetData] = []
    for worksheet in workbook.worksheets:
        bounds = _used_bounds(worksheet)
        if bounds is None:
            sheets.append(
                ExcelSheetData(
                    name=worksheet.title,
                    grid=[],
                    merged_ranges=[str(merged) for merged in worksheet.merged_cells.ranges],
                    excel_tables=[
                        {"name": table.name, "ref": table.ref}
                        for table in worksheet.tables.values()
                    ],
                    used_range=None,
                )
            )
            continue
        min_row, max_row, min_col, max_col = bounds
        grid: list[list[Any]] = []
        for row_index in range(min_row, max_row + 1):
            row_values: list[Any] = []
            for col_index in range(min_col, max_col + 1):
                value = worksheet.cell(row=row_index, column=col_index).value
                row_values.append(None if is_empty(value) else value)
            grid.append(row_values)
        sheets.append(
            ExcelSheetData(
                name=worksheet.title,
                grid=grid,
                merged_ranges=[str(merged) for merged in worksheet.merged_cells.ranges],
                excel_tables=[
                    {"name": table.name, "ref": table.ref}
                    for table in worksheet.tables.values()
                ],
                used_range=_range_address(min_row, max_row, min_col, max_col),
            )
        )
    workbook.close()
    return sheets
